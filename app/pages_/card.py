"""Экран 2 «Карточка группы»: метрики, граф pyvis, признаки с нормами, SHAP, рынок,
законные объяснения, контекст скидок, справка, отметка инспектора, переобучение.
Описан в app/TECH.md, раздел «Экраны».
"""
from __future__ import annotations

import html
import json
import re

import streamlit as st

from app import data_api
from app.pages_.common import group_picker, load_group_safe
from app.ui import BAND_COLORS, band_badge, disclaimer, money, pct

FEEDBACK = [("Подтвердилось", "confirmed", "primary"), ("Ложная тревога", "false_alarm", "secondary"),
            ("Нужны данные", "need_data", "tertiary")]
_FEEDBACK_CSS = """<style>
div[data-testid="stHorizontalBlock"]:has(.od-fb) button { min-height: 64px; font-size: 20px !important; font-weight: 700; }
.st-key-fb_confirmed button { background: #16A34A !important; color: #FFF !important; border: none; }
.st-key-fb_false_alarm button { background: #9AA4B2 !important; color: #FFF !important; border: none; }
.st-key-fb_need_data button { background: #1554F6 !important; color: #FFF !important; border: none; }
.st-key-fb_confirmed button p, .st-key-fb_false_alarm button p, .st-key-fb_need_data button p { font-size: 20px !important; font-weight: 700; color: #FFF; }
</style>"""


def graph_html(g: dict) -> str:
    from pyvis.network import Network

    net = Network(height="460px", width="100%", bgcolor="#FFFFFF", font_color="#0B1220", cdn_resources="in_line")
    for _, f in g["firms"].iterrows():
        net.add_node(str(f["firm_inn"]), label=str(f["firm_name"]), title=str(f["alias"]), shape="dot", size=34,
                     color="#1554F6", font={"size": 20, "face": "sans-serif", "color": "#0B1220"})
    for e in g["edges"]:
        color = BAND_COLORS.get(e["band"], ("#9AA4B2", ""))[0]
        net.add_edge(str(e["a"]), str(e["b"]), width=max(2, int(e["rule_score"]) / 8), color=color,
                     title=f"{e['label']}: {e['rule_score']} · {e['band']}")
    net.set_options(json.dumps({
        "physics": {"enabled": True, "solver": "forceAtlas2Based",
                    "forceAtlas2Based": {"gravitationalConstant": -90, "springLength": 120},
                    "stabilization": {"enabled": True, "iterations": 400, "fit": True},
                    "minVelocity": 1.5},
        "interaction": {"dragNodes": True, "zoomView": False, "hover": True},
        "edges": {"smooth": False},
    }))
    page = net.generate_html(notebook=False)
    # внешние ссылки шаблона pyvis (bootstrap CDN, node_modules) не нужны: vis встроен inline, сеть не трогаем
    page = re.sub(r'<link[^>]*href="(?:https?:|\.\./)[^"]*"[^>]*>', "", page)
    page = re.sub(r'<script[^>]*src="(?:https?:|\.\./)[^"]*"[^>]*>\s*</script>', "", page)
    # после стабилизации физику выключаем, чтобы граф не «дёргался»
    return page.replace("return network;", "network.once('stabilizationIterationsDone', function(){network.setOptions({physics:false});});\n                  return network;", 1)


def pairs_table(g: dict) -> None:
    names = dict(zip(g["firms"]["firm_inn"], g["firms"]["firm_name"]))
    rows = [{"Пара": f"{names.get(e['a'], e['a'])} — {names.get(e['b'], e['b'])}", "Балл": e["rule_score"],
             "Полоса": e["band"]} for e in g["edges"]]
    st.dataframe(rows, hide_index=True, width="stretch")


def section_graph(g: dict) -> None:
    st.subheader("Связи в группе")
    try:
        st.iframe(graph_html(g), height=480)
    except Exception:
        pairs_table(g)
    st.markdown(" ".join(f"{band_badge(b)}" for b in sorted({e['band'] for e in g["edges"]},
                key=list(BAND_COLORS).index)) + " — цвет линии; толщина — балл пары", unsafe_allow_html=True)


def section_signals(g: dict) -> None:
    st.subheader("Что найдено")
    if not g["signals"]:
        st.write("Признаков нет.")
    for s in g["signals"]:
        st.markdown(f"**{html.escape(s['code'])}** · {html.escape(s['text_ru'])}  \n"
                    f'<span class="od-law">{html.escape(s.get("law", ""))}</span>', unsafe_allow_html=True)
    st.subheader("Почему модель так считает")
    shap = g["shap_top3"]
    top = max([abs(float(s["value"])) for s in shap] or [1.0]) or 1.0
    for s in shap:
        word = "повышает" if s.get("effect", "+") == "+" else "понижает"
        st.markdown(f"{html.escape(s['text_ru'])} — **{word}** ({float(s['value']):.2f})")
        st.progress(min(1.0, abs(float(s["value"])) / top))


def section_context(g: dict) -> None:
    m = g.get("market") or {}
    kw = ", ".join(m.get("keywords", [])) or "—"
    st.markdown(f"### Рынок\n{kw} · активных поставщиков у заказчика: **{m.get('n_active_suppliers', '—')}**")
    st.subheader("Возможные законные объяснения")
    st.write("Отметьте, что проверили:")
    for i, item in enumerate(g.get("legal_explanations", [])):
        st.checkbox(item, key=f"legal_{g['group']['group_id']}_{i}")
    d = g.get("discount_context") or {}
    st.markdown(
        f'<div class="od-context"><b>Контекст (не признак) — баллов не даёт.</b><br>'
        f'Средняя скидка пары: {pct(d.get("pair_avg_pct"))} · обычная скидка у заказчика: {pct(d.get("customer_avg_pct"))}</div>',
        unsafe_allow_html=True)


def section_brief(g: dict) -> None:
    st.subheader("Справка")
    gid = g["group"]["group_id"]
    try:
        brief = data_api.get_brief(gid, g.get("facts"))
    except Exception:
        brief = None
    if not brief:
        st.info("Справка ещё не готова.")
        return
    ru, uz = st.tabs(["Русский", "O'zbekcha"])
    ru.markdown(brief.get("ru", ""))
    uz.markdown(brief.get("uz", ""))
    st.write("Источник: " + ("LLM" if brief.get("source") == "llm" else "шаблон"))


def section_feedback(gid: str) -> None:
    st.subheader("Отметка инспектора")
    st.markdown(_FEEDBACK_CSS, unsafe_allow_html=True)
    cols = st.columns(3)
    for col, (text, label, _) in zip(cols, FEEDBACK):
        with col:
            if st.button(text, key=f"fb_{label}", width="stretch"):
                try:
                    data_api.record_feedback(gid, label)
                    st.session_state["fb_msg"] = f"Отметка «{text}» сохранена для {gid}."
                except Exception:
                    st.session_state["fb_msg"] = "!Не удалось сохранить отметку."
    msg = st.session_state.pop("fb_msg", None)
    if msg:
        (st.error(msg[1:]) if msg.startswith("!") else st.success(msg))


def section_retrain() -> None:
    if st.button("Переобучить модель", key="retrain", type="primary"):
        with st.spinner("Переобучаем модель на отметках инспектора…"):
            try:
                res = data_api.retrain()
            except Exception:
                st.error("Не удалось переобучить модель.")
                return
        st.cache_data.clear()
        moved = res.get("moved", [])
        if moved:
            lines = []
            for m in moved:
                arrow = "↑" if m["new_rank"] < m["old_rank"] else "↓"
                lines.append(f"- **{m['group_id']}**: {m['old_rank']} → {m['new_rank']} {arrow}")
            st.success("Очередь обновлена:\n" + "\n".join(lines))
        else:
            st.info("Порядок очереди не изменился.")
        met = res.get("metrics", {})
        c = st.columns(3)
        c[0].metric("ROC-AUC", f"{met.get('roc_auc', 0):.3f}")
        c[1].metric("Precision@10", f"{met.get('p_at_10', 0):.2f}")
        c[2].metric("Precision@50", f"{met.get('p_at_50', 0):.2f}")


def render() -> None:
    gid = group_picker()
    if not gid:
        st.title("Карточка группы")
        st.info("Нет групп для показа.")
        return
    g = load_group_safe(gid)
    if g is None:
        return
    grp = g["group"]
    st.markdown(f"# Группа {html.escape(gid)} &nbsp; {band_badge(grp['band'])}", unsafe_allow_html=True)
    c = st.columns(3)
    c[0].metric("Балл правил", f"{int(grp['rule_score'])} из 100")
    c[1].metric("Оценка модели", f"{float(grp['model_score']):.2f}")
    c[2].metric("Сумма под риском", money(grp["sum_at_risk"]))
    disclaimer()
    left, right = st.columns(2, gap="large")
    with left:
        section_graph(g)
    with right:
        section_signals(g)
    section_context(g)
    section_brief(g)
    section_feedback(gid)
    st.divider()
    section_retrain()
