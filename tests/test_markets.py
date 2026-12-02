"""Тесты M1 «Рынки» (markets/train.py): схема, уникальность, темы, детерминизм, крайние случаи.
Описание модуля — markets/TECH.md.
"""
import json

import pandas as pd
import pytest

import contracts
from markets.train import fit_markets, main, normalize, synthetic_deals, theme_purity


@pytest.fixture(scope="module")
def syn() -> pd.DataFrame:
    return synthetic_deals()


@pytest.fixture(scope="module")
def fitted(syn):
    return fit_markets(syn)


def test_schema(syn, fitted):
    m, meta = fitted
    contracts.validate(m, "markets")
    assert list(m.columns) == ["deal_id", "market_id"]
    assert set(meta) == {"k", "silhouette", "markets"}
    assert isinstance(meta["k"], int) and isinstance(meta["silhouette"], float)
    assert meta["k"] == m["market_id"].nunique()
    for x in meta["markets"]:
        assert set(x) == {"market_id", "keywords", "size", "examples"}
        assert isinstance(x["market_id"], int) and isinstance(x["size"], int)
        assert 1 <= len(x["keywords"]) <= 5 and all(isinstance(w, str) for w in x["keywords"])
        assert 1 <= len(x["examples"]) <= 3
    assert sum(x["size"] for x in meta["markets"]) == len(syn)
    json.dumps(meta, ensure_ascii=False)


def test_each_deal_once(syn, fitted):
    m, _ = fitted
    assert len(m) == len(syn) and m["deal_id"].is_unique
    assert set(m["deal_id"]) == set(syn["deal_id"])


def test_five_themes_in_one_cluster(syn):
    m, _ = fit_markets(syn, ks=(5,))
    purity = theme_purity(syn, m)
    assert (purity >= 0.8).all(), purity.to_dict()


def test_deterministic(syn, fitted):
    m2, meta2 = fit_markets(syn)
    pd.testing.assert_frame_equal(fitted[0], m2)
    assert fitted[1] == meta2


def test_empty_titles_go_to_minus_one():
    extra = pd.DataFrame({"deal_id": [9001, 9002, 9003], "title": [None, "", "  123 !!"]})
    d = pd.concat([synthetic_deals(20), extra], ignore_index=True)
    m, meta = fit_markets(d)
    assert (m.set_index("deal_id").loc[[9001, 9002, 9003], "market_id"] == -1).all()
    assert any(x["market_id"] == -1 and x["size"] == 3 for x in meta["markets"])


@pytest.mark.parametrize("titles", [[], ["кислород"], ["a b", "кислород", "kislorod"], ["x"] * 5])
def test_tiny_input_does_not_crash(titles):
    d = pd.DataFrame({"deal_id": list(range(len(titles))), "title": titles})
    m, meta = fit_markets(d)
    assert len(m) == len(titles)
    contracts.validate(m, "markets")
    assert sum(x["size"] for x in meta["markets"]) == len(titles)


def test_keywords_never_empty_for_real_market():
    titles = ["IT-услуги"] * 5 + ["Топливо дизельное"] * 5 + ["Мебель офисная"] * 5
    m, meta = fit_markets(pd.DataFrame({"deal_id": range(15), "title": titles}))
    assert all(x["keywords"] for x in meta["markets"] if x["market_id"] != -1)


def test_normalize():
    assert normalize("Ta’mirlash  №5, КРОВЛИ!") == "tamirlash кровли"
    assert normalize(None) == ""


def test_cli_writes_files(tmp_path, monkeypatch):
    monkeypatch.setattr(contracts, "OUT", tmp_path)
    synthetic_deals().to_parquet(tmp_path / "deals.parquet", index=False)
    assert main(["--in", str(tmp_path / "deals.parquet"), "--sample", "200"]) == 0
    m = pd.read_parquet(tmp_path / "markets.parquet")
    contracts.validate(m, "markets")
    assert len(m) == 200
    meta = json.loads((tmp_path / "markets_meta.json").read_text(encoding="utf-8"))
    assert meta["k"] >= 2 and meta["markets"]


def test_cli_missing_input(tmp_path):
    assert main(["--in", str(tmp_path / "nope.parquet")]) == 1
