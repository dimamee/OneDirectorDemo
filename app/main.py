"""Точка входа Streamlit: стили, сайдбар-навигация, вызов экрана из app/pages_.
Описан в app/TECH.md, раздел «Что использовали» (навигация). Запуск: streamlit run app/main.py
"""
from __future__ import annotations

import streamlit as st

from app import data_api
from app.pages_ import card, complaint, lots, model, queue
from app.ui import inject_css, mock_banner
from pipeline.dashboard import render as dashboard_render

PAGES = {
    "Очередь недели": queue.render,
    "Карточка группы": card.render,
    "Лоты группы": lots.render,
    "По жалобе": complaint.render,
    "Модель": model.render,
    "Аналитика": dashboard_render,
}


def main() -> None:
    st.set_page_config(page_title="Очередь проверок · etender", layout="wide")
    inject_css()
    if "nav_to" in st.session_state:
        st.session_state["page"] = st.session_state.pop("nav_to")
    with st.sidebar:
        st.markdown("## Очередь проверок · etender")
        choice = st.radio("Раздел", list(PAGES), key="page", label_visibility="collapsed")
    mock_banner(data_api.USING_MOCK)
    try:
        PAGES[choice]()
    except Exception:  # демо не должно показывать traceback
        st.error("Не удалось показать этот раздел. Обновите страницу или выберите другой раздел.")


main()
