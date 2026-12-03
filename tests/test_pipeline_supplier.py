"""Индекс поставщика (pipeline/supplier.py): f1 «для вида», веса, уверенность, B1, объяснения. Спека: docs/supplier-rating-spec.md §5."""
import numpy as np
import pandas as pd
import pytest

from contracts import OUT
from pipeline.supplier import W, compute_index, explain_f1


def build(lots: list[tuple[str, list[str]]]):
    """lots: [(победитель, участники)] → deals, bids. Один заказчик, скидка 10 %."""
    deals = pd.DataFrame([{"deal_id": i, "customer_inn": "C1", "start_price": 100.0, "contract_sum": 90.0, "winner_inn": w,
                           "n_participants": len(p)} for i, (w, p) in enumerate(lots)])
    bids = pd.DataFrame([{"deal_id": i, "firm_inn": f, "firm_name": f"Фирма {f}"} for i, (w, p) in enumerate(lots) for f in p])
    return deals, bids


def row(lots, inn="A"):
    r = compute_index(*build(lots))
    return r[r["firm_inn"] == inn].iloc[0]


def test_honest_loser_low_f1():
    lots = [("A", ["A", "X"])] * 2 + [(f"B{i}", ["A", f"B{i}"]) for i in range(6) for _ in range(3)]
    r = row(lots)
    assert (r["n_part"], r["wins"], r["n_loss"]) == (20, 2, 18)
    assert r["f1"] < 0.3


def test_cover_bidder_high_f1_and_b1():
    lots = [("B", ["B", "A", "C", "D"])] * 10
    for inn in "ACD":
        r = row(lots, inn)
        assert r["f1"] >= 0.8 and r["top_b"] == "B" and r["co_top"] == 10 and bool(r["b1"])
    assert row(lots, "B")["f1"] == 0


def test_few_data():
    r = row([("B", ["A", "B"])] * 4)
    assert r["f1"] == 0 and r["confidence"] == "недостаточно данных" and pd.isna(r["S"])


def test_rare_partner():
    lots = [("B", ["A", "B"])] * 2 + [(f"X{i}", ["A", f"X{i}"]) for i in range(4)]
    r = row(lots)
    assert r["co_top"] == 2 and r["f1"] == 0 and not bool(r["b1"])


def test_zero_losses():
    r = row([("A", ["A", "B"])] * 6)
    assert r["f1"] == 0 and not np.isnan(r["f1"]) and r["wins"] == 6


def test_weights_and_f2_not_in_score():
    assert W["f1"] == 0.25 and W["f2"] == 0
    r = row([("B", ["B", "A"])] * 10)
    assert r["f2"] > 0                                                  # f2 считается и хранится
    f = {k: r[k] for k in W if not pd.isna(r[k]) and W[k] > 0}          # f7, f8 недоступны → вне знаменателя
    assert r["S"] == pytest.approx(round(100 * sum(W[k] * v for k, v in f.items()) / sum(W[k] for k in f), 1))


def test_mutual_and_registry_and_prices():
    lots = [("A", ["A", "B"])] * 3 + [("B", ["A", "B"])] * 3
    deals, bids = build(lots)
    reg = pd.DataFrame([("A", "P1", "x", True), ("B", "P1", "y", True), ("Z", "P2", "z", True)], columns=["firm_inn", "person_id", "address", "confirmed"])
    pr = pd.DataFrame([(i, f, 100.0 if f == w else 101.0) for i, (w, p) in enumerate(lots) for f in p], columns=["deal_id", "firm_inn", "price"])
    r = compute_index(deals, bids, None, reg, pr).set_index("firm_inn")
    assert r.at["A", "f4"] == 1 and r.at["A", "f7"] == 1 and r.at["A", "reg_basis"] == "person" and r.at["A", "f8"] == 1
    assert pd.isna(compute_index(deals, bids).set_index("firm_inn").at["A", "f7"])


def test_explain_text():
    r = row([("B", ["B", "A"])] * 12)
    t = explain_f1(r, "Фирма B")
    assert "Участвовал в 12 лотах, выиграл 0. В 12 из 12 проигрышей" in t["ru"] and "общих лотов: 12" in t["ru"]
    assert not any(w in (t["ru"] + t["uz"]).lower() for w in ("картел", "сговор установлен", "штраф"))


def test_control_lot_526876_not_high():
    if not (OUT / "deals.parquet").exists() or not (OUT / "bids.parquet").exists():
        pytest.skip("нет реальных данных")
    deals, bids = pd.read_parquet(OUT / "deals.parquet"), pd.read_parquet(OUT / "bids.parquet")
    part = bids.loc[bids["deal_id"] == 526876, "firm_inn"]
    if part.empty:
        pytest.skip("лота 526876 нет в кэше")
    r = compute_index(deals, bids)
    assert not r[r["firm_inn"].isin(part)]["band"].eq("высокий").any()


def test_api_load_supplier(tmp_path, monkeypatch):
    from pipeline import api
    deals, bids = build([("B", ["B", "A", "C"])] * 10)
    compute_index(deals, bids).to_parquet(tmp_path / "suppliers.parquet", index=False)
    monkeypatch.setattr(api, "OUT", tmp_path)
    api._suppliers.cache_clear()
    r = api.load_supplier("A")
    assert r["b1"] and r["features"]["f1"] >= 0.8 and r["top_partner"]["name"] == "Фирма B" and "Фирма B" in r["explanation_f1"]["ru"]
    assert api.load_supplier("nope") is None
    api._suppliers.cache_clear()
