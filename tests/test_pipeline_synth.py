from contracts import validate
from pipeline.synth import POSITIVE, build


def test_synth_valid_and_deterministic():
    a, b = build(42, n_bg_lots=300), build(42, n_bg_lots=300)
    validate(a["synth_deals"], "deals")
    validate(a["synth_bids"], "bids")
    assert a["synth_deals"].equals(b["synth_deals"])
    assert a["synth_bids"].groupby("deal_id")["is_winner"].sum().eq(1).all()


def test_synth_labels():
    lab = build(42, n_bg_lots=300)["synth_labels"]
    assert set(POSITIVE) <= set(lab["synth_type"])
    assert (lab[lab["synth_type"].isin(POSITIVE)]["label"] == 1).all()
    assert (lab[lab["is_trap"]]["label"] == 0).all()
    assert lab["pair_id"].is_unique and lab["pair_id"].map(lambda p: p.split("|") == sorted(p.split("|"))).all()
