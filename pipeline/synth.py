"""Синтетика: фон + вживлённые группы шести типов и ловушки (scoring-rulebook §5) → data/out/synth_*.parquet, registry.csv.
Метки — synth_labels.parquet (отдельно от данных). Описан в pipeline/TECH.md (раздел synth). Запуск: python -m pipeline.synth [--seed 42] [--selfcheck]
"""
from __future__ import annotations

import argparse
import itertools

import numpy as np
import pandas as pd

from contracts import OUT, validate

START, END = pd.Timestamp("2026-06-03"), pd.Timestamp("2026-12-02")
POSITIVE = ["cover", "rotation", "market_split", "only_own", "perma_loser", "mixed"]
CATS = ["Строительные работы", "Медицинское оборудование", "Продукты питания", "Канцтовары", "IT-услуги",
        "Автозапчасти", "Топливо", "Мебель", "Лекарства", "Уборка", "Охрана", "Печать"]
TRAPS = ["newcomers", "narrow_market", "capacity", "broker", "holding", "namesakes", "series"]


class Gen:
    def __init__(self, seed: int):
        self.rng = np.random.default_rng(seed)
        self.deals: list[dict] = []
        self.bids: list[dict] = []
        self.reg: list[dict] = []
        self.groups: list[tuple[str, str, list[str]]] = []  # (synth_type, key, firms)
        self.nf = self.nc = self.nd = self.rr = 0

    def firm(self) -> str:
        self.nf += 1
        return f"S{self.nf:08d}"

    def firms(self, n: int) -> list[str]:
        return [self.firm() for _ in range(n)]

    def customer(self) -> str:
        self.nc += 1
        return f"SC{self.nc:07d}"

    def date(self, i: int = 0, n: int = 1) -> pd.Timestamp:
        """i-я из n дат, равномерно по периоду, с шумом по дням и часам."""
        span = (END - START).days
        d = START + pd.Timedelta(days=int(span * (i + self.rng.random()) / n), hours=int(self.rng.integers(8, 18)))
        return min(d, END)

    def lot(self, cust: str, date: pd.Timestamp, parts: list[str], winner: str, title: str) -> None:
        self.nd += 1
        did = 9_000_000 + self.nd
        start = float(self.rng.integers(50, 2000)) * 1e6
        self.deals.append({"deal_id": did, "lot_url": f"https://example.invalid/synth/{did}", "customer_inn": cust,
                           "customer_name": f"Заказчик {cust}", "title": title, "date": date, "start_price": start,
                           "contract_sum": round(start * float(self.rng.uniform(0.9, 1.0)), 2),
                           "winner_inn": winner, "n_participants": len(parts)})
        for f in parts:
            self.bids.append({"deal_id": did, "firm_inn": f, "firm_name": f"Фирма {f}", "is_winner": f == winner})

    def background(self, n_customers: int = 60, n_lots: int = 3000) -> None:
        pools = {self.customer(): self.firms(int(self.rng.integers(8, 16))) for _ in range(n_customers)}
        # фирмы делят несколько заказчиков — иначе у фона не будет повторных встреч
        allf = [f for p in pools.values() for f in p]
        for c, p in pools.items():
            p += list(self.rng.choice(allf, size=3, replace=False))
        self.pools, self.cats = pools, {c: CATS[i % len(CATS)] for i, c in enumerate(pools)}
        cs = list(pools)
        for i in range(n_lots):
            c = cs[int(self.rng.integers(len(cs)))]
            parts = list(self.rng.choice(list(dict.fromkeys(pools[c])), size=int(self.rng.integers(2, 6)), replace=False))
            self.lot(c, self.date(i, n_lots), parts, parts[int(self.rng.integers(len(parts)))], self.cats[c])

    def outsider(self, parts: list[str], p: float) -> list[str]:
        if self.rng.random() < p:
            c = list(self.pools)[int(self.rng.integers(len(self.pools)))]
            parts = parts + [str(self.rng.choice(self.pools[c]))]
        return list(dict.fromkeys(parts))

    def bg_lot_with(self, f: str, win: str | None = None) -> None:
        """Фирма f участвует в обычном фоновом лоте (выигрывает чужой или win)."""
        c = list(self.pools)[int(self.rng.integers(len(self.pools)))]
        others = [x for x in self.pools[c] if x != f]
        w = win or str(self.rng.choice(others))
        self.lot(c, self.date(int(self.rng.integers(0, 40)), 40), list(dict.fromkeys([f, w, str(self.rng.choice(others))])), w, self.cats[c])

    # ---- положительные группы
    def positive(self, typ: str, k: int) -> None:
        r, key = self.rng, f"{typ}_{k}"
        n = {"cover": 3, "rotation": 4, "market_split": 3, "only_own": 2, "perma_loser": 2, "mixed": 4}[typ]
        fs = self.firms(n)
        cs_all = list(self.pools)
        self.rr += 1
        c = cs_all[(self.rr * 7) % len(cs_all)]
        title = self.cats[c]
        if typ == "cover":
            m = int(r.integers(10, 15))
            for i in range(m):
                self.lot(c, self.date(i, m), self.outsider(fs, 0.2), fs[0] if r.random() < 0.9 else fs[1], title)
        elif typ == "rotation":
            m = int(r.integers(10, 16))
            for i in range(m):
                parts = [f for f in fs if f == fs[i % n] or r.random() > 0.15]
                self.lot(c, self.date(i, m), self.outsider(parts, 0.15), fs[i % n], title)
        elif typ == "market_split":
            cs = [c, cs_all[(self.rr * 7 + 1) % len(cs_all)], cs_all[(self.rr * 7 + 2) % len(cs_all)]]
            for j, cu in enumerate(cs):
                for i in range(4):
                    self.lot(cu, self.date(i * 3 + j, 12), self.outsider(fs, 0.1), fs[j], title)
        elif typ == "only_own":
            m = int(r.integers(7, 11))
            for i in range(m):
                self.lot(c, self.date(i, m), list(fs), fs[0] if r.random() < 0.6 else fs[1], title)
        elif typ == "perma_loser":
            m = int(r.integers(9, 13))
            for i in range(m):
                extra = [str(x) for x in r.choice(self.pools[list(self.pools)[k % len(self.pools)]], size=int(r.integers(1, 3)), replace=False)]
                self.lot(c, self.date(i, m), list(dict.fromkeys(fs + extra)), fs[0], title)
        else:  # mixed: ротация первых трёх + вечный проигравший D
            for i in range(6):
                self.lot(c, self.date(i, 12), self.outsider(fs[:3], 0.3), fs[i % 3], title)
            for i in range(6):
                if r.random() > 0.15:
                    self.lot(c, self.date(6 + i, 12), self.outsider([fs[0], fs[3]], 0.3), fs[0], title)
        self.groups.append((typ, key, fs))
        if k % 2 == 0:  # у половины групп реестр показывает общего учредителя у двух фирм
            self.link(fs[0], fs[1], key)

    def link(self, a: str, b: str, key: str, confirmed: bool = True) -> None:
        addr = f"г. Ташкент, ул. {key}, 1"
        for f in (a, b):
            self.reg.append({"firm_inn": f, "person_id": f"P_{key}", "role": "founder", "address": addr,
                             "date_from": "2020-01-01", "date_to": "", "confirmed": confirmed})

    # ---- ловушки (метка 0)
    def trap(self, typ: str, k: int) -> None:
        r, key = self.rng, f"{typ}_{k}"
        title, c = CATS[(k + 3) % len(CATS)], self.customer()
        if typ == "newcomers":
            fs = self.firms(4)
            for f in fs:
                for _ in range(8):
                    self.bg_lot_with(f)
            for i in range(2):
                w = str(r.choice(self.pools[list(self.pools)[0]]))
                self.lot(c, self.date(i, 2), list(fs[:3]) + [w], w, title)
        elif typ == "narrow_market":
            fs = self.firms(3)
            for i in range(14):
                self.lot(c, self.date(i, 14), list(fs), fs[int(r.integers(3))], title)
        elif typ == "capacity":
            fs = self.firms(2)
            cs = [c] + [self.customer() for _ in range(3)]
            for i in range(10):
                self.lot(cs[i % 4], self.date(i, 10), list(fs), fs[i % 2], "Строительные работы")
        elif typ == "broker":
            fs = self.firms(30)
            for f in fs:
                self.reg.append({"firm_inn": f, "person_id": "", "role": "address", "address": f"БЦ «Плаза», офис {key}",
                                 "date_from": "2020-01-01", "date_to": "", "confirmed": True})
                for _ in range(3):
                    self.bg_lot_with(f)
        elif typ == "holding":
            fs = self.firms(2)
            self.link(fs[0], fs[1], key)
            for f in fs:
                for _ in range(6):
                    self.bg_lot_with(f)
        elif typ == "namesakes":
            fs = self.firms(2)
            self.link(fs[0], fs[1], key, confirmed=False)  # совпадение только по ФИО → P1'
            for i in range(5):   # встречаются в обычных лотах, победитель случайный — поведения нет
                pc = list(self.pools)[(k * 5 + i) % len(self.pools)]
                parts = list(dict.fromkeys(list(fs) + [str(x) for x in r.choice(self.pools[pc], size=2, replace=False)]))
                self.lot(pc, self.date(i, 5), parts, parts[int(r.integers(len(parts)))], self.cats[pc])
        elif typ == "series":
            fs = self.firms(3)
            d = self.date(int(r.integers(0, 20)), 20)
            for _ in range(5):
                self.lot(c, d, list(fs), fs[0], title)
        self.groups.append((typ, key, fs))


def build(seed: int = 42, n_each: int = 3, n_bg_lots: int = 3000) -> dict[str, pd.DataFrame]:
    g = Gen(seed)
    g.background(n_lots=n_bg_lots)
    for typ in POSITIVE:
        for k in range(n_each):
            g.positive(typ, k)
    for typ in TRAPS:
        for k in range(1 if typ == "broker" else n_each):
            g.trap(typ, k)
    deals = pd.DataFrame(g.deals).sort_values("date", ignore_index=True)
    deals["date"] = pd.to_datetime(deals["date"])
    bids = pd.DataFrame(g.bids)
    reg = pd.DataFrame(g.reg)
    # метки: пары внутри группы, которые реально встречались в одном лоте
    meet = bids.merge(bids, on="deal_id")
    meet = meet[meet["firm_inn_x"] < meet["firm_inn_y"]].groupby(["firm_inn_x", "firm_inn_y"]).size()
    linked = set()
    if len(reg):
        for _, grp in reg[reg["person_id"] != ""].groupby("person_id")["firm_inn"]:
            linked |= {"|".join(sorted(p)) for p in itertools.combinations(grp, 2)}
    rows = []
    for typ, key, fs in g.groups:
        for a, b in itertools.combinations(sorted(fs), 2):
            if (a, b) in meet.index:
                pid = f"{a}|{b}"
                rows.append({"pair_id": pid, "synth_type": typ, "group_key": key, "label": int(typ in POSITIVE),
                             "is_trap": typ in TRAPS, "has_registry_link": pid in linked, "n_joint": int(meet[(a, b)])})
    labels = pd.DataFrame(rows).drop_duplicates("pair_id")
    return {"synth_deals": deals, "synth_bids": bids, "synth_labels": labels, "registry": reg}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    t = build(a.seed)
    validate(t["synth_deals"], "deals")
    validate(t["synth_bids"], "bids")
    lab = t["synth_labels"]
    assert t["synth_deals"]["deal_id"].is_unique
    assert t["synth_bids"].groupby("deal_id")["is_winner"].sum().eq(1).all()
    assert set(lab["synth_type"]) >= set(POSITIVE) | {"narrow_market", "series", "namesakes", "capacity", "newcomers"}
    s = f"{len(t['synth_deals'])} лотов, {t['synth_bids']['firm_inn'].nunique()} фирм, пар с метками: +{(lab.label == 1).sum()} / ловушек {(lab.is_trap).sum()}"
    if a.selfcheck:
        print("selfcheck ok:", s)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for n in ("synth_deals", "synth_bids", "synth_labels"):
        t[n].to_parquet(OUT / f"{n}.parquet", index=False)
    t["registry"].to_csv(OUT / "registry.csv", index=False)
    print(s)


if __name__ == "__main__":
    main()
