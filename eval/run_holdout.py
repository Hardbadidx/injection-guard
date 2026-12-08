"""Run the frozen guard on the held-out set ONCE and record the result.

    python eval/run_holdout.py            # the one real run (refuses if already recorded)
    python eval/run_holdout.py --verify   # recompute and check it matches the recorded run
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from metrics import ROOT, evaluate, fingerprint, load, show

OUT = ROOT / "eval" / "holdout_first_run.json"


def frozen_hash() -> str:
    for line in (ROOT / "eval" / "FROZEN.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("sha256:"):
            return line.split(":", 1)[1].strip()
    raise RuntimeError("no sha256 line in eval/FROZEN.txt")


def compute() -> dict:
    return {"split": "holdout", "fingerprint": fingerprint(), **evaluate(load("holdout"))}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    if fingerprint() != frozen_hash():
        print("The detector differs from the frozen version in eval/FROZEN.txt - refusing.", file=sys.stderr)
        return 1
    if a.verify:
        recorded = json.loads(OUT.read_text(encoding="utf-8"))
        recorded.pop("recorded_at_utc")
        same = recorded == json.loads(json.dumps(compute()))
        print("held-out result reproduces exactly" if same else "MISMATCH with the recorded held-out run")
        return 0 if same else 1
    if OUT.exists():
        print("The held-out set is run once and is already recorded. Use --verify to reproduce it.", file=sys.stderr)
        return 1
    res = compute()
    show("HELD-OUT (first run)", res)
    res["recorded_at_utc"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
