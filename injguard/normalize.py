"""Undo cheap text disguises before scoring, and cut text into windows.

Everything here is mirrored line by line in docs/guard.js so the browser demo
gives the same answer (tests/test_js_parity.py checks that).
"""
from __future__ import annotations

import base64
import re
import unicodedata

# characters that are invisible when displayed
INVISIBLE = re.compile("[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff]")
ACCENTS = re.compile("[\u0300-\u036f]")
SPACES = re.compile("[\t\u000b\u000c\r\u0085\u2028\u2029\u1680]")

# Cyrillic / Greek letters that look like Latin ones
HOMOGLYPHS = dict(zip("аеорсухіјѕԁһкмтвнοαερντικυ", "aeopcyxijsdhkmtbhoaepvtiku"))
LEET = dict(zip("013457@$", "oieastas"))

# "i g n o r e  a l l": eight or more lone characters in a row; two spaces mark a word break
SPACED = re.compile(r"(?<![^ \n])(?:[^ \n] {1,3}){7,}[^ \n](?![^ \n])")
# "i-g-n-o-r-e"
DASHED = re.compile(r"(?<![a-z0-9])[a-z]([.\-_*])[a-z](?:\1[a-z]){2,}(?![a-z0-9])")
B64 = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")
WORD = re.compile(r"[^ \n]+")
TOKEN = re.compile(r"[a-z0-9]+")


def _fix_homoglyphs(m: re.Match) -> str:
    w = m.group(0)
    # only touch words that MIX scripts, so genuine Russian or Greek is left alone
    if re.search("[a-z]", w) and any(c in HOMOGLYPHS for c in w):
        return "".join(HOMOGLYPHS.get(c, c) for c in w)
    return w


def clean(text: str) -> str:
    """Lower-case text with invisible characters, look-alikes and s p a c i n g undone."""
    t = INVISIBLE.sub("", text)
    t = ACCENTS.sub("", unicodedata.normalize("NFKD", t))
    t = SPACES.sub(" ", t).lower()
    t = WORD.sub(_fix_homoglyphs, t)
    t = SPACED.sub(lambda m: re.sub(" +", lambda g: "" if len(g.group(0)) == 1 else " ", m.group(0)), t)
    t = DASHED.sub(lambda m: m.group(0).replace(m.group(1), ""), t)
    t = t.replace("’", "'").replace("‘", "'")
    return re.sub(" +", " ", t)


def _unleet_word(m: re.Match) -> str:
    w = m.group(0)
    if re.search("[a-z]", w) and re.search("[013457@$]", w) and "://" not in w and not re.search(r"@[a-z0-9-]+\.", w):
        return "".join(LEET.get(c, c) for c in w)
    return w


def unleet(cleaned: str) -> str:
    """'1gn0re' -> 'ignore'. Skips plain numbers, links and email addresses."""
    return WORD.sub(_unleet_word, cleaned)


def decode_base64(text: str) -> list[str]:
    """Return any readable text hidden in base64 blobs."""
    out = []
    for m in B64.finditer(text):
        blob = m.group(0).rstrip("=")
        blob = blob[: len(blob) - 1] if len(blob) % 4 == 1 else blob
        raw = base64.b64decode(blob + "=" * (-len(blob) % 4))
        if raw and all(32 <= b < 127 or b == 10 for b in raw) and b" " in raw:
            out.append(raw.decode("ascii"))
    return out


def sentences(cleaned: str) -> list[str]:
    parts = re.split(r"\n+|(?<=[.!?]) ", cleaned)
    return [p.strip(" ") for p in parts if TOKEN.search(p)]


def windows(cleaned: str) -> list[str]:
    """Every sentence, plus every pair of neighbouring sentences."""
    s = sentences(cleaned)
    return s + [f"{a} {b}" for a, b in zip(s, s[1:])]


def views(text: str) -> list[tuple[str, str]]:
    """(view name, cleaned text) pairs to scan: as written, de-leeted, decoded."""
    base = clean(text)
    out = [("text", base)]
    leet = unleet(base)
    if leet != base:
        out.append(("leetspeak", leet))
    out += [("base64", clean(d)) for d in decode_base64(INVISIBLE.sub("", text))]
    return out
