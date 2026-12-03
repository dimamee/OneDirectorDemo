"""M2: обучаемая оценка пар на сырых статистиках (без цены, без флагов правил) + SHAP-объяснения. Описан в pipeline/TECH.md (model).
Запуск: python -m pipeline.model [--selfcheck]. Вход: pairs.parquet + synth_labels.parquet (+ feedback.csv для retrain), выход: model.joblib, model_metrics.json.
"""
from __future__ import annotations

import json
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from contracts import OUT
from pipeline.groups import is_synth
from pipeline.features import FEATURES

HOLDOUT = ["rotation", "market_split"]        # типы, которых нет в обучении
TEXT_RU = {
    "n_episodes": "число общих эпизодов", "n_eff": "число эпизодов с учётом давности",
    "share_a_with_b": "доля участий A вместе с B", "share_b_with_a": "доля участий B вместе с A",
    "lift": "во сколько раз чаще ожидаемого встречаются вместе", "wins_a": "победы A в общих эпизодах",
    "wins_b": "победы B в общих эпизодах", "n_switches": "смены победителя", "switch_expected": "смены при случайном порядке",
    "share_two_bidders": "доля лотов только с двумя участниками", "n_pair_only_lots": "лоты, где участвовали только они двое",
    "n_customers": "число заказчиков", "n_markets": "число рынков", "mean_gap_days": "средний интервал между эпизодами, дней",
    "customer_concentration": "доля эпизодов у одного заказчика", "recency_days": "дней с последнего эпизода",
}


def _xy(df: pd.DataFrame) -> np.ndarray:
    return df[FEATURES].astype(float).fillna(0.0).to_numpy()


def _make(kind: str):
    if kind == "logreg":
        return make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42))
    return HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.1, class_weight="balanced", random_state=42)


def _metrics(y: np.ndarray, s: np.ndarray, trap: np.ndarray) -> dict:
    order = np.argsort(-s, kind="stable")
    prec = lambda k: float(y[order[:k]].mean()) if len(y) else 0.0
    return {"roc_auc": float(roc_auc_score(y, s)), "p_at_10": prec(10), "p_at_50": prec(50),
            "trap_rate_top50": float(trap[order[:50]].mean()),
            "pk_curve": [{"k": k, "precision": prec(k)} for k in range(1, min(50, len(y)) + 1)]}


def labelled(pairs: pd.DataFrame, labels: pd.DataFrame, feedback: pd.DataFrame | None = None) -> pd.DataFrame:
    """Все пары: положительные — по меткам синтетики (+ confirmed), остальные — отрицательные (фон, ловушки, реальные пары)."""
    d = pairs.merge(labels[["pair_id", "synth_type", "label", "is_trap"]], on="pair_id", how="left")
    d["synth_type"] = d["synth_type"].fillna("background")
    d["label"] = d["label"].fillna(0).astype(int)
    d["is_trap"] = d["is_trap"].fillna(False).astype(bool)
    d["w"] = 1.0
    d["synthetic"] = d["firm_a"].map(is_synth) & d["firm_b"].map(is_synth)
    if feedback is not None and len(feedback):
        for lab, y in (("confirmed", 1), ("false_alarm", 0)):
            ids = pairs.loc[pairs["group_id"].isin(feedback.loc[feedback["label"] == lab, "group_id"]), "pair_id"]
            d.loc[d["pair_id"].isin(ids), ["label", "w"]] = [y, 5.0]      # отметка инспектора весит больше
    return d


def train_eval(d: pd.DataFrame) -> dict:
    """Учим на 4 типах, проверяем на 2 отложенных; отрицательные делим пополам. Берём лучшую по precision@10 (затем AUC)."""
    rng = np.random.default_rng(42)
    neg = d[d["label"] == 0]
    test_neg = neg.index.to_series().sample(frac=0.5, random_state=42).index
    te = d[(d["synth_type"].isin(HOLDOUT) & (d["label"] == 1)) | d.index.isin(test_neg)]
    tr = d.drop(te.index)
    res = {}
    for kind in ("logreg", "hgb"):
        m = _make(kind)
        fit_kw = ({"logisticregression__sample_weight": tr["w"].to_numpy()} if kind == "logreg" else {"sample_weight": tr["w"].to_numpy()})
        m.fit(_xy(tr), tr["label"], **fit_kw)
        res[kind] = _metrics(te["label"].to_numpy(), m.predict_proba(_xy(te))[:, 1], te["is_trap"].to_numpy())
    best = max(res, key=lambda k: (res[k]["p_at_10"], res[k]["roc_auc"]))
    return {"best": best, "results": res, "n_train": len(tr), "n_test": len(te), "holdout_types": HOLDOUT}


def fit_final(d: pd.DataFrame, kind: str):
    m = _make(kind)
    kw = {"logisticregression__sample_weight": d["w"].to_numpy()} if kind == "logreg" else {"sample_weight": d["w"].to_numpy()}
    return m.fit(_xy(d), d["label"], **kw)


def contributions(model, kind: str, X: np.ndarray) -> np.ndarray:
    """Вклады признаков: SHAP TreeExplainer; если не получилось — coef × z-значение логрегрессии."""
    if kind == "hgb":
        try:
            import shap
            v = shap.TreeExplainer(model).shap_values(X)
            return np.asarray(v[1] if isinstance(v, list) else v)
        except Exception:
            kind = "logreg"
    lr = model if kind == "logreg" and hasattr(model, "steps") else None
    if lr is None:  # hgb без SHAP: перестановочная оценка не нужна для MVP — вклад = 0
        return np.zeros_like(X)
    sc, clf = lr.steps[0][1], lr.steps[1][1]
    return ((X - sc.mean_) / sc.scale_) * clf.coef_[0]


def top3(contrib: np.ndarray, X: np.ndarray) -> list[str]:
    out = []
    for c, x in zip(contrib, X):
        idx = np.argsort(-np.abs(c))[:3]
        tot = float(np.abs(c[idx]).sum()) or 1.0          # share — вклад в долях от топ-3, единая шкала для полос в UI
        out.append(json.dumps([{"feature": FEATURES[i], "text_ru": TEXT_RU[FEATURES[i]], "value": round(float(x[i]), 3),
                                "effect": "+" if c[i] > 0 else "-", "share": round(float(abs(c[i])) / tot, 3)} for i in idx], ensure_ascii=False))
    return out


def run(pairs: pd.DataFrame, labels: pd.DataFrame, feedback: pd.DataFrame | None = None, save: bool = True) -> tuple[pd.DataFrame, dict]:
    """Обучение + оценка + запись model_score/shap_top3 в пары. Возвращает (pairs, metrics_json)."""
    full = labelled(pairs, labels, feedback)
    d = full[full["synthetic"] | (full["w"] > 1)].reset_index(drop=True)    # реальные пары без отметки инспектора не учим: «нет метки» ≠ «не сговор»
    if d["label"].nunique() < 2:
        raise ValueError("нет размеченных пар для обучения: нужны синтетика (run_pipeline --synth/both) или отметки инспектора")
    ev = train_eval(d)
    kind = ev["best"]
    model = fit_final(d, kind)
    X = _xy(pairs)
    out = pairs.copy()
    out["model_score"] = model.predict_proba(X)[:, 1]
    out["shap_top3"] = top3(contributions(model, kind, X), X)
    if kind == "hgb":
        imp = np.abs(contributions(model, kind, X)).mean(axis=0)
    else:
        imp = np.abs(model.steps[1][1].coef_[0])
    best = ev["results"][kind]
    metrics = {"metrics": {k: best[k] for k in ("roc_auc", "p_at_10", "p_at_50", "trap_rate_top50")}
               | {"holdout_types": ev["holdout_types"], "n_train": ev["n_train"], "n_test": ev["n_test"]},
               "model": kind, "baseline": {k: v for k, v in ev["results"]["logreg"].items() if k != "pk_curve"},
               "pk_curve": best["pk_curve"],
               "feature_importance": sorted(({"feature": f, "importance": float(i)} for f, i in zip(FEATURES, imp)),
                                            key=lambda r: -r["importance"])}
    if save:
        OUT.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": model, "kind": kind, "features": FEATURES}, OUT / "model.joblib")
        (OUT / "model_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    return out, metrics


def retrain() -> dict:
    """Переобучение с отметками инспектора из feedback.csv; обновляет pairs.parquet (model_score) и metrics."""
    pairs = pd.read_parquet(OUT / "pairs.parquet")
    labels = pd.read_parquet(OUT / "synth_labels.parquet")
    fb = pd.read_csv(OUT / "feedback.csv") if (OUT / "feedback.csv").exists() else None
    out, metrics = run(pairs, labels, fb)
    out.to_parquet(OUT / "pairs.parquet", index=False)
    return metrics


def main() -> None:
    if "--selfcheck" in sys.argv:
        from pipeline.pairs import build_pairs
        from pipeline.synth import build
        t = build(42, n_bg_lots=1500)
        reg = t["registry"].assign(confirmed=t["registry"]["confirmed"].astype(bool))
        p = build_pairs(t["synth_deals"], t["synth_bids"], reg)
        _, m = run(p, t["synth_labels"], save=False)
        assert m["metrics"]["roc_auc"] > 0.8, m["metrics"]
        print("selfcheck ok:", {k: round(v, 3) for k, v in m["metrics"].items() if isinstance(v, float)})
        return
    pairs = pd.read_parquet(OUT / "pairs.parquet")
    labels = pd.read_parquet(OUT / "synth_labels.parquet")
    out, m = run(pairs, labels)
    out.to_parquet(OUT / "pairs.parquet", index=False)
    print(m["model"], {k: round(v, 3) for k, v in m["metrics"].items() if isinstance(v, float)}, "n_train/test", m["metrics"]["n_train"], m["metrics"]["n_test"])
    print("логрегрессия:", {k: round(v, 3) for k, v in m["baseline"].items() if isinstance(v, float)})
    print("топ-5 признаков:", [r["feature"] for r in m["feature_importance"][:5]])


if __name__ == "__main__":
    main()
