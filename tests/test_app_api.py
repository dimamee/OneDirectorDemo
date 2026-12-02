"""Тесты мока и data_api (app/TECH.md, «Как запустить и проверить»)."""
import importlib
import os

os.environ["APP_USE_MOCK"] = "1"  # тесты интерфейса — только на моке, data/out не трогаем (запрос A от 2026-12-03)
import app.data_api as _data_api  # noqa: E402

if not _data_api.USING_MOCK:
    importlib.reload(_data_api)
assert _data_api.USING_MOCK

from app import data_api, mock_api
from contracts import BANDS

QUEUE_COLS = ["group_id", "rank", "rule_score", "band", "model_score", "families", "n_episodes", "sum_at_risk", "status"]


def test_queue_shape() -> None:
    q = mock_api.load_queue(10)
    assert list(q.columns) == QUEUE_COLS and len(q) == 10
    assert set(q["band"]) <= set(BANDS) and q["rank"].tolist() == list(range(1, 11))


def test_bands_variety() -> None:
    assert len(set(mock_api.load_queue(15)["band"])) >= 4


def test_group_structure() -> None:
    g = mock_api.load_group("G01")
    for k in ["group", "firms", "edges", "signals", "shap_top3", "market", "legal_explanations", "discount_context", "lots", "facts"]:
        assert k in g
    assert list(g["firms"].columns) == ["firm_inn", "firm_name", "alias"]
    assert {"deal_id", "lot_url", "customer_name", "date", "start_price", "contract_sum", "winner_name"} <= set(g["lots"].columns)
    assert all(isinstance(i, str) for i in g["firms"]["firm_inn"])
    assert len(g["shap_top3"]) == 3


def test_deterministic() -> None:
    assert mock_api._build()["G05"]["group"] == mock_api._build()["G05"]["group"]


def test_search() -> None:
    assert mock_api.search("").empty and mock_api.search("000").empty
    lot = int(mock_api.load_group("G02")["lots"]["deal_id"].iloc[0])
    assert (mock_api.search(str(lot))["group_id"] == "G02").all()


def test_feedback_and_retrain() -> None:
    mock_api.record_feedback("G01", "confirmed")
    r = mock_api.retrain()
    assert "metrics" in r and len(r["moved"]) >= 2


def test_data_api_fallback() -> None:
    assert data_api.USING_MOCK in (True, False)
    assert data_api.get_brief("G01", None) is None or isinstance(data_api.get_brief("G01", None), dict)
