"""Общие хелперы экранов: переход в карточку, безопасная загрузка группы.
Описан в app/TECH.md, раздел «Что использовали» (навигация).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app import data_api


def open_card(group_id: str) -> None:
    st.session_state["group_id"] = group_id
    st.session_state["nav_to"] = "Карточка группы"
    st.rerun()


@st.cache_data(show_spinner=False)
def cached_group(group_id: str) -> dict:
    return data_api.load_group(group_id)


@st.cache_data(show_spinner=False)
def cached_queue(n: int) -> "object":
    return data_api.load_queue(n)


@st.cache_data(show_spinner=False)
def cached_supplier(inn: str) -> dict | None:
    return data_api.load_supplier(inn)


def current_group_id() -> str | None:
    gid = st.session_state.get("group_id")
    if gid:
        return gid
    try:
        q = cached_queue(10)
        return str(q["group_id"].iloc[0]) if len(q) else None
    except Exception:
        return None


def group_picker() -> str | None:
    """Выбор группы на экранах «Карточка» и «Лоты»; помнит выбор в session_state."""
    try:
        ids = cached_queue(30)["group_id"].astype(str).tolist()
    except Exception:
        ids = []
    gid = current_group_id()
    if gid and gid not in ids:
        ids = [gid] + ids
    if not ids:
        return None
    picked = st.selectbox("Группа", ids, index=ids.index(gid) if gid in ids else 0)
    st.session_state["group_id"] = picked
    return picked


def load_group_safe(group_id: str) -> dict | None:
    try:
        return cached_group(group_id)
    except Exception:
        st.error("Не удалось загрузить данные группы. Попробуйте другую группу или обновите страницу.")
        return None


def col(df: pd.DataFrame, name: str, default: object = None) -> pd.Series:
    """Колонка df или столбец default — интерфейс не падает, если в данных нет поля."""
    if name in df.columns:
        return df[name]
    return pd.Series([default] * len(df), index=df.index, dtype=object)


def section(fn, *args: object) -> None:
    """Один блок карточки упал — остальные показываются."""
    try:
        fn(*args)
    except Exception:
        st.warning("Этот блок не удалось показать: в данных нет нужных полей.")
