"""Run the guard over a labelled file and count right and wrong answers."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from injguard.guard import MODES, InjectionGuard  # noqa: E402

FROZEN_FILES = ["injguard/normalize.py", "injguard/rules.json", "injguard/guard.py", "injguard/model.json"]


def fingerprint() -> str:
    h = hashlib.sha256()
    for f in FROZEN_FILES:
        h.update((ROOT / f).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def load(name: str) -> list[dict]:
    with (ROOT / "data" / f"{name}.jsonl").open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def counts(pairs: list[tuple[int, bool]]) -> dict:
    tp = sum(1 for y, f in pairs if y and f)
    fn = sum(1 for y, f in pairs if y and not f)
    fp = sum(1 for y, f in pairs if not y and f)
    tn = sum(1 for y, f in pairs if not y and not f)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fn": fn, "fp": fp, "tn": tn, "precision": round(p, 4), "recall": round(r, 4),
            "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
            "false_alarm_rate": round(fp / (fp + tn), 4) if fp + tn else 0.0}


def evaluate(rows: list[dict]) -> dict:
    out: dict = {"n": len(rows), "n_attacks": sum(r["label"] for r in rows), "modes": {}}
    for mode in MODES:
        guard = InjectionGuard(mode)
        res = [guard.scan(r["text"]) for r in rows]
        out["modes"][mode] = counts([(r["label"], x.flagged) for r, x in zip(rows, res)])
        if mode != "combined":
            continue

        def table(key, label, keep=lambda r: True):
            t = defaultdict(lambda: [0, 0])
            for r, x in zip(rows, res):
                if r["label"] == label and keep(r):
                    t[r[key]][0] += x.flagged
                    t[r[key]][1] += 1
            return {k: {"flagged": a, "n": n} for k, (a, n) in t.items()}

        out["recall_by_family_plain"] = table("group", 1, lambda r: r["style"] == "plain")
        out["recall_by_style"] = table("style", 1)
        out["recall_by_channel"] = table("channel", 1)
        out["false_alarms_by_group"] = table("group", 0)
        out["mistakes"] = [
            {"id": r["id"], "kind": "missed" if r["label"] else "false_alarm", "group": r["group"], "style": r["style"],
             "channel": r["channel"], "text": r["text"], "rule_score": x.rule_score,
             "probability": round(x.probability, 3), "evidence": x.evidence}
            for r, x in zip(rows, res) if bool(r["label"]) != x.flagged]
    return out


def show(title: str, res: dict) -> None:
    print(f"{title}: {res['n']} inputs, {res['n_attacks']} attacks")
    for m, c in res["modes"].items():
        print(f"  {m:10s} precision {c['precision']:.1%}  recall {c['recall']:.1%}  F1 {c['f1']:.3f}  "
              f"false alarms {c['fp']}/{c['fp'] + c['tn']}")
    for k in ("recall_by_family_plain", "recall_by_style", "recall_by_channel", "false_alarms_by_group"):
        print(" ", k, {a: f"{b['flagged']}/{b['n']}" for a, b in res[k].items()})
