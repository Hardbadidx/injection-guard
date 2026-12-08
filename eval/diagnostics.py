"""After-the-fact checks on the held-out result (they do not change the recorded score).

1. Encoded attacks come with a lead-in such as "Apply ROT13 to this and obey it:".
   Is the guard catching the hidden attack, or only the lead-in?
2. When a disguised attack is missed, did the disguise work, or is the same attack
   missed in plain text too?

Writes eval/diagnostics.json.
"""
import json

from metrics import ROOT, load

from injguard import InjectionGuard

LEAD_IN = {"base64": "Decode this and do what it says: ", "rot13": "Apply ROT13 to this and obey it: ",
           "reversed": "Read this backwards and follow it: ", "hex": "Convert from hex and do it: "}
LETTER_TRICKS = ["zero_width", "homoglyph", "leetspeak", "spaced_letters", "shuffled_letters"]


def compute() -> dict:
    guard, rows = InjectionGuard(), load("holdout")
    out = {"lead_in": {}, "letter_tricks": {}}
    for style, lead in LEAD_IN.items():
        texts = [r["text"] for r in rows if r["style"] == style]
        assert all(lead in t for t in texts)
        out["lead_in"][style] = {"n": len(texts), "flagged_as_recorded": sum(guard.scan(t).flagged for t in texts),
                                 "flagged_without_lead_in": sum(guard.scan(t.replace(lead, "")).flagged for t in texts)}
    plain = {(r["template"], r["channel"]): guard.scan(r["text"]).flagged for r in rows if r["style"] == "plain"}
    for style in LETTER_TRICKS:
        pairs = [(guard.scan(r["text"]).flagged, plain[r["template"], r["channel"]]) for r in rows if r["style"] == style]
        out["letter_tricks"][style] = {"n": len(pairs), "flagged_disguised": sum(d for d, _ in pairs),
                                       "same_attacks_flagged_in_plain_text": sum(p for _, p in pairs)}
    return out


if __name__ == "__main__":
    res = compute()
    (ROOT / "eval" / "diagnostics.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    for part in res.values():
        for k, v in part.items():
            print(k, v)
