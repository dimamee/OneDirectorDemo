"""Сырые статистики пар (без цены и без баллов правил): эпизоды, lift внутри рынка, победы, ротация.
Вход — deals, bids, (markets). Описан в pipeline/TECH.md (раздел features). Эпизод = общие лоты пары у одного заказчика за один день.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FEATURES = ["n_episodes", "n_eff", "share_a_with_b", "share_b_with_a", "lift", "wins_a", "wins_b", "n_switches",
            "switch_expected", "share_two_bidders", "n_pair_only_lots", "n_customers", "n_markets",
            "mean_gap_days", "customer_concentration", "recency_days"]


def pair_episodes(deals: pd.DataFrame, bids: pd.DataFrame, markets: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """→ (эпизоды пар, участия фирм). Эпизод: первый лот дня у заказчика, где встретились обе фирмы."""
    d = deals[["deal_id", "customer_inn", "date", "winner_inn", "n_participants"]].copy()
    # рынок для lift = заказчик × категория M1 (рулбук §3.2: ожидание считаем внутри того же заказчика и категории);
    # без markets.parquet — просто заказчик. Одна категория без заказчика растянула бы «рынок» на всю страну и раздула lift.
    d["market_id"] = (d["customer_inn"] + "|" + pd.Series(markets.set_index("deal_id")["market_id"].reindex(d["deal_id"]).to_numpy(), index=d.index).astype(str)
                      if markets is not None else d["customer_inn"])
    d["day"] = d["date"].dt.normalize()
    lots = bids[["deal_id", "firm_inn"]].merge(d, on="deal_id")
    part = lots.drop_duplicates(["firm_inn", "customer_inn", "day"])[["firm_inn", "customer_inn", "day", "market_id"]]
    pl = lots[["deal_id", "firm_inn"]].merge(lots[["deal_id", "firm_inn"]], on="deal_id", suffixes=("_a", "_b"))
    pl = pl[pl["firm_inn_a"] < pl["firm_inn_b"]].merge(d, on="deal_id")
    pl = pl.sort_values("date").drop_duplicates(["firm_inn_a", "firm_inn_b", "customer_inn", "day"])
    return pl, part


def pair_features(deals: pd.DataFrame, bids: pd.DataFrame, markets: pd.DataFrame | None = None,
                  min_episodes: int = 2) -> pd.DataFrame:
    ep, part = pair_episodes(deals, bids, markets)
    end = deals["date"].max().normalize()
    ep["age"] = (end - ep["day"]).dt.days
    ep = ep[ep["age"] <= 730].copy()                      # старше 24 мес. не учитываем
    ep["w"] = np.where(ep["age"] > 365, 0.5, 1.0)         # старше 12 мес. вес 0,5
    ep["won"] = np.where(ep["winner_inn"] == ep["firm_inn_a"], "a", np.where(ep["winner_inn"] == ep["firm_inn_b"], "b", "o"))
    ep["two"] = ep["n_participants"] == 2
    n_firm = part.groupby("firm_inn").size()
    n_mkt = part.drop_duplicates(["market_id", "customer_inn", "day"]).groupby("market_id").size()   # N_m: эпизодов рынка
    fm = part.groupby(["firm_inn", "market_id"]).size().rename("c").reset_index()

    rows = []
    for (a, b), g in ep.groupby(["firm_inn_a", "firm_inn_b"], sort=True):
        n = len(g)
        if n < min_episodes:
            continue
        g = g.sort_values("date")
        w = g["won"].to_numpy()
        ab = w[w != "o"]
        m = len(ab)
        p = (ab == "a").mean() if m else 0.0
        gaps = g["day"].diff().dt.days.dropna()
        rows.append({
            "pair_id": f"{a}|{b}", "firm_a": a, "firm_b": b, "n_episodes": n, "n_eff": float(g["w"].sum()),
            "share_a_with_b": n / n_firm[a], "share_b_with_a": n / n_firm[b],
            "wins_a": int((w == "a").sum()), "wins_b": int((w == "b").sum()),
            "n_switches": int((ab[1:] != ab[:-1]).sum()) if m > 1 else 0,
            "switch_expected": 2 * p * (1 - p) * (m - 1) if m > 1 else 0.0,
            "share_two_bidders": float(g["two"].mean()),
            "n_pair_only_lots": int(g["two"].sum()),
            "n_customers": g["customer_inn"].nunique(), "n_markets": g["market_id"].nunique(),
            "mean_gap_days": float(gaps.mean()) if len(gaps) else 0.0,
            "customer_concentration": g["customer_inn"].value_counts().iloc[0] / n,
            "recency_days": int(g["age"].min()),
        })
    f = pd.DataFrame(rows)
    # lift: наблюдаемые эпизоды / ожидаемые при независимости внутри рынков, где активны обе фирмы
    x = f[["pair_id", "firm_a", "firm_b"]].merge(fm.rename(columns={"firm_inn": "firm_a", "c": "ca"}), on="firm_a")
    x = x.merge(fm.rename(columns={"firm_inn": "firm_b", "c": "cb"}), on=["firm_b", "market_id"])
    x["e"] = x["ca"] * x["cb"] / x["market_id"].map(n_mkt)
    exp = x.groupby("pair_id")["e"].sum()
    f["lift"] = f["n_episodes"] / f["pair_id"].map(exp).fillna(0.0).clip(lower=0.05)
    return f[["pair_id", "firm_a", "firm_b"] + FEATURES]
