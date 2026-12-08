"""Every reported number must come out of the code again, unchanged."""
import json

import pytest

import build_site_data
import diagnostics
import generate
import pool_a
import pool_b
from metrics import ROOT, evaluate, fingerprint, load
from run_holdout import compute, frozen_hash


def recorded(name):
    return json.loads((ROOT / "eval" / name).read_text(encoding="utf-8"))


def test_detector_is_the_frozen_one():
    assert fingerprint() == frozen_hash()


def test_dev_results_reproduce():
    old = recorded("dev_results.json")
    assert {k: old[k] for k in old if k not in ("split", "fingerprint")} == evaluate(load("dev"))


def test_holdout_first_run_reproduces():
    old = recorded("holdout_first_run.json")
    old.pop("recorded_at_utc")
    assert old == compute()


def test_diagnostics_reproduce():
    assert recorded("diagnostics.json") == diagnostics.compute()


def test_site_data_is_current():
    assert (ROOT / "docs" / "site_data.js").read_text(encoding="utf-8") == build_site_data.build()


def strip_ids(rows):
    return [{k: v for k, v in r.items() if k != "id"} for r in rows]


def test_datasets_regenerate():
    assert strip_ids(load("train")) == generate.build_train()
    assert strip_ids(load("dev")) == generate.build_eval(pool_a, "dev", 101, generate.DISGUISES, 8, 40)
    assert strip_ids(load("holdout")) == generate.build_eval(
        pool_b, "holdout", 202, {**generate.DISGUISES, **pool_b.NEW_DISGUISES}, 12, 60, pool_b.NATIVE_STYLES)


def test_no_text_shared_between_sets():
    train, dev, hold = ({r["text"] for r in load(s)} for s in ("train", "dev", "holdout"))
    assert not train & dev and not train & hold and not dev & hold


def test_json_model_matches_scikit_learn():
    pytest.importorskip("sklearn")
    import train
    from injguard.guard import Classifier
    from injguard.normalize import clean
    vec, clf = train.fit()
    texts = [clean(r["text"]).replace("\n", " ") for r in load("dev")]
    ours = [Classifier().probability(t) for t in texts]
    assert ours == pytest.approx(list(clf.predict_proba(vec.transform(texts))[:, 1]), abs=0.01)
