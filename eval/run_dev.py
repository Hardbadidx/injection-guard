"""Score the dev set (the one the rules were developed against) -> eval/dev_results.json"""
import json

from metrics import ROOT, evaluate, fingerprint, load, show

if __name__ == "__main__":
    res = {"split": "dev", "fingerprint": fingerprint(), **evaluate(load("dev"))}
    (ROOT / "eval" / "dev_results.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    show("DEV", res)
