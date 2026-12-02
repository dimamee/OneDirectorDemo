"""Аналитический дашборд (Streamlit): охват данных, конкуренция, воронка выявления, очередь, качество модели.
Запуск: streamlit run pipeline/dashboard.py. Показатели — pipeline/analytics.py. Описан в pipeline/TECH.md (analytics).
Без названий фирм и ИНН; цена и скидка — только контекст, в баллы не входят.
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from contracts import OUT
from pipeline.analytics import compute

ACCENT, MUTED, WARN, GOOD = "#1d4ed8", "#94a3b8", "#d97706", "#15803d"
NOTE = "Признаки возможного нарушения. Требует проверки. Решение принимает уполномоченное лицо (ЗРУ-1115)."


@st.cache_data(show_spinner="Считаю показатели…")
def _load(stamp: float) -> dict:
    return compute()


def load() -> dict:
    """Кэш сбрасывается, когда пересобраны данные конвейера (меняется время файлов)."""
    return _load(max(f.stat().st_mtime for f in OUT.glob("*.parquet")))


def bar(df: pd.DataFrame, x: str, y: str, title: str = "", color: str = ACCENT, horizontal: bool = False, h: int = 260):
    enc = dict(x=alt.X(f"{x}:Q", title=None), y=alt.Y(f"{y}:N", sort=None, title=None, axis=alt.Axis(labelLimit=300, labelOverlap=False))) if horizontal \
        else dict(x=alt.X(f"{x}:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y(f"{y}:Q", title=None))
    ch = alt.Chart(df).mark_bar(color=color, cornerRadiusEnd=3).encode(**enc, tooltip=list(df.columns))
    if horizontal:   # подписи значений: иначе узкие столбцы воронки не читаются
        ch = ch + alt.Chart(df).mark_text(align="left", dx=4, color="#334155").encode(x=f"{x}:Q", y=alt.Y(f"{y}:N", sort=None), text=alt.Text(f"{x}:Q", format=",.3~g"))
    return ch.properties(height=h, title=alt.TitleParams(title, anchor="start", fontSize=14, fontWeight=600))


def kpi(col, label: str, value: str, hint: str = "") -> None:
    col.metric(label, value, help=hint or None)


def render() -> None:
    a = load()
    c, comp, conc, det, g, m = a["coverage"], a["competition"], a["concentration"], a["detection"], a["groups"], a["model"]
    st.title("Аналитика очереди проверок")
    st.markdown(f"Сделки etender за **{c['date_min']} – {c['date_max']}**. {NOTE}")

    t1, t2, t3, t4, t5 = st.tabs(["Сводка", "Рынок и конкуренция", "Воронка выявления", "Очередь и группы", "Модель и данные"])

    with t1:
        r = st.columns(4)
        kpi(r[0], "Сделок в анализе", f"{c['n_deals']:,}".replace(",", " "), "Реальные завершённые сделки из DealsList")
        kpi(r[1], "Сумма договоров", f"{c['contract_sum_bln']:,.0f} млрд сум".replace(",", " "), "Только сделки в сумах")
        kpi(r[2], "Заказчиков / победителей", f"{c['n_customers']:,} / {c['n_winners']:,}".replace(",", " "))
        kpi(r[3], "Участников известно у", f"{c['bids_coverage_pct']} % сделок", f"{c['n_deals_with_bids']} из {c['eligible_deals']} сделок с ≥ 2 участниками: список участников собран по свежим")
        r = st.columns(4)
        kpi(r[0], "Пар с общими эпизодами", f"{det['real_pairs']:,}".replace(",", " "), "Реальные пары фирм, встречавшихся в одних лотах")
        kpi(r[1], "Допущено к проверке (≥ 45)", str(det["real_pairs_ge45"]), "Реальные пары; порог — рулбук §4.1")
        kpi(r[2], "Максимальный балл пары", f"{det['real_max_score']} из 100", "Лучшая реальная пара без данных реестра")
        kpi(r[3], "Медиана балла пары", f"{det['median_pair_score']:.0f}", "У подавляющего большинства пар признаков нет")
        st.info(
            f"**Вывод.** Из {det['real_pairs']:,} реальных пар ни одна не набрала порога проверки (максимум — {det['real_max_score']}): без данных реестра "
            "о связях людей баллы дают только поведенческие признаки, а их при коротком окне данных мало. "
            f"В очереди ниже **{g['queue']} групп, и все синтетические** — демонстрационные схемы, вживлённые в реальные данные.".replace(",", " "))
        st.dataframe(pd.DataFrame(g["queue_groups"]).rename(columns={"group_id": "Группа", "score": "Балл", "band": "Полоса", "model": "Оценка модели", "episodes": "Эпизоды",
                                                              "sum_bln": "Сумма под риском, млрд", "firms": "Фирм", "synthetic": "Синтетика"}),
                     hide_index=True, use_container_width=True)

    with t2:
        r = st.columns(4)
        kpi(r[0], "Одна заявка", f"{comp['single_bidder_pct']} %", "Доля сделок с одним участником")
        kpi(r[1], "Ровно две заявки", f"{comp['two_bidders_pct']} %", "Типичный случай; сам по себе баллов не даёт")
        kpi(r[2], "Среднее число участников", str(comp["mean_participants"]))
        kpi(r[3], "Медианная скидка", f"{comp['discount_median_pct']} %", "Контекст, не признак: от стартовой цены")
        l, rt = st.columns(2)
        l.altair_chart(bar(pd.DataFrame(comp["participants"]), "n", "deals", "Сделки по числу участников"), use_container_width=True)
        rt.altair_chart(bar(pd.DataFrame(comp["discount_hist"]), "from", "deals", "Скидка победителя, % от стартовой цены (контекст)", MUTED), use_container_width=True)
        tr = pd.DataFrame(a["trend"])
        if len(tr):
            ln = alt.Chart(tr).mark_line(point=True, color=ACCENT).encode(x=alt.X("week:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
                                                                          y=alt.Y("deals:Q", title=None), tooltip=["week", "deals", "mean_participants"])
            st.altair_chart(ln.properties(height=240, title=alt.TitleParams("Сделок в неделю", anchor="start", fontSize=14, fontWeight=600)), use_container_width=True)
        r = st.columns(2)
        kpi(r[0], "Доля топ-10 победителей", f"{conc['top10_winners_share_pct']} %", "От суммы договоров в сумах")
        kpi(r[1], "Доля топ-10 заказчиков", f"{conc['top10_customers_share_pct']} %", "От суммы договоров в сумах")
        st.markdown("**Крупнейшие заказчики** (от 20 сделок) — доля сделок с ≤ 2 участниками показана как контекст, баллов не даёт")
        st.dataframe(pd.DataFrame(conc["top_customers"]).rename(columns={"customer_name": "Заказчик", "lots": "Сделок", "sum_bln": "Сумма, млрд сум", "two_or_less": "Сделок с ≤ 2 участниками, %"}),
                     hide_index=True, use_container_width=True)

    with t3:
        l, rt = st.columns(2)
        fr = pd.DataFrame(det["funnel_real"])
        l.altair_chart(bar(fr, "pairs", "step", "Воронка по реальным парам", ACCENT, True, 230), use_container_width=True)
        fs = pd.DataFrame(det["funnel_synth"])
        rt.altair_chart(bar(fs, "pairs", "step", "Воронка по синтетике (демо-схемы и ловушки)", MUTED, True, 230), use_container_width=True)
        l, rt = st.columns(2)
        bd = pd.concat([pd.DataFrame(det["bands_real"]).assign(src="Реальные"), pd.DataFrame(det["bands_synth"]).assign(src="Синтетика")])
        bd = bd[bd["band"] != "Нет признаков"]
        ch = alt.Chart(bd).mark_bar(cornerRadiusEnd=3).encode(x=alt.X("band:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("pairs:Q", title=None),
                                                              color=alt.Color("src:N", scale=alt.Scale(range=[ACCENT, MUTED]), title=None), xOffset="src:N", tooltip=["src", "band", "pairs"])
        l.altair_chart(ch.properties(height=260, title=alt.TitleParams("Пары по полосам (без «Нет признаков»)", anchor="start", fontSize=14, fontWeight=600)), use_container_width=True)
        rt.altair_chart(bar(pd.DataFrame(det["signals"]), "code", "pairs", "Какие признаки срабатывают (пары ≥ 25)", WARN), use_container_width=True)
        st.markdown("Правила решают, **можно ли** показать пару инспектору; модель решает только **порядок** среди допустимых. Цена баллов не даёт.")

    with t4:
        r = st.columns(5)
        kpi(r[0], "В очереди", str(g["queue"]))
        kpi(r[1], "В резерве", str(g["reserve"]))
        kpi(r[2], "Наблюдение", str(g["watch"]))
        kpi(r[3], "Сумма под риском в очереди", f"{g['queue_sum_at_risk_bln']} млрд сум", "Договоры лотов, где встречались ≥ 2 фирм группы. Не «ущерб» и не «штраф»")
        kpi(r[4], "Эпизодов в группе (среднее)", str(g["queue_mean_episodes"]))
        l, rt = st.columns(2)
        l.altair_chart(bar(pd.DataFrame(g["families"]), "groups", "family", "Группы по семействам признаков", ACCENT, True, 200), use_container_width=True)
        src = pd.DataFrame([{"Источник": "Реальные", "Групп": g["real"]}, {"Источник": "Синтетические", "Групп": g["synthetic"]}])
        rt.altair_chart(bar(src, "Групп", "Источник", "Группы по происхождению данных", MUTED, True, 200), use_container_width=True)
        fb = a["feedback"]
        r = st.columns(3)
        kpi(r[0], "Подтвердилось", str(fb["confirmed"]), "Отметки инспектора")
        kpi(r[1], "Ложная тревога", str(fb["false_alarm"]))
        kpi(r[2], "Нужны данные", str(fb["need_data"]))
        done = fb["confirmed"] + fb["false_alarm"]
        st.markdown(f"**Точность по отметкам инспектора:** {round(100 * fb['confirmed'] / done)} % подтвердилось" if done else
                    "**Точность по отметкам инспектора:** пока нет отметок — измерим в пилоте, на реальных проверках.")

    with t5:
        mt = m.get("metrics", {})
        if mt:
            r = st.columns(4)
            kpi(r[0], "ROC-AUC", f"{mt['roc_auc']:.2f}", "На отложенных типах схем (rotation, market_split)")
            kpi(r[1], "Precision@10", f"{mt['p_at_10']:.2f}")
            kpi(r[2], "Precision@50", f"{mt['p_at_50']:.2f}", "Потолок ограничен числом положительных пар в тесте")
            kpi(r[3], "Ловушки в топ-50", f"{mt['trap_rate_top50']:.0%}", "Доля ловушек среди 50 лучших")
            st.warning("Метрики получены на синтетике с отложенными типами схем. Это показатель того, что схемы различимы, а не точность на реальных данных; реальную точность измерит пилот.")
            l, rt = st.columns(2)
            l.altair_chart(alt.Chart(pd.DataFrame(m["pk_curve"])).mark_line(color=ACCENT).encode(x=alt.X("k:Q", title="k"), y=alt.Y("precision:Q", scale=alt.Scale(domain=[0, 1]), title=None))
                           .properties(height=240, title=alt.TitleParams("Precision@k", anchor="start", fontSize=14, fontWeight=600)), use_container_width=True)
            fi = pd.DataFrame(m["feature_importance"]).head(8).round({"importance": 3})
            rt.altair_chart(bar(fi, "importance", "feature", "Важность признаков", ACCENT, True, 300), use_container_width=True)
        r = st.columns(4)
        kpi(r[0], "Известен ИНН участника", f"{c['inn_known_pct']} %", "Остальные — по названию (ключ nm:…), реестр по ним недоступен")
        kpi(r[1], "Сделок без победителя", f"{c['no_winner_pct']} %")
        kpi(r[2], "Сделок не в сумах", f"{c['non_sum_pct']} %", "Суммы не конвертируем")
        kpi(r[3], "Окно данных", f"{c['date_min']} – {c['date_max']}", "≈ 6 месяцев; история пар короче")
        st.markdown("**Ограничения.** В ответе площадки у участников нет ИНН; реестр директоров и учредителей для реальных фирм пока не заполнен; "
                    "участники собраны по свежим сделкам с двумя и более участниками.")


if __name__ == "__main__":
    st.set_page_config(page_title="Аналитика · etender", layout="wide")
    render()
