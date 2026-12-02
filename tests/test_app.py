"""Тесты интерфейса через AppTest на моке (app/TECH.md, «Как запустить и проверить»)."""
from __future__ import annotations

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
