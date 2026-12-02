"""Полный прогон на малой синтетике во временной папке + контракт API (§6)."""
import json
import re
import time

import pandas as pd
import pytest

import contracts


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("out")
    import pipeline.api, pipeline.groups, pipeline.model, pipeline.pairs, run_pipeline
    mods = [contracts, pipeline.api, pipeline.groups, pipeline.model, pipeline.pairs, run_pipeline]
    old = [m.OUT for m in mods]
    for m in mods:
        m.OUT = tmp
    import sys
    argv, sys.argv = sys.argv, ["run_pipeline", "--synth", "--sample", "500"]
    t = time.time()
    run_pipeline.main()
    assert time.time() - t < 60
    sys.argv = argv
    pipeline.api._clear()
    yield tmp
    for m, o in zip(mods, old):
        m.OUT = o
    pipeline.api._clear()


def test_files_and_ready(out):
    from pipeline import api
    assert api.ready()
    g = pd.read_parquet(out / "groups.parquet")
    contracts.validate(g, "groups")
    assert set(g["status"]) <= {"queue", "reserve", "watch"} and (g["status"] == "queue").sum() <= 10


def test_queue_and_group(out):
    from pipeline import api
    q = api.load_queue(5)
    assert list(q.columns) == ["group_id", "rank", "rule_score", "band", "model_score", "families", "n_episodes", "sum_at_risk", "status", "synthetic"]
    assert q["synthetic"].dtype == bool
    g = api.load_group(q["group_id"].iloc[0])
    assert {"group", "firms", "edges", "signals", "shap_top3", "market", "legal_explanations", "discount_context", "lots", "facts"} <= set(g)
    assert list(g["firms"].columns) == ["firm_inn", "firm_name", "alias"]
    assert g["signals"] and all(s["law"] for s in g["signals"])
    assert "526876" not in " ".join(g["lots"]["lot_url"])
    with pytest.raises(KeyError):
        api.load_group("G999")


def test_facts_have_no_ids(out):
    txt = "".join(f.read_text(encoding="utf-8") for f in (out / "facts").glob("G*.json"))
    assert not re.findall(r'"\d{9,}"', txt) and not re.search(r"S\d{8}", txt)       # ни ИНН, ни внутренних ключей фирм
    f = json.loads((out / "facts" / "G01.json").read_text(encoding="utf-8"))
    assert {"group_id", "firms", "band", "rule_score", "market", "signals", "shap_top3", "legal_explanations", "discount_context"} <= set(f)
    assert not re.search(r"картел|сговор установлен|нарушител|штраф", txt, re.I)


def test_search_feedback_retrain(out):
    from pipeline import api
    assert api.search("").empty and api.search("nonexistent").empty
    g = api.load_group("G01")
    hit = api.search(g["firms"]["firm_inn"].iloc[0])
    assert not hit.empty and list(hit.columns)[0] == "pair_id"
    with pytest.raises(ValueError):
        api.record_feedback("G01", "bad")
    api.record_feedback("G01", "false_alarm")
    r = api.retrain()
    assert {"metrics", "moved"} <= set(r)
    q = api.load_queue(50)
    assert q.set_index("group_id").loc["G01", "status"] == "watch"      # «ложная тревога» убирает группу из очереди
    assert api.load_model_page()["metrics"]["roc_auc"] > 0.5


def test_analytics_on_real_outputs():
    """Дашборд: показатели считаются по собранным data/out (read-only), без ИНН и названий фирм."""
    if not (contracts.OUT / "groups.parquet").exists() or not (contracts.OUT / "deals.parquet").exists():
        pytest.skip("нет data/out")
    from pipeline.analytics import compute
    a = compute()
    assert {"coverage", "competition", "concentration", "detection", "groups", "model", "feedback"} <= set(a)
    assert a["coverage"]["n_deals"] > 0 and 0 <= a["competition"]["single_bidder_pct"] <= 100
    assert not re.search(r"\b\d{9}\b", json.dumps(a["groups"], ensure_ascii=False))
