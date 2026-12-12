"""Per-stage code locks: each stage is tied to the code that computes its results.

When a stage first starts, its lock is recorded in the ledger: the git blob hash of its
module and of every module under ``src/`` that it uses, found by following ``import``
statements (also those inside functions) and the ``"module:function"`` strings that name
the functions workers run. On resume, a stage that has started refuses to continue if any
of those files changed, and names the files. A stage that hasn't started takes the code as
it is when it starts.

So a fix to the analysis after extraction blocks only the analysis, which can then be
redone (``--redo analyze``) without extracting anything again.

The modules in ``INFRA`` schedule work, name files and write them atomically, but never
decide a result, so they are in no lock. The kill-and-resume test, which must give the
same results as an uninterrupted run, is the evidence for that.

Hashes are taken of the files as they are on disk, with Windows line endings turned
into Unix ones, so a lock equals ``git hash-object`` of the committed file.
"""

import ast
import hashlib
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent

# Scheduling and bookkeeping only.
INFRA = frozenset({"runner", "checkpoint", "codelock", "control", "live", "stages", "stages.common"})

_FUNCTION_PATH = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]*):[A-Za-z_][A-Za-z0-9_]*$")


def blob_hash(path):
    """git's blob id of a file, after turning CRLF into LF."""
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def module_file(name, src=SRC):
    """src/<a>/<b>.py or src/<a>/<b>/__init__.py for module ``a.b``; None if it isn't
    one of the project's modules."""
    base = Path(src, *name.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imports(path, name):
    """Module names a file uses: its imports, wherever they are, and the modules of
    ``"module:function"`` strings."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"), filename=str(path))
    package = name if path.name == "__init__.py" else name.rpartition(".")[0]
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".") if package else []
                base = ".".join(parts[: len(parts) - node.level + 1])
                module = ".".join(p for p in (base, node.module) if p)
            else:
                module = node.module or ""
            found.add(module)
            # "from package import submodule"
            found.update(f"{module}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            match = _FUNCTION_PATH.match(node.value)
            if match:
                found.add(match.group(1))
    return found


def stage_files(module, src=SRC):
    """Every project file the module depends on, as paths relative to ``src``, sorted.
    Parent packages of a dotted module are not followed (their ``__init__`` only names
    things), nor are the ``INFRA`` modules."""
    seen, queue, files = set(), [module], set()
    while queue:
        name = queue.pop()
        if name in seen or name in INFRA:
            continue
        seen.add(name)
        path = module_file(name, src)
        if path is None:
            continue
        files.add(path)
        queue.extend(_imports(path, name))
    return sorted(str(p.relative_to(src)).replace("\\", "/") for p in files)


def stage_lock(module, src=SRC):
    """{relative path: blob hash} for every file of a stage."""
    return {rel: blob_hash(Path(src) / rel) for rel in stage_files(module, src)}


def changed_files(recorded, current):
    """Files added, removed or edited between two locks."""
    return sorted(rel for rel in set(recorded) | set(current) if recorded.get(rel) != current.get(rel))


class CodeChanged(RuntimeError):
    pass


def check_locks(recorded_locks, current_locks):
    """Raises CodeChanged naming every started stage whose files changed."""
    problems = []
    for stage, recorded in recorded_locks.items():
        changed = changed_files(recorded["files"], current_locks[stage])
        if changed:
            problems.append(f"{stage}: {', '.join(changed)}")
    if problems:
        raise CodeChanged(
            "Code that started stages depend on has changed since they started:\n  - "
            + "\n  - ".join(problems)
            + "\nRestore those files, or redo the first stage listed and everything after it "
            "with --redo <stage>.")
