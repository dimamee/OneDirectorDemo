from pipeline.pairs import build_pairs
from pipeline.synth import build


def test_synth_pairs_end_to_end():
    t = build(42, n_bg_lots=1500)
    p = build_pairs(t["synth_deals"], t["synth_bids"], t["registry"].assign(confirmed=t["registry"]["confirmed"].astype(bool)))
    lab = t["synth_labels"].merge(p, on="pair_id")
    assert p["pair_id"].is_unique and (p["firm_a"] < p["firm_b"]).all()
    assert lab[lab["is_trap"]]["rule_score"].max() < 45                     # ловушки не в очереди
    assert lab[(lab["label"] == 1) & lab["has_registry_link"]]["rule_score"].mean() > 50
    assert (p[~p["pair_id"].isin(t["synth_labels"]["pair_id"])]["rule_score"] < 45).all()   # фон не в очереди
