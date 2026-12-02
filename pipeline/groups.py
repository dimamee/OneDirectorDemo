"""Группы (Louvain на парах ≥ 45; слабые пары 25–44 — «наблюдение»), очередь/резерв/наблюдение и факты групп.
Выход: groups.parquet, facts/G##.json, pairs.group_id. Описан в pipeline/TECH.md (groups). Факты — без ИНН и ФИО (псевдонимы «Фирма A»).
"""
from __future__ import annotations

import json
import re
from collections import Counter

import networkx as nx
import numpy as np
import pandas as pd

from contracts import OUT, band_of

LAW = {"P1": "ЗРУ-684 ст. 23 ч. 4; ЗРУ-850 ст. 29", "P1p": "ЗРУ-684 ст. 23 ч. 4 (требует проверки личности)",
       "P2": "ЗРУ-850 ст. 29", "P3": "контекст (в законе прямо нет)", "H1": "ЗРУ-850 ст. 4, ст. 19",
       "H2": "ЗРУ-850 ст. 29", "H3": "ЗРУ-850 ст. 19 ч. 2"}
ORDER = ["P1", "P1p", "P2", "P3", "H2", "H1", "H3"]


def is_synth(firm: str) -> bool:
    return bool(re.fullmatch(r"S\d{8}", firm))     # ключи синтетических фирм (pipeline/synth.py)


def alias_map(firms: list[str]) -> dict[str, str]:
    """Стабильные псевдонимы по отсортированным ИНН: Фирма A, B, … Z, A1, …"""
    def name(i: int) -> str:
        return chr(65 + i % 26) + (str(i // 26) if i >= 26 else "")
    return {f: f"Фирма {name(i)}" for i, f in enumerate(sorted(firms))}


def _lots_of(firms: list[str], deals: pd.DataFrame, bids: pd.DataFrame) -> pd.DataFrame:
    """Лоты, где участвовали ≥ 2 фирм группы."""
    b = bids[bids["firm_inn"].isin(firms)].groupby("deal_id").size()
    return deals[deals["deal_id"].isin(b[b >= 2].index)]


def _sum_ok(lots: pd.DataFrame) -> pd.DataFrame:
    return lots[lots["currency"].fillna("Сум") == "Сум"] if "currency" in lots else lots


def communities(pairs: pd.DataFrame) -> list[list[str]]:
    """Сильные группы (≥ 45), затем слабые (25–44) среди фирм, не вошедших в сильные."""
    out, used = [], set()
    for lo, hi in ((45, 101), (25, 45)):
        p = pairs[(pairs["rule_score"] >= lo) & (pairs["rule_score"] < hi) & ~pairs["firm_a"].isin(used) & ~pairs["firm_b"].isin(used)]
        if p.empty:
            continue
        g = nx.Graph()
        g.add_weighted_edges_from(zip(p["firm_a"], p["firm_b"], p["rule_score"]))
        for c in nx.community.louvain_communities(g, weight="weight", seed=42):
            if len(c) >= 2:
                out.append(sorted(c))
                used |= set(c)
    return out


def rank_groups(g: pd.DataFrame, n_queue: int, hidden: set[str] = frozenset()) -> pd.DataFrame:
    """Статус и ранг: очередь — топ-N групп ≥ 45 по model_score (при равенстве — балл, сумма); отметка «ложная тревога» → наблюдение."""
    g = g.copy()
    g["_out"] = ~((g["rule_score"] >= 45) & ~g["group_id"].isin(hidden))     # не допущены в очередь → «наблюдение»
    g["_ms"] = g["model_score"].round(2)
    g = g.sort_values(["_out", "_ms", "rule_score", "sum_at_risk"], ascending=[True, False, False, False], kind="stable").reset_index(drop=True)
    g["rank"] = np.arange(1, len(g) + 1)
    g["status"] = np.where(g["_out"], "watch", np.where(g["rank"] <= n_queue, "queue", "reserve"))
    return g.drop(columns=["_out", "_ms"])


def build_groups(pairs: pd.DataFrame, deals: pd.DataFrame, bids: pd.DataFrame, n_queue: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    for firms in communities(pairs):
        s = set(firms)
        pp = pairs[pairs["firm_a"].isin(s) & pairs["firm_b"].isin(s)]
        top = pp.sort_values(["rule_score", "model_score"], ascending=False).iloc[0]
        lots = _sum_ok(_lots_of(firms, deals, bids))
        rows.append({"group_id": "", "firms": firms, "rule_score": int(pp["rule_score"].max()), "band": band_of(int(pp["rule_score"].max())),
                     "model_score": float(pp["model_score"].max()), "families": top["families"] or "",
                     "n_episodes": int(lots.assign(d=lots["date"].dt.normalize()).drop_duplicates(["customer_inn", "d"]).shape[0]),
                     "sum_at_risk": float(lots["contract_sum"].sum()),
                     "synthetic": any(is_synth(f) for f in firms)})
    if not rows:
        return pd.DataFrame(columns=["group_id", "firms", "rule_score", "band", "model_score", "families", "n_episodes", "sum_at_risk", "synthetic", "status", "rank"]), pairs
    g = rank_groups(pd.DataFrame(rows), n_queue)
    g["group_id"] = [f"G{r:02d}" for r in g["rank"]]
    p = pairs.copy()
    p["group_id"] = None
    for gid, firms in zip(g["group_id"], g["firms"]):
        s = set(firms)
        p.loc[p["firm_a"].isin(s) & p["firm_b"].isin(s) & (p["rule_score"] >= 25), "group_id"] = gid
    return g, p


def _text(code: str, r: pd.Series, al: dict[str, str]) -> tuple[str, list]:
    A, B = al[r["firm_a"]], al[r["firm_b"]]
    n = int(r["n_episodes"])
    gen = lambda x: x.replace("Фирма", "Фирмы")
    if code == "H2":
        win, lose = (A, B) if r["wins_a"] >= r["wins_b"] else (B, A)
        w = int(max(r["wins_a"], r["wins_b"]))
        sh = r["share_b_with_a"] if r["wins_a"] >= r["wins_b"] else r["share_a_with_b"]
        return f"{lose} уступала {win.replace('Фирма', 'Фирме')} в {w} из {n} общих эпизодов; {round(sh * 100)} % участий {gen(lose)} — вместе с {win.replace('Фирма', 'Фирмой')}", [w, n]
    if code == "H1":
        return f"{A} и {B} встречаются вместе в {n} эпизодах — примерно в {round(float(r['lift']), 1)} раза чаще ожидаемого на этом рынке", [n, round(float(r["lift"]), 1)]
    if code == "H3":
        return f"Победы у {gen(A)} и {gen(B)} чередуются: {int(r['wins_a'])} и {int(r['wins_b'])} из {n} эпизодов, смен победителя {int(r['n_switches'])}", [int(r["wins_a"]), int(r["wins_b"]), int(r["n_switches"])]
    return {"P1": f"Общий директор или учредитель у {gen(A)} и {gen(B)} по данным реестра",
            "P1p": f"Совпадение у {gen(A)} и {gen(B)} только по ФИО — нужно проверить, тот ли это человек",
            "P2": f"В лотах участвовали только {A} и {B}", "P3": f"Общий адрес у {gen(A)} и {gen(B)} (адрес встречается у не более 5 фирм)"}[code], [n]


def build_facts(grow: pd.Series, pairs: pd.DataFrame, deals: pd.DataFrame, bids: pd.DataFrame, markets: tuple | None = None) -> dict:
    firms = list(grow["firms"])
    al = alias_map(firms)
    s = set(firms)
    pp = pairs[pairs["firm_a"].isin(s) & pairs["firm_b"].isin(s) & (pairs["rule_score"] >= 25)].sort_values("rule_score", ascending=False)
    lots = _lots_of(firms, deals, bids)
    ok = _sum_ok(lots)
    period = max(1, round((lots["date"].max() - lots["date"].min()).days / 30)) if len(lots) else 0
    signals, codes = [], set()
    for code in ORDER:
        hit = pp[pp["signals"].str.split(",").map(lambda x: code in x)]
        if len(hit):
            t, nums = _text(code, hit.iloc[0], al)
            signals.append({"code": code, "text_ru": t, "numbers": nums})
            codes.add(code)
    top = pp.iloc[0] if len(pp) else None
    shap = json.loads(top["shap_top3"]) if top is not None and isinstance(top.get("shap_top3"), str) else []
    custs = lots["customer_inn"].unique()
    title_words = Counter(w for t in lots["title"].dropna() for w in re.findall(r"[^\W\d_]{4,}", t.lower()))
    kw = [w for w, _ in title_words.most_common(3)]
    if markets is not None:
        mk, meta = markets
        mid = mk[mk["deal_id"].isin(lots["deal_id"])]["market_id"].mode()
        found = [m for m in meta.get("markets", []) if len(mid) and m["market_id"] == mid.iloc[0]]
        kw = found[0]["keywords"][:3] if found else kw
    n_sup = int(bids[bids["deal_id"].isin(deals[deals["customer_inn"].isin(custs)]["deal_id"])]["firm_inn"].nunique())
    legal = ["субподряд"] + (["узкий рынок"] if n_sup <= 5 else []) + (["загрузка мощностей"] if "H3" in codes else []) \
        + (["совпадение ФИО (тёзка)"] if "P1p" in codes else []) + (["общий брокер или адрес"] if "P3" in codes else [])
    disc = lambda d: round(float((1 - d["contract_sum"] / d["start_price"]).mean() * 100), 1) if len(d) else 0.0
    return {"group_id": grow["group_id"], "firms": [al[f] for f in sorted(firms)], "band": grow["band"],
            "rule_score": int(grow["rule_score"]), "model_score": round(float(grow["model_score"]), 3),
            "n_episodes": int(grow["n_episodes"]), "period_months": int(period), "sum_at_risk_uzs": int(grow["sum_at_risk"]),
            "market": {"keywords": kw, "n_active_suppliers": n_sup}, "signals": signals, "shap_top3": shap,
            "legal_explanations": legal,
            "discount_context": {"pair_avg_pct": disc(ok), "customer_avg_pct": disc(_sum_ok(deals[deals["customer_inn"].isin(custs)]))}}


def write_facts(g: pd.DataFrame, pairs, deals, bids, markets=None) -> None:
    d = OUT / "facts"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("G*.json"):
        f.unlink()
    for _, r in g.iterrows():
        (d / f"{r['group_id']}.json").write_text(json.dumps(build_facts(r, pairs, deals, bids, markets), ensure_ascii=False, indent=1), encoding="utf-8")
