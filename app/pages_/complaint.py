"""Экран 4 «По жалобе»: поиск пар по номеру лота или ИНН, переход в карточку группы.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app import data_api
from app.pages_.common import open_card, section
from app.pages_.supplier import section_supplier_by_inn
from app.ui import band_badge


def render() -> None:
    st.title("По жалобе")
    with st.form("search"):
        query = st.text_input("Номер лота или ИНН", key="query", placeholder="например, 4100123 или 301234567")
        submitted = st.form_submit_button("Найти", type="primary")
    if submitted:
        st.session_state["last_query"] = query.strip()
    q = st.session_state.get("last_query")
    if q is None:
        return
    if not q:
        st.warning("Введите номер лота или ИНН.")
        return
    if q.isdigit() and len(q) >= 9:  # похоже на ИНН — сначала индекс поставщика, если фирма есть
        section(section_supplier_by_inn, q)
    try:
        res = data_api.search(q)
    except Exception:
        st.error("Не удалось выполнить поиск. Попробуйте ещё раз.")
        return
    if res is None or res.empty:
        st.info("Ничего не найдено. Проверьте номер лота или ИНН.")
        return
    st.markdown(f"**Найдено пар: {len(res)}**")
    for i, r in res.reset_index(drop=True).iterrows():
        c1, c2 = st.columns([4, 1])
        with c1:
            st.markdown(
                f"**{r['firm_a_name']} — {r['firm_b_name']}** &nbsp; {band_badge(str(r['band']))}  \n"
                f"Балл правил: **{int(r['rule_score'])}** · Оценка модели: **{float(r['model_score']):.2f}**"
                + (f" · Группа **{r['group_id']}**" if pd.notna(r["group_id"]) and r["group_id"] else ""),
                unsafe_allow_html=True)
        with c2:
            if pd.notna(r["group_id"]) and r["group_id"]:
                if st.button("Открыть карточку группы", key=f"open_{i}", width="stretch"):
                    open_card(str(r["group_id"]))
        st.divider()
