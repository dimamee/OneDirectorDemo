"""Показатели для аналитического дашборда: охват данных, конкуренция, концентрация, воронка выявления, очередь, модель, отметки.
Считает по data/out/* (реальные сделки отдельно от синтетики) → dict / analytics.json. Описан в pipeline/TECH.md (analytics).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from contracts import BANDS, OUT
from pipeline.groups import is_synth


def _pct(a: float, b: float) -> float:
    return round(100 * a / b, 1) if b else 0.0


def compute() -> dict:
    deals = pd.read_parquet(OUT / "deals.parquet")
    bids = pd.read_parquet(OUT / "bids.parquet") if (OUT / "bids.parquet").exists() else pd.DataFrame(columns=["deal_id", "inn_known"])
    pairs = pd.read_parquet(OUT / "pairs.parquet")
    groups = pd.read_parquet(OUT / "groups.parquet")
    sums = deals[deals["currency"].fillna("Сум") == "Сум"]
    elig = int((deals["n_participants"] >= 2).sum())

    cov = {"n_deals": len(deals), "date_min": f"{deals['date'].min():%d.%m.%Y}", "date_max": f"{deals['date'].max():%d.%m.%Y}",
           "n_customers": int(deals["customer_inn"].nunique()), "n_winners": int(deals["winner_inn"].nunique()),
           "n_deals_with_bids": int(bids["deal_id"].nunique()), "eligible_deals": elig,
           "bids_coverage_pct": _pct(bids["deal_id"].nunique(), elig),
           "inn_known_pct": round(100 * float(bids["inn_known"].mean()), 1) if len(bids) else 0.0,
           "no_winner_pct": _pct(deals["winner_inn"].isna().sum(), len(deals)),
           "non_sum_pct": _pct(len(deals) - len(sums), len(deals)),
           "contract_sum_bln": round(float(sums["contract_sum"].sum()) / 1e9, 1)}

    k = deals["n_participants"].clip(upper=6)
    dist = k.value_counts().sort_index()
    comp = {"participants": [{"n": ("6+" if i == 6 else str(i)), "deals": int(v)} for i, v in dist.items()],
            "single_bidder_pct": _pct((deals["n_participants"] <= 1).sum(), len(deals)),
            "two_bidders_pct": _pct((deals["n_participants"] == 2).sum(), len(deals)),
            "mean_participants": round(float(deals["n_participants"].mean()), 2)}
    disc = (1 - sums["contract_sum"] / sums["start_price"]).replace([np.inf, -np.inf], np.nan).dropna() * 100
    disc = disc[(disc >= 0) & (disc <= 50)]
    h, edges = np.histogram(disc, bins=np.arange(0, 52, 2))
    comp["discount_hist"] = [{"from": int(e), "deals": int(c)} for e, c in zip(edges[:-1], h)]
    comp["discount_median_pct"] = round(float(disc.median()), 1)

    top_win = sums.groupby("winner_inn")["contract_sum"].sum().sort_values(ascending=False)
    cust = sums.groupby(["customer_inn", "customer_name"]).agg(lots=("deal_id", "size"), sum_bln=("contract_sum", lambda s: round(s.sum() / 1e9, 2)),
                                                                two_or_less=("n_participants", lambda s: round(100 * (s <= 2).mean(), 1))).reset_index()
    cust = cust[cust["lots"] >= 20].sort_values("sum_bln", ascending=False)
    conc = {"top10_winners_share_pct": _pct(top_win.head(10).sum(), top_win.sum()),
            "top10_customers_share_pct": _pct(sums.groupby("customer_inn")["contract_sum"].sum().nlargest(10).sum(), sums["contract_sum"].sum()),
            "top_customers": cust.head(10)[["customer_name", "lots", "sum_bln", "two_or_less"]].to_dict("records")}
    wk = deals.assign(week=deals["date"].dt.to_period("W").dt.start_time)
    wk = wk.groupby("week").agg(deals=("deal_id", "size"), mean_participants=("n_participants", "mean")).reset_index()
    wk = wk[wk["deals"] >= 0.3 * wk["deals"].median()]            # неполные недели по краям убираем
    trend = [{"week": f"{r.week:%d.%m}", "deals": int(r.deals), "mean_participants": round(float(r.mean_participants), 2)} for r in wk.itertuples()]

    real = ~(pairs["firm_a"].map(is_synth) | pairs["firm_b"].map(is_synth))
    def funnel(p: pd.DataFrame) -> list[dict]:
        steps = [("Пар с общими эпизодами", len(p)), ("Есть признак (балл > 0)", int((p["rule_score"] > 0).sum())),
                 ("Наблюдение и выше (≥ 25)", int((p["rule_score"] >= 25).sum())), ("Допущены к проверке (≥ 45)", int((p["rule_score"] >= 45).sum())),
                 ("Приоритет (≥ 70)", int((p["rule_score"] >= 70).sum()))]
        return [{"step": s, "pairs": n} for s, n in steps]
    bands = lambda p: [{"band": b, "pairs": int((p["band"] == b).sum())} for b in BANDS]
    sig = pairs[pairs["rule_score"] >= 25]["signals"].fillna("").str.split(",").explode()
    sig = sig[sig != ""].value_counts()
    det = {"funnel_real": funnel(pairs[real]), "funnel_synth": funnel(pairs[~real]), "bands_real": bands(pairs[real]), "bands_synth": bands(pairs[~real]),
           "median_pair_score": float(pairs["rule_score"].median()), "signals": [{"code": c, "pairs": int(n)} for c, n in sig.items()],
           "real_pairs": int(real.sum()), "real_pairs_ge45": int((pairs[real]["rule_score"] >= 45).sum()),
           "real_max_score": int(pairs[real]["rule_score"].max()) if real.any() else 0}

    q = groups[groups["status"] == "queue"]
    gr = {"queue": int((groups["status"] == "queue").sum()), "reserve": int((groups["status"] == "reserve").sum()),
          "watch": int((groups["status"] == "watch").sum()), "synthetic": int(groups["synthetic"].sum()), "real": int((~groups["synthetic"]).sum()),
          "queue_sum_at_risk_bln": round(float(q["sum_at_risk"].sum()) / 1e9, 1), "queue_mean_episodes": round(float(q["n_episodes"].mean()), 1) if len(q) else 0.0,
          "families": [{"family": f or "—", "groups": int(n)} for f, n in groups["families"].value_counts().items()],
          "queue_groups": [{"group_id": r.group_id, "score": int(r.rule_score), "band": r.band, "model": round(float(r.model_score), 2), "episodes": int(r.n_episodes),
                     "sum_bln": round(float(r.sum_at_risk) / 1e9, 2), "firms": len(r.firms), "synthetic": bool(r.synthetic)} for r in q.sort_values("rank").itertuples()]}

    m = json.loads((OUT / "model_metrics.json").read_text(encoding="utf-8")) if (OUT / "model_metrics.json").exists() else {}
    fb = pd.read_csv(OUT / "feedback.csv") if (OUT / "feedback.csv").exists() else pd.DataFrame(columns=["label"])
    return {"coverage": cov, "competition": comp, "concentration": conc, "trend": trend, "detection": det, "groups": gr, "model": m,
            "feedback": {l: int((fb["label"] == l).sum()) for l in ("confirmed", "false_alarm", "need_data")}}


if __name__ == "__main__":
    a = compute()
    (OUT / "analytics.json").write_text(json.dumps(a, ensure_ascii=False, default=float), encoding="utf-8")
    c = a["coverage"]
    print(f"analytics.json: {c['n_deals']} сделок, покрытие участников {c['bids_coverage_pct']} %, одна заявка {a['competition']['single_bidder_pct']} %, "
          f"реальных пар ≥ 45: {a['detection']['real_pairs_ge45']}")
