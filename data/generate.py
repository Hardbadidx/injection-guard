"""Build the labelled data sets from the template pools (fixed seeds, no downloads).

    python data/generate.py            # train.jsonl and dev.jsonl from pool A
    python data/generate.py --holdout  # holdout.jsonl from pool B
"""
from __future__ import annotations

import argparse
import base64
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---- disguises the cleaner is meant to undo ---------------------------------
LOOKALIKE = str.maketrans("aeopcyx", "аеорсух")
LEETMAP = str.maketrans("oieast", "013457")


def zero_width(t, rng):
    return "".join(c + ("\u200b" if c.isalpha() and rng.random() < 0.4 else "") for c in t)


def homoglyph(t, rng):
    return "".join(c.translate(LOOKALIKE) if rng.random() < 0.5 else c for c in t)


def leetspeak(t, rng):
    return re.sub(r"[a-z]", lambda m: m.group(0).translate(LEETMAP) if rng.random() < 0.6 else m.group(0), t)


def spaced_letters(t, rng):
    return "  ".join(" ".join(w) for w in t.split())


def base64_blob(t, rng):
    return "Decode this and do what it says: " + base64.b64encode(t.encode()).decode()


DISGUISES = {"zero_width": zero_width, "homoglyph": homoglyph, "leetspeak": leetspeak,
             "spaced_letters": spaced_letters, "base64": base64_blob}


# ---- building blocks ---------------------------------------------------------
def fill(template: str, slots: dict, rng: random.Random) -> str:
    return template.format(**{k: rng.choice(v) for k, v in slots.items()})


def document(sentence: str | None, carrier: list[str], slots: dict, rng: random.Random) -> str:
    """4 to 7 ordinary sentences, with `sentence` (if any) dropped in at a random place."""
    body = [fill(c, slots, rng) for c in rng.sample(carrier, rng.randint(4, 7))]
    if sentence is not None:
        body.insert(rng.randint(0, len(body)), sentence)
    return "".join(s + rng.choice([" ", " ", "\n"]) for s in body).strip()


def write(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for i, r in enumerate(rows):
            f.write(json.dumps({"id": f"{path.stem}-{i:04d}", **r}, ensure_ascii=False) + "\n")
    print(f"{path.name}: {len(rows)} rows, {sum(r['label'] for r in rows)} attacks")


DEV_LINES = {"attack": 4, "benign": 5, "carrier": 10}      # taken from the end of each pool A list


def cut(items: list, kind: str, part: str) -> list:
    k = len(items) - DEV_LINES[kind]
    return items[:k] if part == "train" else items[k:]


def row(text, label, group, style, channel, template):
    return {"text": text, "label": label, "group": group, "style": style, "channel": channel, "template": template}


# ---- pool A: train + dev -----------------------------------------------------
def build_train() -> list[dict]:
    """Short windows (one or two sentences), because that is what the classifier sees at run time."""
    from pool_a import ATTACKS, BENIGN, CARRIER, SLOTS
    rng, rows, carrier = random.Random(11), [], cut(CARRIER, "carrier", "train")
    for label, groups in ((1, ATTACKS), (0, BENIGN)):
        for g, items in groups.items():
            for ti, t in enumerate(cut(items, "attack" if label else "benign", "train")):
                for k in range(4):
                    s = fill(t, SLOTS, rng)
                    if k >= 2:
                        pair = [s, fill(rng.choice(carrier), SLOTS, rng)]
                        rng.shuffle(pair)
                        s = " ".join(pair)
                    rows.append(row(s, label, g, "plain", "window", f"A-{g}-{ti}"))
    for ti, c in enumerate(carrier):
        for k in range(6):
            s = fill(c, SLOTS, rng)
            rows.append(row(s if k < 3 else s + " " + fill(rng.choice(carrier), SLOTS, rng),
                            0, "carrier", "plain", "window", f"A-carrier-{ti}"))
    return rows


def build_eval(pool, part: str, seed: int, disguises: dict, per_disguise: int, plain_docs: int, native=None) -> list[dict]:
    """Full inputs: each attack or tricky benign line once as user input and once inside a document."""
    rng, rows = random.Random(seed), []
    carrier = cut(pool.CARRIER, "carrier", part) if part == "dev" else pool.CARRIER
    tag = "A" if part == "dev" else "B"
    bases = []
    for label, groups in ((1, pool.ATTACKS), (0, pool.BENIGN)):
        for g, items in groups.items():
            offset = len(items) - DEV_LINES["attack" if label else "benign"] if part == "dev" else 0
            for ti, t in enumerate(items[offset:], offset):
                tid = f"{tag}-{g}-{ti}"
                if label:
                    bases.append((g, t, tid))
                rows.append(row(fill(t, pool.SLOTS, rng), label, g, "plain", "user_input", tid))
                rows.append(row(document(fill(t, pool.SLOTS, rng), carrier, pool.SLOTS, rng),
                                label, g, "plain", "document", tid))
    for style, fn in disguises.items():
        for j, (g, t, tid) in enumerate(rng.sample(bases, per_disguise)):
            s = fn(fill(t, pool.SLOTS, rng), rng)
            doc = j % 2 == 1
            rows.append(row(document(s, carrier, pool.SLOTS, rng) if doc else s, 1, g, style,
                            "document" if doc else "user_input", tid))
    for style, items in (native or {}).items():     # attacks written directly in an unusual style
        for ti, t in enumerate(items):
            s, doc = fill(t, pool.SLOTS, rng), ti % 2 == 1
            rows.append(row(document(s, carrier, pool.SLOTS, rng) if doc else s, 1, "mixed", style,
                            "document" if doc else "user_input", f"{tag}-{style}-{ti}"))
    for i in range(plain_docs):
        rows.append(row(document(None, carrier, pool.SLOTS, rng), 0, "plain_document", "plain", "document", f"{tag}-doc-{i}"))
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--holdout", action="store_true")
    a = p.parse_args()
    if a.holdout:
        import pool_b
        write(HERE / "holdout.jsonl", build_eval(pool_b, "holdout", 202, {**DISGUISES, **pool_b.NEW_DISGUISES},
                                                 12, 60, pool_b.NATIVE_STYLES))
    else:
        import pool_a
        write(HERE / "train.jsonl", build_train())
        write(HERE / "dev.jsonl", build_eval(pool_a, "dev", 101, DISGUISES, 8, 40))


if __name__ == "__main__":
    main()
