"""Тесты блока «Индекс поставщика» на моке (app/TECH.md, «Индекс поставщика»)."""
from __future__ import annotations

import os

os.environ["APP_USE_MOCK"] = "1"  # только мок, data/out не трогаем
from pathlib import Path

import app.data_api as data_api
from app import mock_api
from streamlit.testing.v1 import AppTest

assert data_api.USING_MOCK
APP = str(Path(__file__).resolve().parents[1] / "app" / "main.py")
KEYS = {"inn", "name", "n_part", "wins", "S", "band", "confidence", "features", "b1", "top_partner", "explanation_f1"}


def _firms(gid: str = "G01") -> list[str]:
    return mock_api.load_group(gid)["firms"]["firm_inn"].tolist()


def run(page: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["page"] = page
    return at.run()


def test_mock_supplier_kinds() -> None:
    sups = [mock_api.load_supplier(i) for i in _firms("G01")]  # высокий, средний, «недостаточно данных», None
    assert sups[0]["band"] == "высокий" and sups[1]["band"] == "средний"
    assert sups[2]["S"] is None and sups[2]["confidence"] == "недостаточно данных" and sups[2]["explanation_f1"] is None
    assert sups[3] is None and mock_api.load_supplier("000") is None
    assert set(sups[0]) == KEYS and set(sups[0]["features"]) == {f"f{i}" for i in range(1, 9)}
    assert set(sups[0]["explanation_f1"]) == {"ru", "uz"}


def test_data_api_has_load_supplier() -> None:
    assert data_api.load_supplier(_firms()[0])["S"] is not None


def test_card_shows_supplier_block() -> None:
    at = run("Карточка группы")
    assert not at.exception, [e.value for e in at.exception]
    text = " ".join(m.value for m in at.markdown)
    assert "Индекс поставщика" in " ".join(s.value for s in at.subheader)
    assert "Недостаточно данных" in text and "фирмы нет в данных" in text
    assert "78 из 100" in " ".join(m.value for m in at.metric)
    assert any("Участвовал в" in m.value for m in at.markdown)  # объяснение f1 (ru) под вкладкой
    assert text.count("ЗРУ-1115") >= 2  # плашка вверху карточки и в блоке


def test_insufficient_data_shows_no_number() -> None:
    from app.pages_ import supplier

    assert not supplier._has_score({"S": None, "confidence": "недостаточно данных"})
    assert not supplier._has_score({"S": 40.0, "confidence": "недостаточно данных"})
    assert supplier._has_score({"S": 40.0, "confidence": "низкая"})


def test_complaint_by_inn_shows_supplier() -> None:
    at = run("По жалобе")
    at.text_input[0].set_value(_firms()[0])
    at.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Индекс поставщика" in s.value for s in at.subheader)
    at.text_input[0].set_value("999999999999")
    at.button[0].click().run()
    assert not at.exception and not any("Индекс поставщика" in s.value for s in at.subheader)
