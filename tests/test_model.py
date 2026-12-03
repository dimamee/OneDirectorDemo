import re

import pandas as pd
import pytest

from pipeline.features import FEATURES
from pipeline.model import HOLDOUT, run
from pipeline.pairs import build_pairs
from pipeline.synth import build


@pytest.fixture(scope="module")
def result():
    t = build(42, n_bg_lots=1500)
    reg = t["registry"].assign(confirmed=t["registry"]["confirmed"].astype(bool))
    p = build_pairs(t["synth_deals"], t["synth_bids"], reg)
    out, m = run(p, t["synth_labels"], save=False)
    return out.merge(t["synth_labels"], on="pair_id", how="left"), m


def test_no_price_or_rule_features():
    assert not [f for f in FEATURES if re.search(r"price|cost|discount|score|band|rule|H[123]|P[123]", f)]


def test_holdout_metrics(result):
    _, m = result
    assert HOLDOUT == ["rotation", "market_split"]
    assert m["metrics"]["roc_auc"] > 0.8 and m["metrics"]["p_at_10"] >= 0.7


def test_traps_not_in_top10(result):
    d, _ = result
    assert not d.sort_values("model_score", ascending=False).head(10)["is_trap"].fillna(False).any()


def test_shap_top3_present(result):
    import json
    d, _ = result
    t = json.loads(d["shap_top3"].iloc[0])
    assert len(t) == 3 and {"feature", "text_ru", "value", "effect"} <= set(t[0])


def test_real_pairs_not_trained_as_negatives():
    """Реальные пары без отметки инспектора не попадают в обучение; с отметкой — попадают с весом 5."""
    from pipeline.model import labelled
    pairs = pd.DataFrame({"pair_id": ["S00000001|S00000002", "1|2", "3|4"], "firm_a": ["S00000001", "1", "3"], "firm_b": ["S00000002", "2", "4"],
                          "group_id": [None, "G01", "G02"]})
    labels = pd.DataFrame({"pair_id": ["S00000001|S00000002"], "synth_type": ["cover"], "label": [1], "is_trap": [False]})
    fb = pd.DataFrame({"group_id": ["G01"], "label": ["false_alarm"]})
    d = labelled(pairs, labels, fb)
    assert d["synthetic"].tolist() == [True, False, False]
    assert (d["synthetic"] | (d["w"] > 1)).tolist() == [True, True, False]
