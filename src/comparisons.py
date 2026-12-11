"""The planned comparisons and how their outcomes are decided (manuscript Sections
4.6.2-4.6.7).

* Nine families (Section 4.6.2). Holm-Bonferroni within each family, separately for
  each dataset, each feature arm (families 1-8) and each version. Within a dataset and
  arm, families 1-8 hold 18, 18, 9, 9, 45, 3, 144 and 27 comparisons; family 9 holds 48
  per dataset; 1,188 in all.
* A difference is reliable if it is significant in all five versions and favors the
  same configuration in all five. Two configurations are equivalent if the 90% interval
  of their accuracy difference lies within +-2 points in all five versions. Each
  comparison has one of four outcomes.
* Selection comparisons are also combined over the six cells (3 classifiers x 2 arms):
  a reliable difference if reliable in the same direction in >= 4 and the opposite
  direction in none; equivalence if equivalent in >= 4 and reliable in none.
* Temporal representations: the replicability count of Dror et al. (2017) over the 16
  conditions, alpha = 0.05 / 9, both directions, in each version.
* Generalization: the same outcome in both datasets.
* Best configuration: highest mean validation macro F1 over the five versions.
"""

from dataclasses import dataclass

from combine import REPRESENTATIONS
from selection import BUDGETS, CONDITIONS, condition_id
from training import CLASSIFIERS

ARMS = ("mediapipe", "learned")
VERSIONS = (1, 2, 3, 4, 5)
FAMILY_NAMES = {
    1: "Content versus position",
    2: "Content versus chance",
    3: "Position versus chance",
    4: "Movement versus lasting change",
    5: "Frame budget",
    6: "Clip boundaries",
    7: "Temporal representation",
    8: "Learned versus fixed",
    9: "Feature pipelines",
}
FAMILY_SIZES = {1: 18, 2: 18, 3: 9, 4: 9, 5: 45, 6: 3, 7: 144, 8: 27, 9: 48}
SELECTION_FAMILIES = (1, 2, 3, 4, 5, 6, 8)
SUBSET_FAMILIES = (1, 2, 3, 4, 8)
COMBINED_MIN = 4
REPLICABILITY_ALPHA = 0.05 / 9
REPLICABILITY_MIN = 9

RELIABLE, RELIABLE_SMALL, EQUIVALENT, INCONCLUSIVE = (
    "reliable", "reliable_small", "equivalent", "inconclusive")


@dataclass(frozen=True)
class Config:
    arm: str
    condition: str
    classifier: str
    combination: str

    @property
    def id(self):
        return f"{self.arm}/{self.condition}/{self.classifier}__{self.combination}"


@dataclass(frozen=True)
class Comparison:
    family: int
    scope: str            # the arm for families 1-8, "both" for family 9
    a: Config
    b: Config
    k: int = None

    @property
    def id(self):
        return f"F{self.family}:{self.a.id}|{self.b.id}"

    @property
    def pair(self):
        """The selection conditions compared, for combining over classifiers and arms."""
        return (self.a.condition, self.b.condition)


def all_configs():
    return [Config(arm, c.id, clf, comb) for arm in ARMS for c in CONDITIONS
            for clf in CLASSIFIERS for comb in ("mean",) + REPRESENTATIONS]


def planned_comparisons():
    """The 594 comparisons of one dataset (273 per arm, 48 between arms)."""
    out = []
    for arm in ARMS:
        def cfg(cond, clf, comb="mean"):
            return Config(arm, cond, clf, comb)

        for clf in CLASSIFIERS:
            for k in BUDGETS:
                pos, rand = condition_id("positional", k), condition_id("random", k)
                for rule in ("changepoint", "bocpd"):
                    content = condition_id(rule, k)
                    out.append(Comparison(1, arm, cfg(content, clf), cfg(pos, clf), k))
                    out.append(Comparison(2, arm, cfg(content, clf), cfg(rand, clf), k))
                out.append(Comparison(3, arm, cfg(pos, clf), cfg(rand, clf), k))
                out.append(Comparison(4, arm, cfg(condition_id("changepoint", k), clf),
                                      cfg(condition_id("bocpd", k), clf), k))
                for other in ("changepoint", "bocpd", "random"):
                    out.append(Comparison(8, arm, cfg(condition_id("learned", k), clf),
                                          cfg(condition_id(other, k), clf), k))
            for rule in ("positional", "random", "changepoint", "bocpd", "learned"):
                for k1, k2 in ((3, 5), (3, 7), (5, 7)):
                    out.append(Comparison(5, arm, cfg(condition_id(rule, k1), clf),
                                          cfg(condition_id(rule, k2), clf)))
            out.append(Comparison(6, arm, cfg("sme3", clf), cfg("pos3", clf), 3))
            for condition in CONDITIONS:
                for rep in REPRESENTATIONS:
                    out.append(Comparison(7, arm, cfg(condition.id, clf, rep),
                                          cfg(condition.id, clf, "mean"), condition.k))
    for condition in CONDITIONS:
        for clf in CLASSIFIERS:
            out.append(Comparison(9, "both", Config("learned", condition.id, clf, "mean"),
                                  Config("mediapipe", condition.id, clf, "mean"), condition.k))
    return out


def family_counts(comparisons):
    counts = {}
    for c in comparisons:
        key = (c.family, c.scope)
        counts[key] = counts.get(key, 0) + 1
    return counts


# --------------------------------------------------------------------------------------
# Outcomes
# --------------------------------------------------------------------------------------

def outcome(significant, differences, ci90, margin=2.0):
    """The outcome over the versions of one comparison.

    significant: per version, after Holm. differences: per version, accuracy of A minus
    B, in points. ci90: per version, (low, high). Returns (label, direction), direction
    +1 when A is reliably better, -1 when B is, 0 otherwise."""
    signs = {1 if d > 0 else -1 if d < 0 else 0 for d in differences}
    reliable = all(significant) and len(signs) == 1 and 0 not in signs
    equivalent = all(-margin <= lo and hi <= margin for lo, hi in ci90)
    direction = signs.pop() if reliable else 0
    if reliable and equivalent:
        return RELIABLE_SMALL, direction
    if reliable:
        return RELIABLE, direction
    if equivalent:
        return EQUIVALENT, 0
    return INCONCLUSIVE, 0


def symbol(label, direction):
    if label in (RELIABLE, RELIABLE_SMALL):
        return ">" if direction > 0 else "<"
    if label == EQUIVALENT:
        return "≈"
    return "inconclusive"


def combined_outcome(cells):
    """cells: (label, direction) for the 3 classifiers x 2 arms. A reliable difference
    smaller than the margin counts as a reliable difference."""
    reliable = [d for label, d in cells if label in (RELIABLE, RELIABLE_SMALL)]
    equivalent = sum(1 for label, _ in cells if label == EQUIVALENT)
    for direction in (1, -1):
        if reliable.count(direction) >= COMBINED_MIN and reliable.count(-direction) == 0:
            return ">" if direction > 0 else "<"
    if equivalent >= COMBINED_MIN and not reliable:
        return "≈"
    return "inconclusive"


# --------------------------------------------------------------------------------------
# Planned interpretation (Tables 4.4 and 4.5)
# --------------------------------------------------------------------------------------

TABLE_44 = {
    (">", ">"): "The rule's frames are more useful than both an arbitrary and an evenly spaced choice.",
    (">", "≈"): "Better than chance, but even spacing is as good.",
    (">", "<"): "Better than chance, but even spacing is better.",
    (">", "inconclusive"): "Better than chance; no conclusion against even spacing.",
    ("≈", ">"): "Better than even spacing but not than chance, so content is not shown to add information.",
    ("≈", "≈"): "How the frames are chosen makes no difference beyond ±2 points.",
    ("≈", "<"): "No better than chance, and even spacing is better.",
    ("≈", "inconclusive"): "No better than chance; no conclusion against even spacing.",
    ("<", ">"): "Arbitrary frames are better than the rule's, and evenly spaced frames worse.",
    ("<", "≈"): "Worse than chance, and no better than even spacing.",
    ("<", "<"): "The rule's frames are less useful than either alternative.",
    ("<", "inconclusive"): "Worse than chance; no conclusion against even spacing.",
    ("inconclusive", ">"): "Better than even spacing; no conclusion against chance.",
    ("inconclusive", "≈"): "As good as even spacing; no conclusion against chance.",
    ("inconclusive", "<"): "Even spacing is better; no conclusion against chance.",
    ("inconclusive", "inconclusive"): "No conclusion about this rule at this frame budget.",
}

INCONCLUSIVE_PAIR = "No conclusion about that pair of rules at this frame budget."


def interpret_family4(result):
    """k-Changepoint (A) against k-BOCPD (B)."""
    return {
        "<": ("k-BOCPD > k-Changepoint", "The beginnings of lasting changes are more "
              "informative frames than the moments of fastest movement."),
        ">": ("k-Changepoint > k-BOCPD", "The moments of fastest movement are more "
              "informative frames than the beginnings of lasting changes."),
        "≈": ("k-Changepoint ≈ k-BOCPD", "The two definitions of content select equally "
              "useful frames at this frame budget."),
    }.get(result, ("Inconclusive", INCONCLUSIVE_PAIR))


def interpret_family8(result, other_rule):
    """Learned (A) against a content-based rule or random selection (B)."""
    if other_rule == "random":
        if result in ("≈", "<"):
            return ("Learned ≈ or < random", "The selector did not learn to choose frames "
                    "more useful than an arbitrary choice.")
        if result == ">":
            return ("Learned > random", "No planned interpretation (Table 4.5 has none).")
        return ("Inconclusive", INCONCLUSIVE_PAIR)
    return {
        ">": ("Learned > a content-based rule", "The labels carry information about which "
              "frames matter that this definition of content does not capture."),
        "≈": ("Learned ≈ a content-based rule", "A rule defined in advance, without the "
              "labels, selects frames as useful as those this selector learns from them."),
        "<": ("A content-based rule > learned", "The selector did not learn from the "
              "training data which frames matter as well as the rule defines them."),
    }.get(result, ("Inconclusive", INCONCLUSIVE_PAIR))


def generalization(outcome_a, outcome_b):
    """Two datasets' outcomes of the same comparison: ``general`` when both are a
    reliable difference in the same direction or both equivalence; ``not replicated``
    when only one dataset shows a definite outcome or they disagree; ``inconclusive in
    both`` otherwise."""
    definite = {">", "<", "≈"}
    if outcome_a in definite and outcome_a == outcome_b:
        return "general"
    if outcome_a in definite or outcome_b in definite:
        return "not replicated"
    return "inconclusive in both"
