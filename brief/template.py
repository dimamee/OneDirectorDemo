"""Шаблон справки uz/ru из фактов группы без LLM: что найдено → норма → объяснения → плашка.
Работает всегда; отсутствующее поле — пропуск предложения. Описан в brief/TECH.md (template).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

REFS_PATH = Path(__file__).with_name("legal_refs.json")
MAX_SIGNALS = 3

# Образец фактов из CLAUDE.md §6 — для --selfcheck и тестов.
SAMPLE_FACTS: dict = {
    "group_id": "G01", "firms": ["Фирма A", "Фирма B", "Фирма C"],
    "band": "Требует проверки", "rule_score": 62, "model_score": 0.81,
    "n_episodes": 9, "period_months": 14, "sum_at_risk_uzs": 1234567890,
    "market": {"keywords": ["kislorod", "gaz", "medical"], "n_active_suppliers": 3},
    "signals": [{"code": "H2", "text_ru": "Фирма B проиграла Фирме A в 9 из 9 эпизодов", "numbers": [9, 9]},
                {"code": "H1", "text_ru": "78 % участий Фирмы B — вместе с Фирмой A", "numbers": [78]}],
    "shap_top3": [{"feature": "share_b_with_a", "text_ru": "доля участий B вместе с A", "value": 0.78, "effect": "+"}],
    "legal_explanations": ["узкий рынок", "загрузка мощностей", "субподряд"],
    "discount_context": {"pair_avg_pct": 0.8, "customer_avg_pct": 3.1},
}

BAND_UZ = {"Приоритетная проверка": "Ustuvor tekshiruv", "Требует проверки": "Tekshirish talab etiladi",
           "Наблюдение": "Kuzatuv", "Фон": "Fon", "Нет признаков": "Belgilar yo'q"}
EXPL_UZ = {"узкий рынок": "tor bozor", "загрузка мощностей": "quvvatlar bandligi", "субподряд": "subpudrat",
           "брокер": "broker", "новичок": "yangi ishtirokchi", "холдинг": "xolding",
           "консорциум": "konsorsium", "сезонность": "mavsumiylik"}


@lru_cache(maxsize=1)
def load_refs() -> dict:
    return json.loads(REFS_PATH.read_text(encoding="utf-8"))


def num(x: object) -> str:
    """9 → «9»; 1234567890 → «1 234 567 890» (без 9 цифр подряд); 0.81 → «0,81»."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return str(x)
    if isinstance(x, float) and not x.is_integer():
        return f"{round(x, 2)}".replace(".", ",")
    return f"{int(x):,}".replace(",", " ")


def norm_text(ref: dict, lang: str) -> str:
    """«ЗРУ-850, ст. 19 ч. 2; ЗРУ-850, ст. 29» / «O'RQ-850, 19-modda 2-qismi»; '' если нормы нет."""
    out = []
    for r in [ref, *ref.get("also", [])]:
        if not r.get("law") or not r.get("article"):
            continue
        if lang == "uz":
            part = f" {r['part']}-qismi" if r.get("part") else ""
            out.append(f"{r.get('law_uz') or r['law']}, {r['article']}-modda{part}")
        else:
            part = f" ч. {r['part']}" if r.get("part") else ""
            out.append(f"{r['law']}, ст. {r['article']}{part}")
    return "; ".join(out)


def _uz(s: str) -> str:
    return s.replace("Фирма", "Firma")


def _head(f: dict, lang: str) -> str:
    firms = [str(x) for x in f.get("firms") or []]
    who = ", ".join(_uz(x) for x in firms) if lang == "uz" else ", ".join(firms)
    gid = str(f.get("group_id") or "")
    meta = []
    if f.get("band"):
        meta.append(f"«{BAND_UZ.get(f['band'], f['band'])}» toifasi" if lang == "uz" else f"полоса «{f['band']}»")
    if f.get("rule_score") is not None:
        meta.append(f"{'qoidalar balli' if lang == 'uz' else 'балл правил'} {num(f['rule_score'])}")
    if f.get("model_score") is not None:
        meta.append(f"{'model bahosi' if lang == 'uz' else 'оценка модели'} {num(f['model_score'])}")
    facts = []
    if lang == "uz":
        if f.get("n_episodes") is not None:
            per = f"{num(f['period_months'])} oy davomida " if f.get("period_months") else ""
            facts.append(f"{per}{num(f['n_episodes'])} ta umumiy epizod")
        if f.get("sum_at_risk_uzs"):
            facts.append(f"lotlar summasi {num(round(float(f['sum_at_risk_uzs'])))} so'm")
        s = f"Guruh {gid}" + (f": {who}" if who else "")
    else:
        if f.get("n_episodes") is not None:
            per = f" за {num(f['period_months'])} мес." if f.get("period_months") else ""
            facts.append(f"{num(f['n_episodes'])} общих эпизодов{per}")
        if f.get("sum_at_risk_uzs"):
            facts.append(f"сумма лотов {num(round(float(f['sum_at_risk_uzs'])))} сум")
        s = f"Группа {gid}" + (f": {who}" if who else "")
    if meta:
        s += f" ({', '.join(meta)})"
    if facts:
        s += " — " + ", ".join(facts)
    return s.strip() + "."


def _market(f: dict, lang: str) -> str:
    m = f.get("market") or {}
    if not isinstance(m, dict):
        return ""
    kw = ", ".join(str(k) for k in (m.get("keywords") or []))
    n = m.get("n_active_suppliers")
    if not kw and n is None:
        return ""
    if lang == "uz":
        return (f"Bozor (M1): {kw}" if kw else "Bozor") + (f"; faol yetkazib beruvchilar — {num(n)} ta" if n is not None else "") + "."
    return (f"Рынок (M1): {kw}" if kw else "Рынок") + (f"; активных поставщиков — {num(n)}" if n is not None else "") + "."


def _signal(s: dict, refs: dict, lang: str) -> str:
    code = str(s.get("code") or "")
    ref = refs.get(code) if code in refs and code != "disclaimer" else None
    norm = norm_text(ref, lang) if ref else ""
    if lang == "uz":
        title = ref["title_uz"] if ref else ""
        out = f"{code} belgisi" + (f": {title}" if title else " aniqlandi")
        return out + (f"; tekshirish uchun norma: {norm}" if norm else "") + "."
    text = str(s.get("text_ru") or "").rstrip(".")
    title = ref["title_ru"] if ref else ""
    out = f"Признак {code}" + (f" — {title}" if title else "") + (f": {text}" if text else "")
    return out + (f"; норма для проверки: {norm}" if norm else "") + "."


def _explanations(f: dict, lang: str) -> str:
    ex = [str(x) for x in f.get("legal_explanations") or []]
    if not ex:
        return ""
    if lang == "uz":
        return "Tekshirilishi kerak bo'lgan qonuniy izohlar: " + ", ".join(EXPL_UZ.get(x, x) for x in ex) + "."
    return "Возможные законные объяснения, которые нужно проверить: " + ", ".join(ex) + "."


def _discount(f: dict, lang: str) -> str:
    d = f.get("discount_context") or {}
    if not isinstance(d, dict):
        return ""
    pair, cust = d.get("pair_avg_pct"), d.get("customer_avg_pct")
    if pair is None and cust is None:
        return ""
    if lang == "uz":
        parts = ([f"juftlikda o'rtacha {num(pair)} %"] if pair is not None else []) + \
                ([f"buyurtmachida {num(cust)} %"] if cust is not None else [])
        return "Chegirma — faqat kontekst, ball bermaydi: " + ", ".join(parts) + "."
    parts = ([f"у пары в среднем {num(pair)} %"] if pair is not None else []) + \
            ([f"у заказчика {num(cust)} %"] if cust is not None else [])
    return "Скидка — только контекст, баллов не даёт: " + ", ".join(parts) + "."


def render(facts: dict, lang: str) -> str:
    """5–7 предложений по фактам (lang = "ru" | "uz") + плашка ЗРУ-1115."""
    lang = "uz" if lang == "uz" else "ru"
    refs = load_refs()
    f = facts if isinstance(facts, dict) else {}
    signals = [s for s in (f.get("signals") or []) if isinstance(s, dict)][:MAX_SIGNALS]
    parts = [_head(f, lang), _market(f, lang), *[_signal(s, refs, lang) for s in signals],
             _explanations(f, lang), _discount(f, lang), refs["disclaimer"][lang]]
    return " ".join(p for p in parts if p)
