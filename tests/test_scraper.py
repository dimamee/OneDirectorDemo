from contracts import validate
from scraper.load_sql import load


def test_load_sql():
    df = load()
    assert len(df) == 1000 and df["deal_id"].is_unique
    assert df["customer_inn"].map(lambda x: isinstance(x, str)).all()
    assert df["winner_inn"].dropna().map(lambda x: isinstance(x, str)).all()
    assert df["winner_inn"].isna().sum() == 35
    validate(df, "deals")


def test_parse_criteria_and_norm():
    import json
    from contracts import FIXTURES
    from scraper.bids import norm, parse
    rows = json.loads((FIXTURES / "scraper" / "criteria_524207.json").read_text(encoding="utf-8"))
    names = parse(rows)
    assert len(names) == 4 and len(set(names)) == 4
    assert norm('"A-B"  MCHJ') == "a b mchj"


def test_pagination_constants():
    from scraper.deals import PAGE, STEP
    assert STEP == PAGE - 1  # нахлёст в 1 строку: API теряет строку на стыке окон
