"""Стили и общие элементы интерфейса: CSS, бейдж полосы, деньги, плашка ЗРУ-1115.
Описан в app/TECH.md, раздел «Что использовали» (ui).
"""
from __future__ import annotations

import math

import streamlit as st

BAND_COLORS: dict[str, tuple[str, str]] = {
    "Приоритетная проверка": ("#E5203A", "#FFFFFF"),
    "Требует проверки": ("#FF7A00", "#FFFFFF"),
    "Наблюдение": ("#FFD400", "#0B1220"),
    "Фон": ("#9AA4B2", "#FFFFFF"),
    "Нет признаков": ("#E6E9EF", "#0B1220"),
}
DISCLAIMER = "Признаки возможного нарушения. Требует проверки. Решение принимает уполномоченное лицо (ЗРУ-1115)."

_CSS = """
<style>
html, body, [class*="css"], .stMarkdown, .stText, p, li, label { font-size: 18px !important; }
h1 { font-size: 34px !important; font-weight: 700 !important; }
h2, h3 { font-size: 24px !important; font-weight: 700 !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * { font-size: 34px !important; font-weight: 700 !important; }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { font-size: 18px !important; }
.stButton > button, .stFormSubmitButton > button { font-size: 18px !important; min-height: 48px; padding: 0 20px; }
[data-testid="stDataFrame"] * { font-size: 17px !important; }
[data-testid="stSidebar"] * { font-size: 18px !important; }
.stTabs [data-baseweb="tab"] p { font-size: 18px !important; }
#MainMenu, footer, [data-testid="stDecoration"] { visibility: hidden; }
small, .small { font-size: 15px !important; }
.od-badge { display: inline-block; padding: 6px 14px; border-radius: 6px; font-weight: 700; font-size: 18px; }
.od-disclaimer { background: #FFF4C2; border-left: 6px solid #FF7A00; padding: 14px 18px; font-size: 18px; margin: 8px 0 16px 0; }
.od-mock { background: #E5203A; color: #FFFFFF; font-weight: 700; padding: 8px 16px; font-size: 18px; margin-bottom: 12px; }
.od-context { background: #EEF0F3; color: #4A5363; padding: 12px 16px; font-size: 17px; }
.od-law { font-weight: 700; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def band_badge(band: str) -> str:
    bg, fg = BAND_COLORS.get(band, ("#E6E9EF", "#0B1220"))
    return f'<span class="od-badge" style="background:{bg};color:{fg}">{band}</span>'


def money(x: float | int | None) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    v = float(x)
    for div, unit in ((1e12, "трлн"), (1e9, "млрд"), (1e6, "млн"), (1e3, "тыс.")):
        if abs(v) >= div:
            num = f"{v / div:,.{2 if div >= 1e9 else 1}f}".replace(",", " ").replace(".", ",")
            return f"{num} {unit} сум"
    return f"{v:,.0f} сум".replace(",", " ")


def pct(x: float | int | None, digits: int = 1) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{float(x):.{digits}f} %".replace(".", ",")


def disclaimer() -> None:
    st.markdown(f'<div class="od-disclaimer">{DISCLAIMER}</div>', unsafe_allow_html=True)


def mock_banner(using_mock: bool) -> None:
    if using_mock:
        st.markdown('<div class="od-mock">ДЕМО-ДАННЫЕ (мок)</div>', unsafe_allow_html=True)


def error_box(text: str) -> None:
    st.error(text)
