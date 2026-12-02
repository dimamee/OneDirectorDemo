"""Экран 3 «Лоты группы»: лоты, где встречались фирмы группы, со ссылками на etender.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app.pages_.common import group_picker, load_group_safe
from app.ui import money


def table(lots: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "№ лота": lots["lot_url"].astype(str),
        "Заказчик": lots["customer_name"].astype(str),
        "Дата": pd.to_datetime(lots["date"]).dt.strftime("%d.%m.%Y"),
        "Стартовая цена": lots["start_price"].map(money),
        "Сумма договора": lots["contract_sum"].map(money),
        "Победитель": lots["winner_name"].fillna("—").astype(str),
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
