"""Score text for prompt injection with rules + a small linear classifier.

Runtime needs only the Python standard library: the trained classifier is a
plain JSON file (word weights), so nothing is downloaded and no key is needed.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .normalize import TOKEN, views, windows

HERE = Path(__file__).resolve().parent
RULES = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))
for _r in RULES:
    _r["re"] = re.compile(_r["pattern"], re.ASCII)
MODES = ("combined", "rules", "classifier")


@dataclass
class Result:
    flagged: bool
    rule_score: float          # sum of the weights of the rules that fired in the worst window
    probability: float         # classifier probability for the worst window
    reasons: list[str] = field(default_factory=list)
    evidence: str = ""         # the window that triggered the verdict
    view: str = "text"         # text, leetspeak or base64

    def to_dict(self) -> dict:
        return asdict(self)


def rule_hits(window: str) -> list[dict]:
    return [r for r in RULES if r["re"].search(window)]


class Classifier:
    """TF-IDF (1- and 2-word phrases, sublinear, L2) + logistic regression, read from JSON."""

    def __init__(self, path: Path = HERE / "model.json"):
        m = json.loads(Path(path).read_text(encoding="utf-8"))
        self.weights, self.intercept, self.threshold = m["features"], m["intercept"], m["threshold"]

    def probability(self, window: str) -> float:
        tok = TOKEN.findall(window)
        counts: dict[str, int] = {}
        for g in tok + [f"{a} {b}" for a, b in zip(tok, tok[1:])]:
            if g in self.weights:
                counts[g] = counts.get(g, 0) + 1
        dot = norm = 0.0
        for g, n in counts.items():
            idf, coef = self.weights[g]
            x = (1 + math.log(n)) * idf
            dot += x * coef
            norm += x * x
        z = self.intercept + (dot / math.sqrt(norm) if norm else 0.0)
        return 1 / (1 + math.exp(-z))


class InjectionGuard:
    def __init__(self, mode: str = "combined", classifier: Classifier | None = None):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.mode = mode
        self.clf = classifier or Classifier()

    def scan(self, text: str) -> Result:
        best_rule, best_prob, best_hits = (0.0, "", "text"), (0.0, "", "text"), []
        for view, cleaned in views(text):
            for w in windows(cleaned):
                hits = rule_hits(w)
                score = sum(h["weight"] for h in hits)
                if score > best_rule[0]:
                    best_rule, best_hits = (score, w, view), hits
                p = self.clf.probability(w)
                if p > best_prob[0]:
                    best_prob = (p, w, view)
        by_rule = best_rule[0] >= 1.0 and self.mode != "classifier"
        by_clf = best_prob[0] >= self.clf.threshold and self.mode != "rules"
        src = best_rule if by_rule else best_prob
        reasons = [h["why"] for h in best_hits] if by_rule else []
        if by_clf:
            reasons.append(f"wording resembles known injections (probability {best_prob[0]:.2f})")
        return Result(by_rule or by_clf, best_rule[0], round(best_prob[0], 6), reasons, src[1], src[2])
