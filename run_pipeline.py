"""Полный прогон конвейера: deals/bids → (markets) → pairs → rules → M2 → groups → facts → suppliers → (brief). Описан в pipeline/TECH.md.
Запуск: python run_pipeline.py [--source auto|real|synth|both] [--sample N] [--n-queue 10]; --synth = --source synth.
"""
from __future__ import annotations

import argparse
import json
import time

import pandas as pd

from contracts import OUT, validate
from pipeline import groups as G
from pipeline import model
from pipeline.pairs import build_pairs, load_inputs
from pipeline.supplier import compute_index
from pipeline.synth import build


def stage(name: str, t0: float) -> float:
    print(f"  {name}: {time.time() - t0:.1f} с", flush=True)
    return time.time()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="auto", choices=["auto", "real", "synth", "both"])
    ap.add_argument("--synth", action="store_true")
    ap.add_argument("--sample", type=int, default=3000, help="число фоновых лотов синтетики")
    ap.add_argument("--n-queue", type=int, default=10)
    a = ap.parse_args()
    source = "synth" if a.synth else a.source
    if source == "auto":
        source = "both" if (OUT / "bids.parquet").exists() and (OUT / "deals.parquet").exists() else "synth"
    t = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    if source in ("synth", "both"):
        s = build(42, n_bg_lots=a.sample)
        for n in ("synth_deals", "synth_bids", "synth_labels"):
            s[n].to_parquet(OUT / f"{n}.parquet", index=False)
        s["registry"].to_csv(OUT / "registry.csv", index=False)
    deals, bids, reg = load_inputs(source)
    validate(deals, "deals"); validate(bids, "bids")
    t = stage(f"данные ({source}): {len(deals)} сделок, {len(bids)} участий", t)

    markets, meta = None, None
    try:
        from markets.train import fit_markets
        markets, meta = fit_markets(deals)
        validate(markets, "markets")
        markets.to_parquet(OUT / "markets.parquet", index=False)
        (OUT / "markets_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        print("  рынки: markets.train (B)")
    except Exception as e:
        print(f"  рынки: запасной вариант market_id = customer_inn ({type(e).__name__})")
    pairs = build_pairs(deals, bids, reg, markets)
    validate(pairs, "pairs")
    t = stage(f"пары и правила: {len(pairs)}", t)

    labels = pd.read_parquet(OUT / "synth_labels.parquet") if source != "real" else pd.DataFrame(columns=["pair_id", "synth_type", "label", "is_trap"])
    pairs, metrics = model.run(pairs, labels)
    t = stage(f"M2 {metrics['model']}: AUC {metrics['metrics']['roc_auc']:.2f}, P@10 {metrics['metrics']['p_at_10']:.2f}", t)

    g, pairs = G.build_groups(pairs, deals, bids, a.n_queue)
    validate(g, "groups"); validate(pairs, "pairs")
    pairs.to_parquet(OUT / "pairs.parquet", index=False)
    g.to_parquet(OUT / "groups.parquet", index=False)
    G.write_facts(g, pairs, deals, bids, (markets, meta) if markets is not None else None)
    (OUT / "run_meta.json").write_text(json.dumps({"source": source, "n_queue": a.n_queue}), encoding="utf-8")
    t = stage(f"группы и факты: {len(g)}", t)

    sup = compute_index(deals, bids, markets, reg)
    sup.to_parquet(OUT / "suppliers.parquet", index=False)
    t = stage(f"индекс поставщика: {len(sup)} фирм, с баллом {int(sup['S'].notna().sum())}, высокая полоса {int((sup['band'] == 'высокий').sum())}", t)

    try:
        from brief.api import get_brief
        for gid in g[g["status"] == "queue"]["group_id"]:
            get_brief(gid, json.loads((OUT / "facts" / f"{gid}.json").read_text(encoding="utf-8")))
        print("  справки: brief.api (B)")
    except Exception as e:
        print(f"  справки: пропущены ({type(e).__name__})")

    print(f"Итого: пар {len(pairs)}, групп {len(g)} (очередь {(g.status == 'queue').sum()}, резерв {(g.status == 'reserve').sum()}, "
          f"наблюдение {(g.status == 'watch').sum()}); медиана балла пары {pairs['rule_score'].median():.0f}")
    print(g.head(5)[["group_id", "rule_score", "band", "n_episodes", "status"]].to_string(index=False))


if __name__ == "__main__":
    main()
