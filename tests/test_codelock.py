"""Tests of the per-stage code locks (src/codelock.py)."""

import subprocess

import pytest

import codelock
from stages import STAGE_MODULES, STAGES


def files_of(stage):
    return set(codelock.stage_files(STAGE_MODULES[stage]))


def stages_using(rel):
    return [s for s in STAGES if rel in files_of(s)]


def test_each_stage_locks_its_module_and_what_it_uses():
    for stage in STAGES:
        files = files_of(stage)
        assert f"stages/{stage}.py" in files
        # Scheduling code is in no lock.
        assert not files & {"runner.py", "checkpoint.py", "codelock.py", "control.py", "live.py",
                            "stages/common.py", "stages/__init__.py"}
    # Workers run functions named in strings ("module:function"); those count too.
    assert "feature_extraction.py" in files_of("pass1")
    assert "synthetic.py" in files_of("pass1")           # imported inside make_backend
    assert "workers.py" in files_of("train")             # "workers:init_torch"
    assert "selector_mil.py" in files_of("selectors")


def test_an_edit_blocks_only_the_stages_that_use_the_file():
    # A fix to the analysis after extraction blocks only the analysis.
    assert stages_using("analysis.py") == ["analyze"]
    # The selection rules: selection and everything that reads selections.
    assert stages_using("selection.py") == ["selectors", "select", "assemble", "train", "analyze"]
    assert stages_using("cues.py") == ["cues"]
    # The analysis reads the classifier list from the training module.
    assert stages_using("training.py") == ["train", "analyze"]
    assert stages_using("feature_extraction.py")[:2] == ["pass1", "cues"]


def test_blob_hash_matches_git_and_ignores_windows_line_endings(tmp_path):
    path = tmp_path / "x.py"
    path.write_bytes(b"a = 1\nb = 2\n")
    expected = subprocess.run(["git", "hash-object", str(path)], capture_output=True, text=True,
                              check=True).stdout.strip()
    assert codelock.blob_hash(path) == expected
    path.write_bytes(b"a = 1\r\nb = 2\r\n")
    assert codelock.blob_hash(path) == expected


def test_imports_inside_functions_relative_imports_and_function_strings(tmp_path):
    src = tmp_path / "src"
    (src / "pkg").mkdir(parents=True)
    (src / "pkg" / "__init__.py").write_text("")
    (src / "pkg" / "stage.py").write_text(
        "from . import helper\n"
        "def run():\n"
        "    import lazy\n"
        "    return 'worker:go'\n")
    (src / "pkg" / "helper.py").write_text("import numpy\n")
    (src / "lazy.py").write_text("from deep import thing\n")
    (src / "deep.py").write_text("thing = 1\n")
    (src / "worker.py").write_text("def go(): pass\n")
    (src / "unused.py").write_text("")
    # "from . import helper" runs the package's __init__ too.
    assert codelock.stage_files("pkg.stage", src) == ["deep.py", "lazy.py", "pkg/__init__.py", "pkg/helper.py",
                                                      "pkg/stage.py", "worker.py"]


def test_check_locks_names_changed_stages_and_files(tmp_path):
    recorded = {"pass1": {"files": {"a.py": "1", "b.py": "2"}}, "train": {"files": {"c.py": "3"}}}
    same = {"pass1": {"a.py": "1", "b.py": "2"}, "train": {"c.py": "3"}, "analyze": {"d.py": "9"}}
    codelock.check_locks(recorded, same)
    changed = {**same, "pass1": {"a.py": "1", "b.py": "X", "new.py": "4"}}
    with pytest.raises(codelock.CodeChanged, match=r"pass1: b\.py, new\.py") as error:
        codelock.check_locks(recorded, changed)
    assert "train" not in str(error.value)
