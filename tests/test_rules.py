"""Сценарии scoring-rulebook §5 и mvp-build-plan §6 на уровне правил (признаки пары → балл и полоса)."""
import pandas as pd

from pipeline.rules import score

BASE = dict(n_episodes=8, n_eff=8.0, share_a_with_b=0.2, share_b_with_a=0.2, lift=1.0, wins_a=0, wins_b=0,
            n_switches=0, switch_expected=0.0, n_pair_only_lots=0)
PAIR = ("A", "B")


def f(**kw):
    return {**BASE, **kw}


def reg(rows):
    return pd.DataFrame(rows, columns=["firm_inn", "person_id", "role", "address", "date_from", "date_to", "confirmed"])


def founder(conf=True):
    return reg([("A", "P1", "founder", "x", "", "", conf), ("B", "P1", "founder", "y", "", "", conf)])


def test_1_newcomers_lose_to_different_winners():
    assert score(PAIR, f())["rule_score"] == 0


def test_1a_always_lose_to_x():
    r = score(PAIR, f(lift=3.5, wins_a=8, share_b_with_a=0.6))        # H2 25 + H1 15 → 25 + 10
    assert (r["rule_score"], r["band"]) == (35, "Наблюдение")


def test_1b_plus_common_founder():
    r = score(PAIR, f(lift=3.5, wins_a=8, share_b_with_a=0.6), founder())
    assert (r["people_score"], r["history_score"], r["rule_score"], r["band"]) == (40, 35, 75, "Приоритетная проверка")


def test_2_narrow_market():
    r = score(PAIR, f(n_episodes=14, n_eff=14.0, wins_a=5, wins_b=5, n_switches=4, switch_expected=4.4))
    assert r["rule_score"] < 45


def test_3_broker_address_shared_by_30():
    rows = [(f"F{i}", "", "address", "БЦ", "", "", True) for i in range(30)] + [("A", "", "address", "БЦ", "", "", True)]
    assert score(PAIR, f(), reg(rows))["people_score"] == 0


def test_3b_address_few_firms_gives_p3():
    r = score(PAIR, f(), reg([("A", "", "address", "ул. 1", "", "", True), ("B", "", "address", "ул. 1", "", "", True)]))
    assert (r["people_score"], r["band"]) == (10.0, "Фон")


def test_4a_parent_child_in_one_lot():
    r = score(PAIR, f(n_episodes=1, n_eff=1.0, n_pair_only_lots=1), founder())    # P1 40 + P2 10
    assert (r["rule_score"], r["band"], r["signals"]) == (50, "Требует проверки", "P1,P2")


def test_5_namesakes():
    r = score(PAIR, f(), founder(conf=False))
    assert (r["rule_score"], r["band"], r["signals"]) == (20, "Фон", "P1p")


def test_9_capacity_rotation():
    r = score(PAIR, f(n_episodes=10, n_eff=10.0, wins_a=5, wins_b=5, n_switches=9, switch_expected=4.5))
    assert (r["rule_score"], r["band"], r["signals"]) == (25, "Наблюдение", "H3")


def test_10_weak_honest_competitor():
    r = score(PAIR, f(wins_a=8, share_b_with_a=0.2))                  # проигрывает сильному, но участвует везде
    assert r["rule_score"] == 0


def test_11_classic_cartel_with_registry():
    r = score(PAIR, f(n_episodes=10, n_eff=10.0, lift=5.0, wins_a=10, share_b_with_a=0.9), founder())
    assert r["rule_score"] >= 70 and r["band"] == "Приоритетная проверка"


def test_12_behavioral_only_10_episodes():
    r = score(PAIR, f(n_episodes=10, n_eff=10.0, lift=5.0, wins_a=10, share_b_with_a=0.9))
    assert (r["rule_score"], r["band"]) == (45, "Требует проверки")


def test_decay_old_episodes_do_not_count():
    assert score(PAIR, f(n_eff=3.0, lift=5.0, wins_a=8, share_b_with_a=0.9))["rule_score"] == 0   # n_eff < 5


def test_price_never_scores():
    assert "price" not in str(sorted(f().keys())) and score(PAIR, {**f(), "price_discount": 0.99})["rule_score"] == 0
