"""Сборка кэша справок OUT/briefs/{group_id}.json для всех (или топ-N) групп из OUT/facts/*.json.
Описан в brief/TECH.md («Как запустить»). Запуск: python -m brief.build [--top 10] | --selfcheck
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

import contracts
from brief.api import _read, _valid, brief_path, make_brief, save_brief
from brief.check import is_safe, problems
from brief.template import SAMPLE_FACTS, load_refs


def _ordered_facts(top: int) -> list[Path]:
    """Файлы фактов по rank из groups.parquet (если есть), иначе по имени."""
    files = {p.stem: p for p in sorted((contracts.OUT / "facts").glob("*.json"))}
    order = list(files)
    gp = contracts.OUT / "groups.parquet"
    if gp.exists():
        try:
            g = pd.read_parquet(gp, columns=["group_id", "rank"]).sort_values("rank")
            ranked = [x for x in g["group_id"].astype(str) if x in files]
            order = ranked + [x for x in order if x not in set(ranked)]
        except Exception as e:
            print(f"brief.build: groups.parquet не прочитан ({e}) — порядок по имени")
    return [files[x] for x in (order[:top] if top > 0 else order)]


def _selfcheck() -> None:
    os.environ["DEMO_MODE"] = "1"
    refs = load_refs()
    b = make_brief(SAMPLE_FACTS)
    assert b["source"] == "template", b["source"]
    for lang in ("ru", "uz"):
        assert b[lang].endswith(refs["disclaimer"][lang]), lang
        assert not problems(b[lang], SAMPLE_FACTS, refs), problems(b[lang], SAMPLE_FACTS, refs)
    print("selfcheck ok: шаблон ru/uz на образце фактов, DEMO_MODE=1, is_safe ок\n")
    print("RU:", b["ru"], "\n\nUZ:", b["uz"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Кэш справок uz/ru")
    ap.add_argument("--top", type=int, default=0, help="только топ-N групп (0 — все)")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args(argv)
    if a.selfcheck:
        _selfcheck()
        return 0
    if not (contracts.OUT / "facts").is_dir():
        print(f"brief.build: нет папки {contracts.OUT / 'facts'} — сначала конвейер A (run_pipeline.py)")
        return 1
    files = _ordered_facts(a.top)
    if not files:
        print("brief.build: в facts/ нет файлов")
        return 1
    if os.getenv("LLM_API_KEY") and not os.getenv("LLM_MODEL"):
        print("  есть LLM_API_KEY, но пуст LLM_MODEL — LLM не вызывается, будет шаблон")
    refs = load_refs()
    count = {"llm": 0, "template": 0, "кэш llm": 0, "ошибка": 0}
    for p in files:
        facts = _read(p)
        if not facts:
            count["ошибка"] += 1
            print(f"  {p.name}: факты не прочитаны")
            continue
        old = _read(brief_path(p.stem))
        # готовую LLM-справку не тратим заново, если она всё ещё сходится с текущими фактами
        if _valid(old) and old.get("source") == "llm" and all(is_safe(old[x], facts, refs) for x in ("ru", "uz")):
            count["кэш llm"] += 1
            continue
        b = make_brief(facts)
        save_brief(p.stem, b)
        count[b["source"]] += 1
    print(f"brief.build: {len(files)} групп → " + ", ".join(f"{k}: {v}" for k, v in count.items()))
    if os.getenv("DEMO_MODE") != "1" and not os.getenv("LLM_API_KEY"):
        print("  нет LLM_API_KEY в .env — все справки шаблоном")
    return 0


if __name__ == "__main__":
    sys.exit(main())
