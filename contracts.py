"""Контракт данных (CLAUDE.md §6): пути, полосы, схемы, validate().
Описан в pipeline/TECH.md. Менять только A.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "data" / "out"
FIXTURES = ROOT / "tests" / "fixtures"

BANDS = ["Приоритетная проверка", "Требует проверки", "Наблюдение", "Фон", "Нет признаков"]


def band_of(score: int) -> str:
    if score >= 70:
        return BANDS[0]
    if score >= 45:
        return BANDS[1]
    if score >= 25:
        return BANDS[2]
    if score >= 1:
        return BANDS[3]
    return BANDS[4]


# Даты: datetime64[ns], наивные, местное время Ташкента (так приходят из etender).
# Типы: int / float / str / bool / datetime / list (list[str] в parquet).
SCHEMAS: dict[str, dict[str, str]] = {
    "deals": {"deal_id": "int", "lot_url": "str", "customer_inn": "str", "customer_name": "str",
              "title": "str", "date": "datetime", "start_price": "float", "contract_sum": "float",
              "winner_inn": "str", "n_participants": "int"},
    "bids": {"deal_id": "int", "firm_inn": "str", "firm_name": "str", "is_winner": "bool"},
    "markets": {"deal_id": "int", "market_id": "int"},
    "pairs": {"pair_id": "str", "firm_a": "str", "firm_b": "str", "n_episodes": "int",
              "people_score": "float", "history_score": "float", "rule_score": "int",
              "band": "str", "model_score": "float", "group_id": "str"},
    "groups": {"group_id": "str", "firms": "list", "rule_score": "int", "band": "str",
               "model_score": "float", "families": "str", "n_episodes": "int",
               "sum_at_risk": "float", "status": "str", "rank": "int"},
}

_NULLABLE = {"winner_inn", "group_id"}


def _ok(s: pd.Series, kind: str) -> bool:
    t = pd.api.types
    if kind == "int":
        return t.is_integer_dtype(s)
    if kind == "float":
        return t.is_float_dtype(s) or t.is_integer_dtype(s)
    if kind == "bool":
        return t.is_bool_dtype(s)
    if kind == "datetime":
        return t.is_datetime64_any_dtype(s)
    if kind == "str":
        return t.is_string_dtype(s) or t.is_object_dtype(s)
    if kind == "list":
        return t.is_object_dtype(s) or isinstance(s.dtype, pd.ArrowDtype)
    return False


def validate(df: pd.DataFrame, name: str) -> None:
    """Проверяет колонки и типы по SCHEMAS[name]; лишние колонки разрешены."""
    if name not in SCHEMAS:
        raise ValueError(f"validate: неизвестная таблица '{name}'")
    for col, kind in SCHEMAS[name].items():
        if col not in df.columns:
            raise ValueError(f"{name}: нет колонки '{col}'")
        if not _ok(df[col], kind):
            raise ValueError(f"{name}: колонка '{col}' должна быть {kind}, а не {df[col].dtype}")
