"""Единая точка данных для интерфейса: реальный pipeline.api, если он готов, иначе мок (APP_USE_MOCK=1 — всегда мок).
Справка — brief.api.get_brief или заглушка. Описан в app/TECH.md, раздел «Вход → выход».
"""
from __future__ import annotations

import os
from types import ModuleType
from typing import Callable

from app import mock_api


def _pick_api() -> tuple[ModuleType, bool]:
    if os.environ.get("APP_USE_MOCK") == "1":  # тесты и демо без данных: мок, ничего не пишем в data/out
        return mock_api, True
    try:
        from pipeline import api as real  # type: ignore[attr-defined]
        if real.ready():
            return real, False
    except Exception:
        pass
    return mock_api, True


def _pick_brief() -> Callable[..., dict | None]:
    try:
        from brief.api import get_brief as real_brief  # type: ignore[import-not-found]
        return real_brief
    except Exception:
        def _no_brief(group_id: str, facts: dict | None = None) -> dict | None:
            return None
        return _no_brief


api, USING_MOCK = _pick_api()
get_brief = _pick_brief()

ready = api.ready
load_queue = api.load_queue
load_group = api.load_group
search = api.search
record_feedback = api.record_feedback
retrain = api.retrain
load_model_page = api.load_model_page


def _no_supplier(inn: str) -> dict | None:
    return None


load_supplier = getattr(api, "load_supplier", _no_supplier)  # старый pipeline.api без индекса — блок покажет «нет данных»


def selfcheck() -> None:
    q = load_queue(10)
    g = load_group(q["group_id"].iloc[0])
    print("data_api selfcheck ok: USING_MOCK =", USING_MOCK, "| групп в очереди:", len(q),
          "| фирм в первой:", len(g["firms"]), "| справка:", get_brief(q["group_id"].iloc[0], g["facts"]) is not None)


if __name__ == "__main__":
    selfcheck()
