"""Мок API интерфейса: те же функции и структуры, что pipeline/api.py (CLAUDE.md §6).
Детерминированные данные (seed=42), 15 групп. Описан в app/TECH.md, раздел «Что использовали».
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

import pandas as pd

from contracts import BANDS, band_of

SEED = 42
N_GROUPS = 15

_FIRM_WORDS = ["Sharq", "Navro'z", "Baraka", "Zarafshon", "Oltin", "Ipak Yo'li", "Samarqand", "Turon",
               "Buxoro", "Farg'ona", "Yangi", "Mehr", "Nur", "Diyor", "Ulug'bek", "Amir", "Orzu", "Xorazm"]
_FIRM_KINDS = ["Med Servis", "Qurilish", "Savdo", "Trans", "Texnika", "Kimyo", "Agro", "Energo", "Invest"]
_CUSTOMERS = ["Toshkent sh. tibbiyot birlashmasi", "Samarqand vil. sog'liqni saqlash boshqarmasi",
              "Buxoro vil. xalq ta'limi boshqarmasi", "Andijon vil. qurilish bosh boshqarmasi",
              "Namangan sh. hokimligi", "Farg'ona vil. suv xo'jaligi boshqarmasi"]
_MARKETS = [["kislorod", "gaz", "medical", "ballon", "tibbiy"], ["sement", "beton", "qum", "shag'al", "qurilish"],
            ["kompyuter", "printer", "kartridj", "monitor", "server"], ["oziq-ovqat", "go'sht", "un", "yog'", "sut"],
            ["dori", "shprits", "bint", "vaksina", "reagent"], ["yoqilg'i", "benzin", "dizel", "moy", "AI-92"]]
_SIGNALS = {
    "P1": ("Общий учредитель у {a} и {b}, фирмы встречались в одном лоте", "ЗРУ-684 ст. 23 ч. 4; ЗРУ-850 ст. 29"),
    "P1p": ("Возможная связь через общего директора у {a} и {b} (одно совпадение)", "ЗРУ-684 ст. 23 ч. 4"),
    "P2": ("В {n} лотах участвовали только связанные фирмы группы", "ЗРУ-850 ст. 29"),
    "P3": ("Совпадают адрес и телефон у {a} и {b}", "ЗРУ-850 ст. 29"),
    "H1": ("{p} % участий {b} — вместе с {a}", "ЗРУ-850 ст. 4, ст. 19"),
    "H2": ("{b} проиграла {a} в {n} из {n} эпизодов", "ЗРУ-850 ст. 29"),
    "H3": ("{a} и {b} побеждают по очереди: {n} смен победителя", "ЗРУ-850 ст. 19 ч. 2"),
}
_SHAP = [("share_b_with_a", "доля участий B вместе с A"), ("loss_rate_b_vs_a", "доля проигрышей B именно A"),
         ("lift_market", "превышение соучастия над ожидаемым на рынке"), ("n_episodes", "число общих эпизодов"),
         ("winner_switches", "число смен победителя"), ("shared_founder", "общий учредитель")]
_LEGAL = ["узкий рынок", "загрузка мощностей", "субподряд", "консорциум", "региональная специализация"]
_SCORES = [92, 85, 78, 71, 66, 62, 58, 51, 47, 40, 35, 29, 22, 15, 8]

_feedback: list[dict] = []
_state: dict = {"order": None, "retrains": 0}


def _alias(i: int) -> str:
    return f"Фирма {chr(ord('A') + i)}"


def _build() -> dict[str, dict]:
    rng = random.Random(SEED)
    groups: dict[str, dict] = {}
    used: set[str] = set()
    deal_id = 4_100_000
    for gi in range(N_GROUPS):
        gid = f"G{gi + 1:02d}"
        score = _SCORES[gi]
        band = band_of(score)
        n_firms = rng.randint(2, 5)
        if gi < 3:  # демо-группы сверху очереди — с выразительным графом
            n_firms = (4, 3, 5)[gi]
        firms = []
        for fi in range(n_firms):
            while True:
                name = f"{rng.choice(_FIRM_WORDS)} {rng.choice(_FIRM_KINDS)} MChJ"
                if name not in used:
                    used.add(name)
                    break
            inn = str(rng.randint(300_000_000, 309_999_999))
            firms.append({"firm_inn": inn, "firm_name": name, "alias": _alias(fi)})
        firms_df = pd.DataFrame(firms)
        families = rng.choice(["Люди + История", "История", "История", "Люди"]) if score >= 25 else "История"
        model_score = round(min(0.99, max(0.03, score / 100 + rng.uniform(-0.12, 0.12))), 2)
        n_episodes = rng.randint(5, 14)
        market_i = rng.randrange(len(_MARKETS))
        customer = rng.choice(_CUSTOMERS)
        base = datetime(2026, 11, 30)
        lots = []
        for _ in range(rng.randint(3, 12)):
            deal_id += rng.randint(7, 900)
            start = float(rng.randint(40, 2_500)) * 1_000_000
            lots.append({"deal_id": deal_id, "lot_url": f"https://etender.uzex.uz/lot/{deal_id}",
                         "customer_name": customer, "date": base - timedelta(days=rng.randint(0, 420)),
                         "start_price": start, "contract_sum": round(start * rng.uniform(0.95, 0.999), -3),
                         "winner_name": rng.choice(firms)["firm_name"]})
        lots_df = pd.DataFrame(lots).sort_values("date", ascending=False).reset_index(drop=True)
        lots_df["date"] = lots_df["date"].astype("datetime64[ns]")
        sum_at_risk = float(lots_df["contract_sum"].sum())
        edges = []
        for i in range(n_firms):
            for j in range(i + 1, n_firms):
                if j > i + 1 and rng.random() < 0.4:
                    continue
                es = max(0, min(100, score - rng.randint(0, 20)))
                edges.append({"a": firms[i]["firm_inn"], "b": firms[j]["firm_inn"], "rule_score": es,
                              "band": band_of(es), "label": f"{firms[i]['alias']} – {firms[j]['alias']}"})
        codes = (["P1"] if "Люди" in families else []) + rng.sample(["H1", "H2", "H3"], k=2 if score >= 45 else 1)
        if score >= 80:
            codes.append("P2")
        a, b = firms[0]["alias"], firms[1]["alias"]
        signals, fact_signals = [], []
        for c in codes:
            tmpl, law = _SIGNALS[c]
            n, p = rng.randint(5, n_episodes), rng.randint(55, 92)
            text = tmpl.format(a=a, b=b, n=n, p=p)
            signals.append({"code": c, "text_ru": text, "law": law})
            fact_signals.append({"code": c, "text_ru": text, "numbers": [n, p]})
        shap_top3 = []
        for feat, txt in rng.sample(_SHAP, k=3):
            val = round(rng.uniform(0.05, 0.4), 2)
            shap_top3.append({"feature": feat, "text_ru": txt, "value": val,
                              "effect": "+" if rng.random() < 0.8 else "-"})
        shap_top3.sort(key=lambda s: -s["value"])
        market = {"keywords": _MARKETS[market_i][:3], "n_active_suppliers": rng.randint(2, 9),
                  "market_id": market_i}
        legal = rng.sample(_LEGAL, k=3)
        discount = {"pair_avg_pct": round(rng.uniform(0.2, 2.0), 1), "customer_avg_pct": round(rng.uniform(2.0, 7.0), 1)}
        dates = lots_df["date"]
        period = max(1, int((dates.max() - dates.min()).days // 30))
        group = {"group_id": gid, "firms": firms_df["firm_inn"].tolist(), "rule_score": score, "band": band,
                 "model_score": model_score, "families": families, "n_episodes": n_episodes,
                 "sum_at_risk": sum_at_risk, "status": "queue" if gi < 10 else ("reserve" if gi < 13 else "watch")}
        facts = {"group_id": gid, "firms": firms_df["alias"].tolist(), "band": band, "rule_score": score,
                 "model_score": model_score, "n_episodes": n_episodes, "period_months": period,
                 "sum_at_risk_uzs": sum_at_risk,
                 "market": {"keywords": market["keywords"], "n_active_suppliers": market["n_active_suppliers"]},
                 "signals": fact_signals, "shap_top3": shap_top3, "legal_explanations": legal,
                 "discount_context": discount}
        groups[gid] = {"group": group, "firms": firms_df, "edges": edges, "signals": signals,
                       "shap_top3": shap_top3, "market": market, "legal_explanations": legal,
                       "discount_context": discount, "lots": lots_df, "facts": facts}
    return groups


_GROUPS = _build()


def _build_suppliers() -> dict[str, dict | None]:
    """Индекс поставщика для всех фирм мока: по кругу высокий / средний / «недостаточно данных» / нет фирмы / низкий."""
    rng = random.Random(SEED + 1)
    kinds = ["high", "mid", "few", "none", "low"]
    out: dict[str, dict | None] = {}
    i = 0
    for gid in _GROUPS:
        d = _GROUPS[gid]
        for _, f in d["firms"].iterrows():
            kind, inn, name = kinds[i % len(kinds)], str(f["firm_inn"]), str(f["firm_name"])
            i += 1
            if kind == "none":
                out[inn] = None
                continue
            partner = next((p for p in d["firms"]["firm_name"] if p != name), "Sharq Med Servis MChJ")
            if kind == "few":
                n_part, wins, S, band, conf = 2, 0, None, None, "недостаточно данных"
            else:
                n_part = rng.randint(14, 40)
                wins = rng.randint(1, 5)
                S, band, conf = {"high": (78.0, "высокий", "нормальная"), "mid": (52.0, "средний", "низкая"),
                                 "low": (18.0, "низкий", "нормальная")}[kind]
            n_loss = n_part - wins
            k = n_loss - 1 if kind == "high" else max(0, n_loss // 3)
            co = k + 2
            feats = {f"f{j}": (None if S is None else round(rng.uniform(0.0, 1.0), 2)) for j in range(1, 9)}
            expl = None
            if S is not None and kind != "low":
                expl = {"ru": f"Участвовал в {n_part} лотах, выиграл {wins}. В {k} из {n_loss} проигрышей победила одна и та же "
                              f"фирма «{partner}» (общих лотов: {co}). Признак участия «для вида» (ЗРУ-850, ст. 29). Требует проверки.",
                        "uz": f"{n_part} ta lotda ishtirok etdi, {wins} tasida g'olib bo'ldi. {n_loss} ta yutqazishning {k} tasida bir xil "
                              f"firma «{partner}» g'olib bo'ldi (umumiy lotlar: {co}). «Ko'rinish uchun» ishtirok belgisi "
                              f"(ZRU-850, 29-modda, 4-qism, 5-band). Tekshiruv talab etiladi."}
            out[inn] = {"inn": inn, "name": name, "n_part": n_part, "wins": wins, "S": S, "band": band, "confidence": conf,
                        "features": feats, "b1": kind == "high",
                        "top_partner": None if S is None else {"inn": "300000000", "name": partner, "losses": k, "co": co},
                        "explanation_f1": expl}
    return out


_SUPPLIERS = _build_suppliers()


def _order() -> list[str]:
    if _state["order"] is None:
        _state["order"] = sorted(_GROUPS, key=lambda g: -_GROUPS[g]["group"]["model_score"])
    return _state["order"]


def ready() -> bool:
    return True


def load_queue(n: int = 10) -> pd.DataFrame:
    rows = []
    for rank, gid in enumerate(_order(), start=1):
        g = _GROUPS[gid]["group"]
        rows.append({"group_id": gid, "rank": rank, "rule_score": g["rule_score"], "band": g["band"],
                     "model_score": g["model_score"], "families": g["families"], "n_episodes": g["n_episodes"],
                     "sum_at_risk": g["sum_at_risk"],
                     "status": "queue" if rank <= 10 else ("reserve" if rank <= 13 else "watch")})
    return pd.DataFrame(rows).head(n).reset_index(drop=True)


def load_group(group_id: str) -> dict:
    if group_id not in _GROUPS:
        raise KeyError(f"нет группы {group_id}")
    d = _GROUPS[group_id]
    return {**d, "firms": d["firms"].copy(), "lots": d["lots"].copy()}


def search(query: str) -> pd.DataFrame:
    cols = ["pair_id", "firm_a_name", "firm_b_name", "rule_score", "band", "model_score", "group_id"]
    q = (query or "").strip()
    if not q:
        return pd.DataFrame(columns=cols)
    rows = []
    for gid, d in _GROUPS.items():
        names = dict(zip(d["firms"]["firm_inn"], d["firms"]["firm_name"]))
        hit_lot = q.isdigit() and int(q) in set(d["lots"]["deal_id"])
        for e in d["edges"]:
            if hit_lot or q in (e["a"], e["b"]):
                a, b = sorted([e["a"], e["b"]])
                rows.append({"pair_id": f"{a}|{b}", "firm_a_name": names[a], "firm_b_name": names[b],
                             "rule_score": e["rule_score"], "band": e["band"],
                             "model_score": d["group"]["model_score"], "group_id": gid})
    return pd.DataFrame(rows, columns=cols)


def record_feedback(group_id: str, label: str) -> None:
    if label not in ("confirmed", "false_alarm", "need_data"):
        raise ValueError(f"неизвестная метка {label}")
    _feedback.append({"group_id": group_id, "label": label, "ts": pd.Timestamp.now(tz="Asia/Tashkent")})


def retrain() -> dict:
    rng = random.Random(SEED + _state["retrains"])
    _state["retrains"] += 1
    old = list(_order())
    new = list(old)
    for _ in range(rng.randint(2, 3)):
        i = rng.randint(2, 9)
        j = rng.randint(0, i - 1)
        new.insert(j, new.pop(i))
    _state["order"] = new
    moved = [{"group_id": g, "old_rank": old.index(g) + 1, "new_rank": new.index(g) + 1}
             for g in new if old.index(g) != new.index(g)][:5]
    return {"metrics": load_model_page()["metrics"], "moved": moved}


def load_supplier(inn: str) -> dict | None:
    """Индекс поставщика (как pipeline.api.load_supplier): None — фирмы нет в индексе."""
    d = _SUPPLIERS.get(str(inn))
    return None if d is None else {**d, "features": dict(d["features"])}


def load_model_page() -> dict:
    bump = 0.01 * _state["retrains"]
    metrics = {"roc_auc": round(min(0.99, 0.91 + bump), 3), "p_at_10": 0.9, "p_at_50": round(min(1, 0.78 + bump), 2),
               "trap_rate_top50": 0.04, "holdout_types": ["ротация", "вечный проигравший"],
               "n_train": 4200, "n_test": 1100}
    pk = [{"k": k, "precision": round(max(0.5, 0.95 - 0.004 * k), 3)} for k in range(5, 105, 5)]
    fi = [{"feature": f, "importance": round(v, 3)} for (f, _), v in
          zip(_SHAP, [0.24, 0.19, 0.15, 0.12, 0.09, 0.06])]
    markets = [{"market_id": i, "keywords": kw, "size": 40 + 17 * i, "examples": [f"{kw[0]} xarid qilish", f"{kw[1]} yetkazib berish", f"{kw[2]} 2026"]}
               for i, kw in enumerate(_MARKETS)]
    return {"metrics": metrics, "pk_curve": pk, "feature_importance": fi, "markets": markets}


def selfcheck() -> None:
    q = load_queue(10)
    assert len(q) == 10 and set(q["band"]) <= set(BANDS)
    for gid in _GROUPS:
        g = load_group(gid)
        assert 2 <= len(g["firms"]) <= 5 and 3 <= len(g["lots"]) <= 12
    assert len(search(str(int(load_group("G01")["lots"]["deal_id"].iloc[0])))) > 0
    sup = [load_supplier(str(i)) for i in _SUPPLIERS]
    assert any(x and x["S"] is None for x in sup) and any(x is None for x in sup) and any(x and x["band"] == "высокий" for x in sup)
    print("mock_api selfcheck ok:", len(_GROUPS), "групп")


if __name__ == "__main__":
    selfcheck()
