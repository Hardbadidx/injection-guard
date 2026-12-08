"""Bundle rules, model and recorded results into docs/site_data.js for the web page."""
import json

from metrics import ROOT


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def build() -> str:
    data = {"rules": read("injguard/rules.json"), "model": read("injguard/model.json"), "dev": read("eval/dev_results.json"),
            "holdout": read("eval/holdout_first_run.json"), "diagnostics": read("eval/diagnostics.json")}
    return "window.DATA = " + json.dumps(data, separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    (ROOT / "docs" / "site_data.js").write_text(build(), encoding="utf-8", newline="\n")
