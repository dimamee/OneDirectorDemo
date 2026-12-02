"""Защита от выдумок LLM: числа только из фактов/норм, нет запрещённых слов, нет ИНН, разумная длина.
Описан в brief/TECH.md (check).
"""
from __future__ import annotations

import math
import numbers
import re

MAX_LEN = 1500
# Число в тексте: «9», «0,8», «1 234 567 890», «78 %». Не цифры внутри кодов (H2, G01, M1).
_NUM = re.compile(r"(?<![\w.,])(\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[.,](\d+))?(?!\w)")
_ANY_NUM = re.compile(r"\d+(?:[.,]\d+)?")      # числа внутри строк фактов («9 из 9», «G01»)
_INN = re.compile(r"\d{9,}")                   # 9+ цифр подряд — ИНН (ПИНФЛ — 14)
# ЗРУ-1115 и CLAUDE.md §5. «qonunbuzarlik» (нарушение) — в плашке, разрешено; «qonunbuzar» (нарушитель) — нет.
FORBIDDEN = re.compile(
    r"картел|сговор\s+установлен|нарушител|штраф|kartel|jarima|жарима|"
    r"qonunbuzar(?!lik)|қонунбузар(?!лик)|конунбузар(?!лик)",
    re.IGNORECASE)


def _to_float(s: str) -> float:
    return float(re.sub(r"[ \u00a0\u202f]", "", s).replace(",", "."))


def numbers_in(text: str) -> list[float]:
    return [_to_float(m.group(1) + (f".{m.group(2)}" if m.group(2) else "")) for m in _NUM.finditer(text)]


def _variants(x: float) -> set[float]:
    """Допустимые записи числа: само, округления, доля → проценты (0,78 → 78 %)."""
    out = {x, float(round(x)), round(x, 1), round(x, 2)}
    if 0 < abs(x) <= 1:
        out |= {round(x * 100), round(x * 100, 1)}
    return {round(float(v), 4) for v in out}


def allowed_numbers(*sources: object) -> set[float]:
    """Все числа из фактов и норм (рекурсивно), включая цифры в строках и длины списков."""
    out: set[float] = set()

    def walk(o: object) -> None:
        if isinstance(o, bool) or o is None:
            return
        if isinstance(o, numbers.Real):
            if math.isfinite(o):
                out.update(_variants(float(o)))
        elif isinstance(o, str):
            for m in _ANY_NUM.findall(o):
                out.update(_variants(_to_float(m)))
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, (list, tuple)):
            out.add(float(len(o)))
            for v in o:
                walk(v)

    for s in sources:
        walk(s)
    return out


def refs_for(facts: dict, refs: dict) -> list:
    """Нормы только по сработавшим признакам + плашка."""
    codes = {str(s.get("code")) for s in (facts.get("signals") or []) if isinstance(s, dict)}
    return [refs[c] for c in sorted(codes) if c in refs] + [refs.get("disclaimer", {})]


def problems(text: str, facts: dict, refs: dict) -> list[str]:
    """Список причин, почему текст нельзя показывать (пусто — можно)."""
    if not isinstance(text, str) or not text.strip():
        return ["пустой текст"]
    out = []
    if len(text) > MAX_LEN:
        out.append(f"длиннее {MAX_LEN} символов")
    if m := FORBIDDEN.search(text):
        out.append(f"запрещённое слово «{m.group(0)}»")
    if _INN.search(text):
        out.append("9+ цифр подряд (похоже на ИНН)")
    ok = allowed_numbers(facts, refs_for(facts if isinstance(facts, dict) else {}, refs))
    bad = [n for n in numbers_in(text) if round(n, 4) not in ok]
    if bad:
        out.append(f"числа не из фактов: {bad[:5]}")
    return out


def is_safe(text: str, facts: dict, refs: dict) -> bool:
    return not problems(text, facts, refs)
