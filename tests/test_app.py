"""Тесты интерфейса через AppTest на моке (app/TECH.md, «Как запустить и проверить»)."""
from __future__ import annotations

import importlib
import os

os.environ["APP_USE_MOCK"] = "1"  # тесты интерфейса — только на моке, data/out не трогаем (запрос A от 2026-12-03)
import app.data_api as _data_api  # noqa: E402

if not _data_api.USING_MOCK:
    importlib.reload(_data_api)
assert _data_api.USING_MOCK

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "main.py")
APP_DIR = Path(APP).parent
PAGES = ["Очередь недели", "Карточка группы", "Лоты группы", "По жалобе", "Модель"]
FORBIDDEN = ["картель", "сговор установлен", "нарушитель", "штраф"]


def run(page: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["page"] = page
    return at.run()


@pytest.mark.parametrize("page", PAGES)
def test_page_opens(page: str) -> None:
    at = run(page)
    assert not at.exception, [e.value for e in at.exception]


def test_queue_rows() -> None:
    at = run("Очередь недели")
    assert at.dataframe[0].value.shape[0] == 10
    at.slider[0].set_value(5).run()
    assert at.dataframe[0].value.shape[0] == 5


def test_queue_open_card() -> None:
    at = run("Очередь недели")
    at.button[0].click().run()
    assert at.session_state["page"] == "Карточка группы" and not at.exception


def test_no_forbidden_words() -> None:
    for f in APP_DIR.rglob("*.py"):
        text = f.read_text(encoding="utf-8").lower()
        for w in FORBIDDEN:
            assert not re.search(w, text), f"{w} в {f.name}"


def test_complaint_empty_and_missing() -> None:
    at = run("По жалобе")
    at.button[0].click().run()
    assert not at.exception and any("Введите" in w.value for w in at.warning)
    at.text_input[0].set_value("999999999999")
    at.button[0].click().run()
    assert not at.exception and any("Ничего не найдено" in i.value for i in at.info)


def test_complaint_hit_opens_card() -> None:
    from app import mock_api
    lot = str(int(mock_api.load_group("G03")["lots"]["deal_id"].iloc[0]))
    at = run("По жалобе")
    at.text_input[0].set_value(lot)
    at.button[0].click().run()
    assert len(at.button) > 1
    at.button[1].click().run()
    assert at.session_state["page"] == "Карточка группы" and at.session_state["group_id"] == "G03"


def test_model_page_metrics() -> None:
    at = run("Модель")
    labels = [m.label for m in at.metric]
    assert labels == ["ROC-AUC", "Precision@10", "Precision@50", "Ловушки в топ-50"]


def test_card_feedback_and_retrain() -> None:
    at = run("Карточка группы")
    assert any("ЗРУ-1115" in m.value for m in at.markdown)
    at.button(key="fb_confirmed").click().run()
    assert any("Подтвердилось" in s.value for s in at.success)
    at.button(key="retrain").click().run()
    assert not at.exception and any("→" in s.value for s in at.success)


def test_no_caption_small_text() -> None:
    for f in APP_DIR.rglob("*.py"):
        assert "st.caption" not in f.read_text(encoding="utf-8"), f.name


def test_api_failure_shows_message(monkeypatch: pytest.MonkeyPatch) -> None:
    import streamlit as st

    from app import data_api

    def boom(*_a: object, **_k: object) -> None:
        raise RuntimeError("нет данных")

    st.cache_data.clear()
    monkeypatch.setattr(data_api, "load_group", boom)
    monkeypatch.setattr(data_api, "load_queue", boom)
    for page in ["Очередь недели", "Карточка группы", "Лоты группы"]:
        at = run(page)
        assert not at.exception, page
    at = run("Очередь недели")
    assert any("Не удалось" in e.value for e in at.error)
    st.cache_data.clear()


def test_incomplete_real_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """Реальный API может отдать неполные данные — экраны не падают."""
    import pandas as pd
    import streamlit as st

    from app import data_api, mock_api

    def partial_group(gid: str) -> dict:
        g = dict(mock_api.load_group("G01"))
        for k in ["shap_top3", "market", "discount_context", "legal_explanations", "facts"]:
            g.pop(k)
        g["lots"] = g["lots"].drop(columns=["winner_name"])
        g["group"] = {**g["group"], "model_score": float("nan")}
        return g

    def nan_queue(n: int = 10) -> pd.DataFrame:
        q = mock_api.load_queue(n).copy()
        q.loc[0, "model_score"] = float("nan")
        q.loc[1, "sum_at_risk"] = float("nan")
        return q

    st.cache_data.clear()
    monkeypatch.setattr(data_api, "load_group", partial_group)
    monkeypatch.setattr(data_api, "load_queue", nan_queue)
    for page in PAGES:
        assert not run(page).exception, page
    st.cache_data.clear()
