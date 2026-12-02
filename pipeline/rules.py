"""Правила баллов пары по scoring-rulebook §3–§4: «Люди» (реестр) + «История» (поведение), цена баллов не даёт.
Вход — признаки пары (features.py) и реестр; выход — people/history/rule_score, band, коды сигналов. Описан в pipeline/TECH.md (rules).
"""
from __future__ import annotations

import pandas as pd

from contracts import band_of

REG_COLS = ["firm_inn", "person_id", "role", "address", "date_from", "date_to", "confirmed"]


def people(pair: tuple[str, str], reg: pd.DataFrame | None, f: dict) -> tuple[int, list[str]]:
    """P1 40 / P1′ 20 / P3 10 (адрес у ≤ 5 фирм) / P2 +10 к P1 (в лоте только эти двое). Максимум 50."""
    if reg is None or reg.empty:
        return 0, []
    a, b = (reg[reg["firm_inn"] == x] for x in pair)
    code, base = None, 0
    pa = a[a["person_id"].fillna("") != ""]
    pb = b[b["person_id"].fillna("") != ""]
    common = pa.merge(pb, on="person_id")
    if len(common):
        if common[["confirmed_x", "confirmed_y"]].all(axis=None):
            code, base = "P1", 40
        else:
            code, base = "P1p", 20
    elif base == 0 and len(a) and len(b):
        addr = set(a["address"].dropna()) & set(b["address"].dropna())
        addr = {x for x in addr if x and reg[reg["address"] == x]["firm_inn"].nunique() <= 5}
        if addr:
            code, base = "P3", 10
    if code is None:
        return 0, []
    codes = [code]
    if code == "P1" and f.get("n_pair_only_lots", 0) > 0:
        base += 10
        codes.append("P2")
    return min(base, 50), codes


def history(f: dict) -> tuple[int, list[str]]:
    """H1 15 / H2 25 / H3 25, максимум семейства + 10 за каждый следующий; не больше 50."""
    n = f["n_eff"]
    sig: list[tuple[str, int]] = []
    if n >= 5 and f["lift"] >= 3:
        sig.append(("H1", 15))
    wa, wb = f["wins_a"], f["wins_b"]
    n_ep = f["n_episodes"]
    if n >= 5 and n_ep:
        win, lose = (wa, wb) if wa >= wb else (wb, wa)
        share_lose = f["share_b_with_a"] if wa >= wb else f["share_a_with_b"]   # доля участий проигравшего — вместе с победителем
        if lose == 0 and win / n_ep >= 0.8 and share_lose >= 0.5:
            sig.append(("H2", 25))
        m = wa + wb
        if m >= 5 and 0.3 <= wa / m <= 0.7 and f["n_switches"] > 1.25 * f["switch_expected"]:
            sig.append(("H3", 25))
    if not sig:
        return 0, []
    sig.sort(key=lambda t: -t[1])
    return min(50, sig[0][1] + 10 * (len(sig) - 1)), [c for c, _ in sig]


def score(pair: tuple[str, str], f: dict, reg: pd.DataFrame | None = None) -> dict:
    ps, pc = people(pair, reg, f)
    hs, hc = history(f)
    # Два разных поведенческих признака (H1 + H2/H3) при ≥ 10 эпизодов → полоса «Требует проверки» без реестра (§4.1, случай 12).
    # Для одной пары H2 и H3 несовместимы (проигравший ни разу не выигрывает / у каждого 30–70 %), поэтому сумма 25+10 дала бы 35;
    # пол 45 введён здесь осознанно (порог 10, а не 8, чтобы случай 1а — 8 эпизодов — остался 35).
    two_behav = len(set(hc)) >= 2 and bool({"H2", "H3"} & set(hc)) and f["n_episodes"] >= 10
    if two_behav:
        hs = max(hs, 45)
    s = ps + hs
    if s >= 45 and not ((ps and hs) or ps >= 40 or two_behav):
        s = 44
    if s >= 70 and not (ps and hs):
        s = 69
    fam = "+".join(x for x, v in (("Люди", ps), ("История", hs)) if v)
    return {"people_score": float(ps), "history_score": float(hs), "rule_score": int(s), "band": band_of(int(s)),
            "signals": ",".join(pc + hc), "families": fam}
