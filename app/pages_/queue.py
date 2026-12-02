"""Экран 1 «Очередь недели»: таблица групп по оценке модели + переход в карточку.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app.pages_.common import cached_queue, open_card
from app.ui import money

STATUS_RU = {"queue": "В очереди", "reserve": "Резерв", "watch": "Наблюдение"}


def table(q: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "№": q["rank"].astype(int),
        "Группа": q["group_id"].astype(str),
        "Балл правил (0–100)": q["rule_score"].astype(int),
        "Полоса": q["band"].astype(str),
        "Оценка модели": q["model_score"].astype(float),
        "Признаки": q["families"].astype(str),
        "Эпизоды": q["n_episodes"].astype(int),
        "Сумма под риском": q["sum_at_risk"].map(money),
        "Статус": q["status"].map(lambda s: STATUS_RU.get(s, s)),
    })


def render() -> None:
    st.title("Очередь недели")
    n = st.slider("Размер очереди", 5, 30, 10)
    try:
        q = cached_queue(n)
    except Exception:
        st.error("Не удалось загрузить очередь. Проверьте, что данные подготовлены.")
        return
    if q.empty:
        st.info("Очередь пуста: групп с признаками не найдено.")
        return
    st.markdown(f"**{len(q)} групп с признаками координации.** Порядок — по оценке модели среди допустимых по закону.")
    st.dataframe(
        table(q), hide_index=True, width="stretch", height=39 * (len(q) + 1) + 4,
        column_config={
            "Оценка модели": st.column_config.ProgressColumn("Оценка модели", min_value=0.0, max_value=1.0, format="%.2f"),
            "№": st.column_config.NumberColumn("№", width="small"),
            "Группа": st.column_config.TextColumn("Группа", width="small"),
            "Балл правил (0–100)": st.column_config.NumberColumn("Балл правил", width="medium"),
            "Эпизоды": st.column_config.NumberColumn("Эпизоды", width="small"),
        },
    )
    c1, c2 = st.columns([2, 1])
    with c1:
        gid = st.selectbox("Открыть группу", q["group_id"].astype(str).tolist())
    with c2:
        st.write("")
        st.write("")
        if st.button("Открыть карточку", type="primary", width="stretch"):
            open_card(gid)
