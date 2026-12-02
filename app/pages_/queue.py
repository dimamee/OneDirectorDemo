"""Экран 1 «Очередь недели»: таблица групп по оценке модели + переход в карточку.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app.pages_.common import cached_queue, col, open_card
from app.ui import money

STATUS_RU = {"queue": "В очереди", "reserve": "Резерв", "watch": "Наблюдение"}


def table(q: pd.DataFrame) -> pd.DataFrame:
    num = lambda name: pd.to_numeric(col(q, name), errors="coerce")  # noqa: E731
    return pd.DataFrame({
        "№": num("rank").fillna(pd.Series(range(1, len(q) + 1), index=q.index)).astype(int),
        "Группа": col(q, "group_id", "—").astype(str),
        "Балл правил (0–100)": num("rule_score").fillna(0).round().astype(int),
        "Полоса": col(q, "band", "—").fillna("—").astype(str),
        "Оценка модели": num("model_score"),
        "Признаки": col(q, "families", "—").fillna("—").astype(str),
        "Эпизоды": num("n_episodes").fillna(0).astype(int),
        "Сумма под риском": col(q, "sum_at_risk").map(money),
        "Статус": col(q, "status", "").map(lambda s: STATUS_RU.get(s, s or "—")),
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
            "Балл правил (0–100)": st.column_config.NumberColumn("Балл", width="small"),
            "Эпизоды": st.column_config.NumberColumn("Эпизоды", width="small"),
            "Полоса": st.column_config.TextColumn("Полоса", width="medium"),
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
