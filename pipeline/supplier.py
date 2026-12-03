"""Индекс риска поставщика S (0–100): признаки f1–f8, уверенность, полоса, правило B1, объяснения ru/uz.
Спецификация: docs/supplier-rating-spec.md §5; описан в pipeline/TECH.md (supplier). Запуск: python -m pipeline.supplier [--source real|synth|both].
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from contracts import OUT

W = {"f1": 0.25, "f2": 0.0, "f3": 0.15, "f4": 0.15, "f5": 0.15, "f6": 0.05, "f7": 0.15, "f8": 0.05}
K = 5                      # сила сглаживания: f_adj = (n·f + K·prior) / (n + K)
MIN_PART = 5               # меньше участий — «недостаточно данных»
MIN_CO = 3                 # минимум общих лотов с партнёром (f1, f4)
CONF = ["недостаточно данных", "низкая", "нормальная"]
LAW = "ЗРУ-850 ст. 29 ч. 4 п. 5"


def _smooth(f: pd.Series, n: pd.Series, prior: pd.Series) -> pd.Series:
    adj = (n * f + K * prior) / (n + K)
    return adj.where(prior.notna(), f)                 # нет prior → оставляем как есть


def _prior(f: pd.Series, cat: pd.Series) -> pd.Series:
    """Медиана признака по категории (по фирмам, где он определён), разнесённая на каждую фирму."""
    return cat.map(f.groupby(cat).median())


def _band(s: float) -> str | None:
    return None if pd.isna(s) else ("высокий" if s >= 70 else "средний" if s >= 40 else "низкий")


def compute_index(deals: pd.DataFrame, bids: pd.DataFrame, markets: pd.DataFrame | None = None,
                  registry: pd.DataFrame | None = None, bid_prices: pd.DataFrame | None = None) -> pd.DataFrame:
    """→ по строке на фирму: n_part, wins, f1..f8 (NaN = недоступно), S, confidence, band, top_b, co_top, b1.
    registry: firm_inn, person_id, address, confirmed. bid_prices: deal_id, firm_inn, price (иначе f8 недоступна)."""
    d = deals.drop_duplicates("deal_id").set_index("deal_id")
    b = bids.drop_duplicates(["deal_id", "firm_inn"])[["deal_id", "firm_inn", "firm_name"]]
    b = b.join(d[["winner_inn", "customer_inn", "n_participants"]], on="deal_id")
    b["cat"] = b["customer_inn"].astype(str)
    if markets is not None:
        m = b["deal_id"].map(markets.drop_duplicates("deal_id").set_index("deal_id")["market_id"])
        b["cat"] = m.astype("string").fillna(b["cat"])

    firm = b.groupby("firm_inn").agg(n_part=("deal_id", "size"), firm_name=("firm_name", "first"))
    firm["wins"] = b[b["firm_inn"] == b["winner_inn"]].groupby("firm_inn").size().reindex(firm.index).fillna(0).astype(int)
    firm["cat"] = b.groupby(["firm_inn", "cat"]).size().rename("c").reset_index().sort_values(["c", "cat"], ascending=[False, True]) \
        .drop_duplicates("firm_inn").set_index("firm_inn")["cat"]

    # совместное участие: co[(A,B)] — общие лоты (в обе стороны)
    lots = b[["deal_id", "firm_inn"]]
    pl = lots.merge(lots, on="deal_id", suffixes=("", "_b"))
    pl = pl[pl["firm_inn"] != pl["firm_inn_b"]]
    co = pl.groupby(["firm_inn", "firm_inn_b"]).size().rename("co")
    co_d = co.to_dict()

    # проигрыши: lose — сколько лотов A проиграл победителю B; top — один раз выбранный top_B (общий для f1, f2 и B1)
    lost = b[b["winner_inn"].notna() & (b["winner_inn"] != b["firm_inn"])]
    lose = lost.groupby(["firm_inn", "winner_inn"]).size().rename("n").reset_index()
    lose["co"] = [co_d.get((a, w), 0) for a, w in zip(lose["firm_inn"], lose["winner_inn"])]
    top = lose.sort_values(["n", "co", "winner_inn"], ascending=[False, False, True]).drop_duplicates("firm_inn").set_index("firm_inn")
    firm["n_loss"] = lost.groupby("firm_inn").size().reindex(firm.index).fillna(0).astype(int)
    firm["top_b"] = top["winner_inn"].reindex(firm.index)
    firm["loss_top"] = top["n"].reindex(firm.index).fillna(0).astype(int)
    firm["co_top"] = top["co"].reindex(firm.index).fillna(0).astype(int)

    # f2 (в балл не входит, нужен для объяснения и f1) и f1
    n_part, n_loss = firm["n_part"], firm["n_loss"]
    f2_raw = (firm["loss_top"] / n_loss).where(n_loss > 0)
    firm["f2_raw"] = f2_raw
    firm["f2"] = _smooth(f2_raw, n_loss, _prior(f2_raw, firm["cat"]))
    loss_rate = 1 - firm["wins"] / n_part
    gate = (n_part >= MIN_PART) & (firm["co_top"] >= MIN_CO) & (n_loss > 0)
    firm["f1"] = (loss_rate * firm["f2"]).where(gate, 0.0).fillna(0.0)

    # f3: устойчивая пара
    f3 = co.groupby("firm_inn").max().reindex(firm.index).fillna(0) / n_part
    firm["f3"] = _smooth(f3, n_part, _prior(f3, firm["cat"]))

    # f4: A выигрывал у B и B у A, при co ≥ 3
    beat = set(zip(lose["winner_inn"], lose["firm_inn"]))                      # (кто выиграл, у кого проиграл)
    mutual = {a for a, w in zip(lose["firm_inn"], lose["winner_inn"]) if (a, w) in beat and co_d.get((a, w), 0) >= MIN_CO}
    firm["f4"] = firm.index.isin(mutual).astype(float)

    # f5: нет ценовой борьбы (медианная скидка по выигранным лотам)
    disc = (1 - deals["contract_sum"] / deals["start_price"]).where(deals["start_price"] > 0)
    med = pd.DataFrame({"firm": deals["winner_inn"], "disc": disc}).dropna().groupby("firm")["disc"].median()
    firm["f5"] = (1 - (med / 0.05).clip(0, 1)).reindex(firm.index)

    # f6: «свой» заказчик (доля побед у самого частого заказчика), сглаживание по числу побед
    won = b[b["firm_inn"] == b["winner_inn"]]
    f6 = (won.groupby(["firm_inn", "customer_inn"]).size().groupby("firm_inn").max() / firm["wins"].where(firm["wins"] > 0)).reindex(firm.index)
    firm["f6"] = _smooth(f6, firm["wins"], _prior(f6, firm["cat"]))

    # f7: общий person_id / адрес с партнёром по лоту; NaN — фирмы нет в реестре
    firm["f7"], firm["reg_basis"] = np.nan, None
    if registry is not None and len(registry):
        r = registry
        if "confirmed" in r:
            r = r[r["confirmed"].astype(str).str.lower().isin(["true", "1", "да", "yes"])]
        partners = pl.groupby("firm_inn")["firm_inn_b"].agg(set)
        for key, label in (("person_id", "person"), ("address", "address")):      # человек сильнее адреса: идёт первым
            rk = r[r[key].fillna("").astype(str) != ""]
            groups = rk.groupby(key)["firm_inn"].agg(set)
            for inn, ks in rk.groupby("firm_inn")[key].agg(set).items():
                if inn in firm.index and pd.isna(firm.at[inn, "reg_basis"]):
                    linked = set().union(*(groups[k] for k in ks)) - {inn}
                    if linked & partners.get(inn, set()):
                        firm.at[inn, "reg_basis"] = label
        firm.loc[firm.index.isin(r["firm_inn"]), "f7"] = 0.0
        firm.loc[firm["reg_basis"].notna(), "f7"] = 1.0

    # f8: ставка «для вида» — по проигранным лотам std(bid/winner − 1) < 0.01 и mean ∈ [0.5 %, 5 %]; нужны ≥ 3 лотов
    firm["f8"] = np.nan
    if bid_prices is not None and len(bid_prices):
        p = bid_prices.merge(d[["winner_inn"]], left_on="deal_id", right_index=True)
        wp = p[p["firm_inn"] == p["winner_inn"]].set_index("deal_id")["price"]
        p = p[p["firm_inn"] != p["winner_inn"]]
        p = p.assign(ratio=p["price"] / p["deal_id"].map(wp) - 1).dropna(subset=["ratio"])
        g = p.groupby("firm_inn")["ratio"].agg(["size", "std", "mean"])
        g = g[(g["size"] >= MIN_CO) & g.index.isin(firm.index)]
        firm.loc[g.index, "f8"] = ((g["std"].fillna(0) < 0.01) & g["mean"].between(0.005, 0.05)).astype(float)

    # балл по доступным признакам; вес 0 (f2) знаменатель не трогает
    wv = pd.Series(W)
    fs = list(W)
    num = (firm[fs].fillna(0) * wv).sum(axis=1)
    den = (firm[fs].notna() * wv).sum(axis=1)
    s = (100 * num / den.where(den > 0)).round(1)

    # уверенность: по n_part, ниже на ступень, если у большинства лотов фирмы число участников не сходится
    conf = np.where(n_part < MIN_PART, 0, np.where(n_part < 15, 1, 2))
    seen = b.groupby("deal_id")["firm_inn"].transform("size")
    bad = (b["n_participants"] != seen).groupby(b["firm_inn"]).mean().reindex(firm.index).fillna(0)
    conf = np.where(bad > 0.5, np.maximum(conf - 1, 0), conf)
    firm["confidence"] = [CONF[i] for i in conf]
    firm["S"] = s.where(conf > 0)
    firm["band"] = firm["S"].map(_band)
    # B1 (trust-score-points): ≥ 5 участий, 0 побед, ≥ 70 % проигрышей одной фирме — те же top_b / loss_top, что у f1
    firm["b1"] = (n_part >= MIN_PART) & (firm["wins"] == 0) & (n_loss > 0) & (firm["loss_top"] >= 0.7 * n_loss)
    return firm.drop(columns="cat").reset_index()


def explain_f1(r: pd.Series | dict, partner_name: str = "") -> dict[str, str]:
    """Текст признака f1 (ru/uz); цифры — из тех же полей, что у f1 и B1."""
    n, w, nl, k, co = int(r["n_part"]), int(r["wins"]), int(r["n_loss"]), int(r["loss_top"]), int(r["co_top"])
    who = f" «{partner_name}»" if partner_name else ""
    return {"ru": f"Участвовал в {n} лотах, выиграл {w}. В {k} из {nl} проигрышей победила одна и та же фирма{who} (общих лотов: {co}). "
                  f"Признак участия «для вида» ({LAW}). Требует проверки.",
            "uz": f"{n} ta lotda ishtirok etdi, {w} tasida g'olib bo'ldi. {nl} ta yutqazishning {k} tasida bir xil firma{who} g'olib bo'ldi "
                  f"(umumiy lotlar: {co}). «Ko'rinish uchun» ishtirok belgisi (ZRU-850, 29-modda, 4-qism, 5-band). Tekshiruv talab etiladi."}


def main(source: str = "real") -> pd.DataFrame | None:
    from pipeline.pairs import load_inputs
    try:
        deals, bids, reg = load_inputs(source)
        mk = OUT / "markets.parquet"
        markets = pd.read_parquet(mk) if mk.exists() and source == "real" else None
    except FileNotFoundError as e:
        print(f"нет входных данных ({e.filename}): сначала scraper или run_pipeline --synth")
        return None
    df = compute_index(deals, bids, markets, reg)
    df.to_parquet(OUT / "suppliers.parquet", index=False)
    print(f"suppliers.parquet: {len(df)} фирм, с баллом {int(df['S'].notna().sum())}, высокая полоса {int((df['band'] == 'высокий').sum())}, B1 {int(df['b1'].sum())}")
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="real", choices=["real", "synth", "both"])
    sys.exit(0 if main(ap.parse_args().source) is not None else 1)
