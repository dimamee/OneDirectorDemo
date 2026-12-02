"""Экран 5 «Модель»: метрики M2 на отложенных схемах, precision@k, важность признаков, рынки M1.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app import data_api


@st.cache_data(show_spinner=False)
def _page() -> dict:
    return data_api.load_model_page()


def render() -> None:
    st.title("Модель")
    try:
        page = _page()
    except Exception:
        st.error("Не удалось загрузить метрики модели.")
        return
    m = page.get("metrics", {})
    c = st.columns(4)
    c[0].metric("ROC-AUC", f"{m.get('roc_auc', 0):.2f}")
    c[1].metric("Precision@10", f"{m.get('p_at_10', 0):.2f}")
    c[2].metric("Precision@50", f"{m.get('p_at_50', 0):.2f}")
    c[3].metric("Ловушки в топ-50", f"{100 * m.get('trap_rate_top50', 0):.0f} %")
    types = ", ".join(m.get("holdout_types", [])) or "—"
    st.markdown(f"Метрики — на синтетических схемах, которые модель не видела при обучении (типы: {types}). "
                "Реальную точность измерим в пилоте на разметке Комитета.")
    st.markdown(f"Обучение: {m.get('n_train', '—')} пар · проверка: {m.get('n_test', '—')} пар.")
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Точность в топ-k очереди")
        pk = pd.DataFrame(page.get("pk_curve", []))
        if not pk.empty:
            st.line_chart(pk.set_index("k")["precision"], height=340, x_label="k — размер очереди", y_label="точность")
    with right:
        st.subheader("Важность признаков")
        fi = pd.DataFrame(page.get("feature_importance", []))
        if not fi.empty:
            fi = fi.sort_values("importance", ascending=False)
            st.dataframe(fi.rename(columns={"feature": "Признак", "importance": "Важность"}), hide_index=True,
                         width="stretch", column_config={"Важность": st.column_config.ProgressColumn(
                             "Важность", min_value=0.0, max_value=float(fi["importance"].max()), format="%.3f")})
    st.subheader("Рынки M1")
    mk = page.get("markets", [])
    if mk:
        st.dataframe(pd.DataFrame({
            "№ рынка": [x["market_id"] for x in mk],
            "Ключевые слова": [", ".join(x.get("keywords", [])) for x in mk],
            "Лотов": [x.get("size", 0) for x in mk],
            "Примеры": ["; ".join(x.get("examples", [])) for x in mk],
        }), hide_index=True, width="stretch")
    else:
        st.info("Рынки ещё не рассчитаны.")
