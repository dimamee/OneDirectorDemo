"""Блок «Индекс поставщика»: балл S, полоса, уверенность, объяснение f1 (ru/uz), плашка ЗРУ-1115.
Показывается на карточке группы (по каждой фирме) и в «По жалобе» при поиске по ИНН. Описан в app/TECH.md, раздел «Индекс поставщика».
"""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from app.pages_.common import cached_supplier
from app.ui import disclaimer

NO_DATA = "Недостаточно данных"
_BAND_COLOR = {"высокий": "#E5203A", "средний": "#FF7A00", "низкий": "#9AA4B2"}


def _has_score(sup: dict) -> bool:
    s = sup.get("S")
    return s is not None and not pd.isna(s) and sup.get("confidence") != "недостаточно данных"


def supplier_block(inn: str, name: str | None = None) -> None:
    """Одна фирма. S is None → только «недостаточно данных», без числа и объяснения."""
    try:
        sup = cached_supplier(str(inn))
    except Exception:
        st.warning("Не удалось загрузить индекс поставщика.")
        return
    title = html.escape(str((sup or {}).get("name") or name or inn))
    st.markdown(f"**{title}** · ИНН {html.escape(str(inn))}", unsafe_allow_html=True)
    if sup is None:
        st.write("Индекс не рассчитан: фирмы нет в данных.")
        return
    if not _has_score(sup):
        st.write(NO_DATA + ".")
        return
    band = str(sup.get("band") or "—")
    color = _BAND_COLOR.get(band, "#9AA4B2")
    c = st.columns(3)
    c[0].metric("Индекс S", f"{float(sup['S']):.0f} из 100")
    c[1].markdown(f'Полоса<br><span style="background:{color};color:#FFF;padding:4px 12px;border-radius:6px;font-weight:700">'
                  f"{html.escape(band)}</span>", unsafe_allow_html=True)
    c[2].metric("Уверенность", str(sup.get("confidence") or "—"))
    expl = sup.get("explanation_f1")
    if expl:
        ru, uz = st.tabs(["Русский", "O'zbekcha"])
        ru.markdown(str(expl.get("ru", "")))
        uz.markdown(str(expl.get("uz", "")))


def section_suppliers(g: dict) -> None:
    st.subheader("Индекс поставщика")
    disclaimer()
    firms = g.get("firms", pd.DataFrame(columns=["firm_inn", "firm_name"]))
    if firms.empty:
        st.write(NO_DATA + ".")
        return
    for _, f in firms.iterrows():
        supplier_block(str(f["firm_inn"]), str(f.get("firm_name", "")))
        st.divider()


def section_supplier_by_inn(inn: str) -> None:
    """«По жалобе»: ИНН найден в индексе → блок; иначе молча, остаётся поиск пар."""
    if cached_supplier(inn) is None:
        return
    st.subheader("Индекс поставщика")
    disclaimer()
    supplier_block(inn)
    st.divider()
