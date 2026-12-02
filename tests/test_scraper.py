from contracts import validate
from scraper.load_sql import load


def test_load_sql():
    df = load()
    assert len(df) == 1000 and df["deal_id"].is_unique
    assert df["customer_inn"].map(lambda x: isinstance(x, str)).all()
    assert df["winner_inn"].dropna().map(lambda x: isinstance(x, str)).all()
    assert df["winner_inn"].isna().sum() == 35
    validate(df, "deals")
