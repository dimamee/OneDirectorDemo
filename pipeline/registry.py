"""Лист для ручного заполнения реестра по реальным парам: топ-N пар с известными ИНН → data/out/registry_todo.csv.
Заполненный файл сохраняют как data/out/registry_real.csv — pairs.py подхватит его сам. Описан в pipeline/TECH.md (registry).
"""
from __future__ import annotations

import argparse

import pandas as pd

from contracts import OUT
from pipeline.groups import is_synth

COLS = ["pair_id", "firm_inn", "firm_name", "person_id", "role", "address", "date_from", "date_to", "confirmed"]


def todo(n: int = 30) -> pd.DataFrame:
    p = pd.read_parquet(OUT / "pairs.parquet")
    b = pd.read_parquet(OUT / "bids.parquet").drop_duplicates("firm_inn").set_index("firm_inn")["firm_name"]
    ok = ~(p["firm_a"].map(is_synth) | p["firm_b"].map(is_synth) | p["firm_a"].str.startswith("nm:") | p["firm_b"].str.startswith("nm:"))
    top = p[ok].sort_values(["rule_score", "n_episodes", "model_score"], ascending=False).head(n)
    rows = [{"pair_id": r.pair_id, "firm_inn": f, "firm_name": b.get(f, ""), "person_id": "", "role": "", "address": "",
             "date_from": "", "date_to": "", "confirmed": ""} for r in top.itertuples() for f in (r.firm_a, r.firm_b)]
    return pd.DataFrame(rows, columns=COLS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    t = todo(ap.parse_args().n)
    t.to_csv(OUT / "registry_todo.csv", index=False)
    print(f"registry_todo.csv: {t['pair_id'].nunique()} пар, {len(t)} строк (пары с nm:-фирмами пропущены: нет ИНН)")
