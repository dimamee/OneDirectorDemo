"""DealsList (публичный API etender) → data/out/deals.parquet: свежие сделки, не больше MAX_DEALS и не старше DAYS дней.
Описан в scraper/TECH.md. Запуск: python -m scraper.deals [--max N] [--selfcheck]. Кэш страниц — data/cache/deals/.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import pandas as pd
import requests

from contracts import CACHE, OUT, validate
from scraper.load_sql import map_raw

URL = "https://apietender.uzex.uz/api/common/DealsList"
UA = "OneDirector-research/0.1 (hackathon AI-10)"
PAGE = 200          # строк за запрос (проверено: работает)
STEP = PAGE - 1     # окна с нахлёстом в 1 строку: на стыках API теряет строку; дубли снимает drop_duplicates
MAX_DEALS = 10000   # потолок выгрузки
DAYS = 183          # ~6 месяцев от самой свежей сделки
PAUSE = 1.0         # не чаще 1 запроса в секунду (docs/scraping-policy.md §3)
CACHE_DIR = CACHE / "deals"


def fetch_page(start: int, session: requests.Session) -> list[dict]:
    """Страница из кэша или из API. 401/403/429 → остановка без повторов; сеть/5xx → до 3 повторов."""
    f = CACHE_DIR / f"{start:06d}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    if os.getenv("DEMO_MODE") == "1" or os.getenv("SCRAPER_ENABLED", "true").lower() == "false":
        raise RuntimeError(f"Нет страницы {f.name} в кэше, а сеть отключена (DEMO_MODE / SCRAPER_ENABLED)")
    body = {"From": start, "To": start + PAGE - 1, "currencyId": None, "System_Id": 0}
    for wait in (5, 15, 45, None):
        try:
            r = session.post(URL, json=body, timeout=(5, 30))
        except requests.RequestException as e:
            err = str(e)
        else:
            if r.status_code in (401, 403, 429):
                raise RuntimeError(f"HTTP {r.status_code}: площадка ограничила доступ — остановка, не обходим")
            if r.ok:
                rows = r.json()
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
                return rows
            err = f"HTTP {r.status_code}"
        if wait is None:
            raise RuntimeError(f"Страница {start}: {err}")
        time.sleep(wait)
    return []


def download(max_deals: int = MAX_DEALS) -> pd.DataFrame:
    s = requests.Session()
    s.headers["User-Agent"] = UA
    parts, start, cutoff = [], 1, None
    while start <= max_deals:
        cached = (CACHE_DIR / f"{start:06d}.json").exists()
        rows = fetch_page(start, s)
        if not rows:
            break
        df = pd.DataFrame(rows)
        parts.append(df)
        if cutoff is None:
            cutoff = pd.to_datetime(df["deal_date"]).max() - pd.Timedelta(days=DAYS)
        if pd.to_datetime(df["deal_date"]).min() < cutoff:
            break
        start += STEP
        if not cached:
            time.sleep(PAUSE)
    raw = pd.concat(parts, ignore_index=True).drop_duplicates("deal_id")
    raw = raw[pd.to_datetime(raw["deal_date"]) >= cutoff].head(max_deals)
    return map_raw(raw)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=MAX_DEALS)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        d = map_raw(pd.DataFrame(json.loads((CACHE_DIR / "000001.json").read_text(encoding="utf-8"))))
        validate(d, "deals")
        print("selfcheck ok:", len(d), "сделок из кэша")
        return
    df = download(a.max)
    validate(df, "deals")
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "deals.parquet", index=False)
    print(f"deals.parquet: {len(df)} сделок, {df['date'].min():%d.%m.%Y}–{df['date'].max():%d.%m.%Y}")
    print(f"заказчиков {df['customer_inn'].nunique()}, победителей {df['winner_inn'].nunique()}, "
          f"без победителя {df['winner_inn'].isna().sum()}, не в сумах {(df['currency'] != 'Сум').sum()}")


if __name__ == "__main__":
    sys.exit(main())
