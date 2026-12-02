"""Пары: признаки (features.py) + правила (rules.py) → data/out/pairs.parquet. Описан в pipeline/TECH.md (pairs).
Запуск: python -m pipeline.pairs [--source real|synth|both]. markets.parquet (от B) — если есть, иначе market_id = customer_inn.
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from contracts import OUT, validate
from pipeline.features import pair_features
from pipeline.rules import REG_COLS, score


def load_inputs(source: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame | None]:
    parts_d, parts_b, regs = [], [], []
    if source in ("real", "both"):
        parts_d.append(pd.read_parquet(OUT / "deals.parquet"))
        parts_b.append(pd.read_parquet(OUT / "bids.parquet"))
    if source in ("synth", "both"):
        parts_d.append(pd.read_parquet(OUT / "synth_deals.parquet"))
        parts_b.append(pd.read_parquet(OUT / "synth_bids.parquet"))
        r = pd.read_csv(OUT / "registry.csv", dtype=str, keep_default_na=False)
        r["confirmed"] = r["confirmed"].str.lower() == "true"
        regs.append(r)
    deals, bids = pd.concat(parts_d, ignore_index=True), pd.concat(parts_b, ignore_index=True)
    real_reg = OUT / "registry_real.csv"          # реестр реальных фирм, заполняется вручную (pipeline/registry.py → registry_todo.csv)
    if source != "synth" and real_reg.exists():
        r = pd.read_csv(real_reg, dtype=str, keep_default_na=False)
        r["confirmed"] = r["confirmed"].str.lower().isin(["true", "1", "да", "yes"])
        regs.append(r)
    reg = pd.concat(regs, ignore_index=True)[REG_COLS] if regs else None
    return deals, bids, reg


def build_pairs(deals: pd.DataFrame, bids: pd.DataFrame, reg: pd.DataFrame | None,
                markets: pd.DataFrame | None = None) -> pd.DataFrame:
    bids = bids[bids["deal_id"].isin(deals["deal_id"])]
    f = pair_features(deals, bids, markets)
    sc = pd.DataFrame([score((a, b), r, reg) for a, b, r in zip(f["firm_a"], f["firm_b"], f.to_dict("records"))])
    out = pd.concat([f, sc], axis=1)
    out["model_score"] = float("nan")     # заполняет model.py
    out["group_id"] = None                # заполняет groups.py
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="both", choices=["real", "synth", "both"])
    a = ap.parse_args()
    deals, bids, reg = load_inputs(a.source)
    mk = OUT / "markets.parquet"
    markets = pd.read_parquet(mk) if mk.exists() else None
    print("рынки:", "markets.parquet (B)" if markets is not None else "market_id = customer_inn")
    pairs = build_pairs(deals, bids, reg, markets)
    validate(pairs, "pairs")
    pairs.to_parquet(OUT / "pairs.parquet", index=False)
    print(f"pairs.parquet: {len(pairs)} пар; по полосам: " + ", ".join(f"{k} {v}" for k, v in pairs["band"].value_counts().items()))


if __name__ == "__main__":
    sys.exit(main())
