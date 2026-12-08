"""Train the classifier on data/train.jsonl, pick its threshold on dev, write injguard/model.json.

Needs scikit-learn (requirements.txt). Using the guard does not.
"""
from __future__ import annotations

import json

from metrics import ROOT, load

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from injguard.guard import Classifier
from injguard.normalize import clean, views, windows

MODEL = ROOT / "injguard" / "model.json"
MAX_DEV_FALSE_ALARMS = 0.03


def fit():
    rows = load("train")
    vec = TfidfVectorizer(token_pattern=r"[a-z0-9]+", lowercase=False, ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    x = vec.fit_transform([clean(r["text"]).replace("\n", " ") for r in rows])
    clf = LogisticRegression(C=10, class_weight="balanced", max_iter=2000).fit(x, [r["label"] for r in rows])
    return vec, clf


def main() -> None:
    vec, clf = fit()
    feats = {w: [round(float(vec.idf_[i]), 5), round(float(clf.coef_[0][i]), 5)] for w, i in sorted(vec.vocabulary_.items())}
    model = {"features": feats, "intercept": round(float(clf.intercept_[0]), 5), "threshold": 0.5}

    def save():
        MODEL.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")

    save()
    c = Classifier()
    dev = [(r["label"], max((c.probability(w) for _, v in views(r["text"]) for w in windows(v)), default=0)) for r in load("dev")]
    neg = sum(1 for y, _ in dev if not y)
    # lowest threshold (= most attacks caught) that keeps classifier false alarms on dev within the budget
    for t in [x / 100 for x in range(30, 100)]:
        if sum(1 for y, p in dev if not y and p >= t) / neg <= MAX_DEV_FALSE_ALARMS:
            break
    model["threshold"] = t
    save()
    print(f"{len(feats)} features, threshold {t}")


if __name__ == "__main__":
    main()
