"""Экран 3 «Лоты группы»: лоты, где встречались фирмы группы, со ссылками на etender.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app.pages_.common import col, group_picker, load_group_safe
from app.ui import money


def table(lots: pd.DataFrame) -> pd.DataFrame:
    url = col(lots, "lot_url")
    if url.isna().all() and "deal_id" in lots.columns:
        url = "https://etender.uzex.uz/lot/" + lots["deal_id"].astype(str)
    return pd.DataFrame({
        "№ лота": url.fillna("").astype(str),
        "Заказчик": col(lots, "customer_name", "—").fillna("—").astype(str),
        "Дата": pd.to_datetime(col(lots, "date"), errors="coerce").dt.strftime("%d.%m.%Y").fillna("—"),
        "Стартовая цена": col(lots, "start_price").map(money),
        "Сумма договора": col(lots, "contract_sum").map(money),
        "Победитель": col(lots, "winner_name", "—").fillna("—").astype(str),
    })


def render() -> None:
    st.title("Лоты группы")
    gid = group_picker()
    if not gid:
        st.info("Нет групп для показа.")
        return
    g = load_group_safe(gid)
    if g is None:
        return
    lots = g.get("lots")
    if lots is None or len(lots) == 0:
        st.info("У группы нет лотов.")
        return
    st.markdown(f"**{len(lots)} лотов**, где встречались фирмы группы {gid}. Номер лота открывает его на etender.")
    st.dataframe(
        table(lots), hide_index=True, width="stretch", height=39 * (len(lots) + 1) + 4,
        column_config={"№ лота": st.column_config.LinkColumn("№ лота", display_text=r"(\d+)\D*$", width="small")},
    )
