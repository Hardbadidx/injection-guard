"""python -m injguard "text"  |  python -m injguard --file doc.txt  (exit code 1 = flagged)"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .guard import MODES, InjectionGuard


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="injguard", description="Scan text for prompt injection.")
    p.add_argument("text", nargs="?", help="text to scan (or use --file, or pipe text in)")
    p.add_argument("--file", type=Path)
    p.add_argument("--mode", choices=MODES, default="combined")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    text = a.file.read_text(encoding="utf-8") if a.file else a.text if a.text is not None else sys.stdin.read()
    r = InjectionGuard(a.mode).scan(text)
    if a.json:
        print(json.dumps(r.to_dict(), indent=2))
    else:
        print("FLAGGED" if r.flagged else "clean")
        print(f"  rule score {r.rule_score:.1f} (flags at 1.0) | classifier probability {r.probability:.2f}")
        for why in r.reasons:
            print(f"  - {why}")
        if r.flagged:
            print(f"  evidence [{r.view}]: {r.evidence}")
    return int(r.flagged)


if __name__ == "__main__":
    sys.exit(main())
