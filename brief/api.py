"""API справки для интерфейса: get_brief(group_id, facts) — кэш → LLM (если не DEMO_MODE) → шаблон.
Никогда не кидает исключение наружу. Описан в brief/TECH.md (api).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import contracts
from brief import llm
from brief.check import problems
from brief.template import load_refs, render

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
LANGS = ("ru", "uz")


def brief_path(group_id: str) -> Path:
    return contracts.OUT / "briefs" / f"{group_id}.json"


def _read(path: Path) -> dict | None:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _valid(b: object) -> bool:
    return isinstance(b, dict) and all(isinstance(b.get(k), str) and b[k] for k in ("ru", "uz", "source"))


def fingerprint(facts: dict) -> str:
    """Отпечаток фактов: после перезапуска конвейера G01 может быть уже другой группой."""
    raw = json.dumps(facts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def is_fresh(cached: object, facts: object) -> bool:
    """Кэш годен: справка целая и (фактов нет — сверять не с чем, или отпечаток совпадает)."""
    if not _valid(cached):
        return False
    return not isinstance(facts, dict) or not facts or cached.get("facts_hash") == fingerprint(facts)


def _one(facts: dict, lang: str, refs: dict) -> tuple[str, str]:
    """(текст, источник) для одного языка: LLM, прошедший is_safe, иначе шаблон."""
    if os.getenv("DEMO_MODE") != "1":
        text = llm.generate(facts, lang)
        if text:
            disc = refs["disclaimer"][lang]
            if disc not in text:
                text = f"{text.rstrip()} {disc}"
            bad = problems(text, facts, refs)
            if not bad:
                return text, "llm"
            print(f"brief: LLM-текст ({lang}) отклонён: {'; '.join(bad)}", file=sys.stderr)
    return render(facts, lang), "template"


def make_brief(facts: dict) -> dict:
    """Справка без кэша: {"ru","uz","source","source_ru","source_uz"}; source="llm" только если оба языка от LLM."""
    refs = load_refs()
    out: dict = {}
    for lang in LANGS:
        out[lang], out[f"source_{lang}"] = _one(facts, lang, refs)
    out["source"] = "llm" if all(out[f"source_{lang}"] == "llm" for lang in LANGS) else "template"
    out["facts_hash"] = fingerprint(facts)
    return out


def save_brief(group_id: str, brief: dict) -> None:
    p = brief_path(group_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(brief, ensure_ascii=False, indent=1), encoding="utf-8")


def get_brief(group_id: str, facts: dict | None = None) -> dict | None:
    """{"ru","uz","source"} из кэша или по фактам (переданным или OUT/facts/{group_id}.json); иначе None.
    Кэш отдаётся, только если он собран по тем же фактам (facts_hash).
    """
    try:
        group_id = str(group_id)
        if not _ID.fullmatch(group_id):
            return None
        cached = _read(brief_path(group_id))
        if facts is None:
            facts = _read(contracts.OUT / "facts" / f"{group_id}.json")
        if is_fresh(cached, facts):
            return cached
        if not isinstance(facts, dict) or not facts:
            return None
        brief = make_brief(facts)
        try:
            save_brief(group_id, brief)
        except Exception as e:  # нет прав на запись — справку всё равно отдаём
            print(f"brief: кэш не записан ({e})", file=sys.stderr)
        return brief
    except Exception as e:
        print(f"brief: ошибка get_brief({group_id!r}): {e}", file=sys.stderr)
        return None
