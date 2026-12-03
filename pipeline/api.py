"""API для интерфейса (контракт CLAUDE.md §6): очередь, карточка группы, поиск, отметки, переобучение, страница «Модель».
Читает data/out/*; кэш lru_cache сбрасывается после retrain. Описан в pipeline/TECH.md (api).
"""
from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import pandas as pd

from contracts import OUT
from pipeline.groups import LAW, alias_map, rank_groups, _lots_of
from pipeline.supplier import explain_f1

QUEUE_COLS = ["group_id", "rank", "rule_score", "band", "model_score", "families", "n_episodes", "sum_at_risk", "status", "synthetic"]
SEARCH_COLS = ["pair_id", "firm_a_name", "firm_b_name", "rule_score", "band", "model_score", "group_id"]
LABELS = {"confirmed", "false_alarm", "need_data"}


@lru_cache(maxsize=None)
def _groups() -> pd.DataFrame:
    return pd.read_parquet(OUT / "groups.parquet")


@lru_cache(maxsize=None)
def _pairs() -> pd.DataFrame:
    return pd.read_parquet(OUT / "pairs.parquet")


@lru_cache(maxsize=None)
def _data() -> tuple[pd.DataFrame, pd.DataFrame]:
    from pipeline.pairs import load_inputs
    meta = json.loads((OUT / "run_meta.json").read_text(encoding="utf-8"))
    d, b, _ = load_inputs(meta["source"])
    return d, b


@lru_cache(maxsize=None)
def _suppliers() -> pd.DataFrame | None:
    p = OUT / "suppliers.parquet"
    return pd.read_parquet(p).set_index("firm_inn", drop=False) if p.exists() else None


def _clear() -> None:
    for f in (_groups, _pairs, _data, _suppliers):
        f.cache_clear()


def ready() -> bool:
    return all((OUT / n).exists() for n in ("groups.parquet", "pairs.parquet", "run_meta.json")) and any((OUT / "facts").glob("G*.json"))


def load_queue(n: int = 10) -> pd.DataFrame:
    return _groups().sort_values("rank").head(n)[QUEUE_COLS].reset_index(drop=True)


def load_group(group_id: str) -> dict:
    g = _groups()
    row = g[g["group_id"] == group_id]
    if row.empty:
        raise KeyError(f"Группа {group_id} не найдена")
    row = row.iloc[0]
    fpath = OUT / "facts" / f"{group_id}.json"
    facts = json.loads(fpath.read_text(encoding="utf-8")) if fpath.exists() else {}
    firms = list(row["firms"])
    deals, bids = _data()
    names = bids.drop_duplicates("firm_inn").set_index("firm_inn")["firm_name"]
    al = alias_map(firms)
    fdf = pd.DataFrame({"firm_inn": firms, "firm_name": [names.get(f, f) for f in firms], "alias": [al[f] for f in firms]})
    s = set(firms)
    pp = _pairs()
    pp = pp[pp["firm_a"].isin(s) & pp["firm_b"].isin(s) & (pp["rule_score"] >= 1)]
    edges = [{"a": r.firm_a, "b": r.firm_b, "rule_score": int(r.rule_score), "band": r.band, "label": r.signals or ""} for r in pp.itertuples()]
    lots = _lots_of(firms, deals, bids)
    win = bids[bids["is_winner"]].drop_duplicates("deal_id").set_index("deal_id")["firm_name"]
    lots = lots.assign(winner_name=lots["deal_id"].map(win)).sort_values("date", ascending=False)[
        ["deal_id", "lot_url", "customer_name", "date", "start_price", "contract_sum", "winner_name"]].reset_index(drop=True)
    return {"group": row.to_dict(), "firms": fdf, "edges": edges,
            "signals": [{"code": x["code"], "text_ru": x["text_ru"], "law": LAW.get(x["code"], "")} for x in facts.get("signals", [])],
            "shap_top3": facts.get("shap_top3", []), "market": facts.get("market", {}),
            "legal_explanations": facts.get("legal_explanations", []), "discount_context": facts.get("discount_context", {}),
            "lots": lots, "facts": facts}


def search(query: str) -> pd.DataFrame:
    q = str(query).strip()
    empty = pd.DataFrame(columns=SEARCH_COLS)
    if not q:
        return empty
    deals, bids = _data()
    p = _pairs()
    hit = p[(p["firm_a"] == q) | (p["firm_b"] == q)]
    if q.isdigit():
        ids = deals[(deals["deal_id"] == int(q)) | deals["lot_url"].str.endswith("/" + q[-6:])]["deal_id"]
        firms = set(bids[bids["deal_id"].isin(ids)]["firm_inn"])
        hit = pd.concat([hit, p[p["firm_a"].isin(firms) & p["firm_b"].isin(firms)]]).drop_duplicates("pair_id")
    if hit.empty:
        return empty
    names = bids.drop_duplicates("firm_inn").set_index("firm_inn")["firm_name"]
    hit = hit.sort_values("rule_score", ascending=False).head(50)
    return pd.DataFrame({"pair_id": hit["pair_id"], "firm_a_name": hit["firm_a"].map(names).fillna(hit["firm_a"]),
                         "firm_b_name": hit["firm_b"].map(names).fillna(hit["firm_b"]), "rule_score": hit["rule_score"],
                         "band": hit["band"], "model_score": hit["model_score"], "group_id": hit["group_id"]}).reset_index(drop=True)


def record_feedback(group_id: str, label: str) -> None:
    if label not in LABELS:
        raise ValueError(f"label должен быть одним из {sorted(LABELS)}")
    f = OUT / "feedback.csv"
    ts = datetime.now(ZoneInfo("Asia/Tashkent")).strftime("%Y-%m-%d %H:%M:%S")
    with f.open("a", encoding="utf-8") as fh:
        if fh.tell() == 0:
            fh.write("group_id,label,ts\n")
        fh.write(f"{group_id},{label},{ts}\n")


def retrain() -> dict:
    """Переобучение M2 с отметками инспектора → новые model_score и ранги (состав групп не меняется)."""
    from pipeline import model
    old = _groups().set_index("group_id")["rank"].to_dict()
    metrics = model.retrain()
    pairs = pd.read_parquet(OUT / "pairs.parquet")
    g = pd.read_parquet(OUT / "groups.parquet")
    ms = pairs.dropna(subset=["group_id"]).groupby("group_id")["model_score"].max()
    g["model_score"] = g["group_id"].map(ms).fillna(g["model_score"])
    fb = pd.read_csv(OUT / "feedback.csv") if (OUT / "feedback.csv").exists() else pd.DataFrame(columns=["group_id", "label"])
    hidden = set(fb.loc[fb["label"] == "false_alarm", "group_id"])
    n_queue = int(json.loads((OUT / "run_meta.json").read_text(encoding="utf-8")).get("n_queue", 10))
    g = rank_groups(g, n_queue, hidden)
    g.to_parquet(OUT / "groups.parquet", index=False)
    _clear()
    moved = [{"group_id": r.group_id, "old_rank": int(old.get(r.group_id, r.rank)), "new_rank": int(r.rank)}
             for r in g.itertuples() if old.get(r.group_id, r.rank) != r.rank]
    return {"metrics": metrics["metrics"], "moved": moved}


def load_model_page() -> dict:
    m = json.loads((OUT / "model_metrics.json").read_text(encoding="utf-8"))
    mk = OUT / "markets_meta.json"
    markets = json.loads(mk.read_text(encoding="utf-8")).get("markets", []) if mk.exists() else []
    return {"metrics": m["metrics"], "pk_curve": m["pk_curve"], "feature_importance": m["feature_importance"], "markets": markets}


def load_supplier(inn: str) -> dict | None:
    """Индекс поставщика (GET /suppliers/{inn}): {"inn","name","n_part","wins","S","band","confidence","features":{f1..f8},
    "b1","top_partner":{"inn","name","losses","co"}|None,"explanation_f1":{"ru","uz"}|None}. None — файла или фирмы нет."""
    t = _suppliers()
    if t is None or inn not in t.index:
        return None
    r = t.loc[inn]
    nan = lambda v: None if pd.isna(v) else float(v)
    top = None if pd.isna(r["top_b"]) else {"inn": r["top_b"], "name": str(t["firm_name"].get(r["top_b"], "")),
                                           "losses": int(r["loss_top"]), "co": int(r["co_top"])}
    return {"inn": inn, "name": r["firm_name"], "n_part": int(r["n_part"]), "wins": int(r["wins"]), "S": nan(r["S"]),
            "band": r["band"] if pd.notna(r["band"]) else None, "confidence": r["confidence"],
            "features": {f"f{i}": nan(r[f"f{i}"]) for i in range(1, 9)}, "b1": bool(r["b1"]), "top_partner": top,
            "explanation_f1": explain_f1(r, top["name"]) if top and (r["f1"] > 0 or r["b1"]) else None}
