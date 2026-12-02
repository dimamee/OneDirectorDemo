"""Выгрузка DealsList (SQL-фикстура) → data/out/deals.parquet по контракту §6.
Описан в scraper/TECH.md. Запуск: python -m scraper.load_sql [--selfcheck]
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

from contracts import FIXTURES, OUT, validate

SQL = FIXTURES / "etender_deals_1000.sql"


def load(path: Path = SQL) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Нет файла выгрузки: {path}")
    con = sqlite3.connect(":memory:")
    con.executescript(path.read_text(encoding="utf-8"))
    r = pd.read_sql_query("SELECT * FROM etender_deals", con)
    con.close()
    return map_raw(r)


def map_raw(r: pd.DataFrame) -> pd.DataFrame:
    """Сырые колонки DealsList → колонки контракта §6 (общий для SQL и API)."""
    return pd.DataFrame({
        "deal_id": r["deal_id"].astype("int64"),
        "lot_url": "https://etender.uzex.uz/lot/" + r["trade_id"].astype(str),
        "customer_inn": r["customer_inn"].astype("string").astype(object),
        "customer_name": r["customer_name"],
        "title": r["category_name"],
        "date": pd.to_datetime(r["deal_date"]),  # наивное, Ташкент
        "start_price": r["start_cost"].astype(float),
        "contract_sum": r["deal_cost"].astype(float),
        "winner_inn": r["provider_inn"].astype(object),
        "winner_name": r["provider_name"],
        "n_participants": r["participants_count"].fillna(0).astype("int64"),
        "currency": r["currency_name"],
        "trade_id": r["trade_id"],
        "deal_status": r["deal_status_name"],
    })


def main() -> None:
    df = load()
    validate(df, "deals")
    if "--selfcheck" in sys.argv:
        assert len(df) == 1000 and df["deal_id"].is_unique
        assert df["winner_inn"].isna().sum() == 35
        print("selfcheck ok:", len(df), "сделок")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "deals.parquet", index=False)
    print(f"deals.parquet: {len(df)} сделок, {df['date'].min():%d.%m.%Y}–{df['date'].max():%d.%m.%Y}")
    print(f"заказчиков {df['customer_inn'].nunique()}, победителей {df['winner_inn'].nunique()}, "
          f"без победителя {df['winner_inn'].isna().sum()}, не в сумах {(df['currency'] != 'Сум').sum()}")


if __name__ == "__main__":
    main()
