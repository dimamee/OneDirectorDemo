"""Участники сделок (в т.ч. проигравшие) через GetCriteriaFiles → data/out/bids.parquet. Описан в scraper/TECH.md.
Запуск: python -m scraper.bids [--max N] [--compile]. Кэш: data/cache/bids/{deal_id}.json. ИНН в ответе нет — только названия.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time

import pandas as pd
import requests

from contracts import CACHE, OUT, validate
from scraper.deals import PAUSE, UA

URL = "https://apietender.uzex.uz/api/Common/GetCriteriaFiles/{trade_id}"
CACHE_DIR = CACHE / "bids"
MAX_DEFAULT = 3000   # сделок за запуск (~1 запрос/с → ~50 мин)


def norm(name: str) -> str:
    """Название фирмы для сопоставления: нижний регистр, без кавычек/знаков, одиночные пробелы."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", str(name).lower())).strip()


def parse(rows: list[dict]) -> list[str]:
    """Ответ GetCriteriaFiles → уникальные названия участников (по всем критериям)."""
    return sorted({b["provider_name"].strip() for r in rows for b in r.get("bids") or [] if b.get("provider_name")})


def fetch(deal_id: int, trade_id: int, s: requests.Session) -> list[str]:
    f = CACHE_DIR / f"{deal_id}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    if os.getenv("DEMO_MODE") == "1" or os.getenv("SCRAPER_ENABLED", "true").lower() == "false":
        raise RuntimeError("Нет в кэше, а сеть отключена (DEMO_MODE / SCRAPER_ENABLED)")
    for wait in (5, 15, 45, None):
        try:
            r = s.get(URL.format(trade_id=trade_id), timeout=(5, 30))
        except requests.RequestException as e:
            err = str(e)
        else:
            if r.status_code in (401, 403, 429):
                raise PermissionError(f"HTTP {r.status_code}: площадка ограничила доступ — остановка, не обходим")
            if r.ok:
                names = parse(r.json())
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
                return names
            err = f"HTTP {r.status_code}"
        if wait is None:
            raise RuntimeError(err)
        time.sleep(wait)
    return []


def compile_bids(deals: pd.DataFrame) -> pd.DataFrame:
    """Кэш → bids по контракту. ИНН берём у фирм, которые где-то в deals были победителями; иначе стабильный ключ nm:<hash названия>."""
    w = deals.dropna(subset=["winner_inn", "winner_name"])
    inn_of = dict(zip(w["winner_name"].map(norm), w["winner_inn"]))
    win_of = dict(zip(deals["deal_id"], deals["winner_name"].map(lambda x: norm(x) if isinstance(x, str) else "")))
    rows = []
    for f in CACHE_DIR.glob("*.json"):
        did = int(f.stem)
        for name in json.loads(f.read_text(encoding="utf-8")):
            n = norm(name)
            inn = inn_of.get(n)
            rows.append({"deal_id": did, "firm_inn": inn or "nm:" + hashlib.sha1(n.encode()).hexdigest()[:12],
                         "firm_name": name, "is_winner": n == win_of.get(did), "inn_known": inn is not None})
    df = pd.DataFrame(rows, columns=["deal_id", "firm_inn", "firm_name", "is_winner", "inn_known"])
    return df.drop_duplicates(["deal_id", "firm_inn"]).sort_values(["deal_id", "firm_inn"], ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_DEFAULT)
    ap.add_argument("--compile", action="store_true", help="только собрать bids.parquet из кэша")
    a = ap.parse_args()
    deals = pd.read_parquet(OUT / "deals.parquet")
    if not a.compile:
        todo = deals[deals["n_participants"] >= 2].sort_values("date", ascending=False).head(a.max)
        s = requests.Session()
        s.headers["User-Agent"] = UA
        errs = done = 0
        for i, (did, tid) in enumerate(zip(todo["deal_id"], todo["trade_id"]), 1):
            cached = (CACHE_DIR / f"{did}.json").exists()
            try:
                fetch(int(did), int(tid), s)
                errs, done = 0, done + 1
            except PermissionError as e:
                print(e); break
            except Exception as e:
                errs += 1
                print(f"ошибка deal {did}: {e}")
                if errs >= 20:
                    print("20 ошибок подряд — стоп"); break
            if i % 100 == 0:
                print(f"{i}/{len(todo)}", flush=True)
            if not cached:
                time.sleep(PAUSE)
    df = compile_bids(deals)
    validate(df, "bids")
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "bids.parquet", index=False)
    print(f"bids.parquet: {len(df)} строк, {df['deal_id'].nunique()} сделок, фирм {df['firm_inn'].nunique()}, "
          f"с известным ИНН {df['inn_known'].mean():.0%}, победителей отмечено {df['is_winner'].sum()}")


if __name__ == "__main__":
    sys.exit(main())
