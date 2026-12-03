"""Один запрос к LLM (Groq — OpenAI-совместимый, или Gemini REST) за справкой по фактам группы.
Любая ошибка → None (тогда шаблон). Описан в brief/TECH.md (llm).
"""
from __future__ import annotations

import json
import os
import re
import sys

import requests
from dotenv import load_dotenv

import contracts
from brief.template import BAND_UZ, EXPL_UZ, load_refs

load_dotenv(contracts.ROOT / ".env", override=False)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT = 20
ATTEMPTS = 2  # 1 ретрай

SYSTEM = ("Пиши только по фактам из JSON. Не добавляй чисел, имён, дат, которых нет в JSON. "
          "Не используй слова: картель, сговор установлен, нарушитель, штраф. 5–7 предложений. "
          "Закончи плашкой из disclaimer.")
LANG = {"ru": "Язык ответа: русский.",
        "uz": "Javob tili: o'zbek tili, lotin yozuvi; «Фирма A» → «Firma A». "
              "Не используй слова: kartel, jarima, qonunbuzar."}
# Формат — чтобы ответ прошёл check.is_safe: сумма из 10 цифр подряд выглядит как ИНН.
STYLE = ("Порядок: что найдено → норма из legal_refs для каждого признака полностью: закон, статья "
         "и часть, если part задан (ЗРУ-850, ст. 19 ч. 2) → "
         "законные объяснения для проверки → плашка. Не делай выводов о нарушении: норму называй "
         "«норма для проверки», а не «подпадает под»/«нарушает». "
         "Пиши для инспектора обычными словами, без названий полей JSON (rule_score, model_score и т. п.). "
         "Числа бери ровно из JSON; суммы пиши с пробелами между разрядами (1 234 567 890), "
         "дробные — с запятой (0,81). Плашку из disclaimer приведи дословно.")
GEMINI_THINKING = "low"  # у gemini-3 по умолчанию «думает» дольше таймаута 20 с; minimal не поддерживается


def _prompt(facts: dict, lang: str) -> str:
    refs = load_refs()
    norms = {c: refs[c] for c in refs if c not in ("disclaimer", "_note")
             and c in {str(s.get("code")) for s in facts.get("signals") or [] if isinstance(s, dict)}}
    if lang == "uz":  # иначе модель оставляет «субподряд», «загрузка мощностей» по-русски (было в G07)
        facts = {**facts, "band": BAND_UZ.get(facts.get("band"), facts.get("band")),
                 "legal_explanations": [EXPL_UZ.get(str(x), x) for x in facts.get("legal_explanations") or []]}
    payload = {"facts": facts, "legal_refs": norms, "disclaimer": refs["disclaimer"][lang]}
    return f"{LANG[lang]} {STYLE}\n\n{json.dumps(payload, ensure_ascii=False)}"


def _has_personal_ids(facts: dict) -> bool:
    """Страховка: в строках фактов не должно быть 9+ цифр подряд (ИНН, ПИНФЛ)."""
    return any(re.search(r"\d{9,}", s) for s in _strings(facts))


def _strings(o: object) -> list[str]:
    if isinstance(o, str):
        return [o]
    if isinstance(o, dict):
        return [s for v in o.values() for s in _strings(v)]
    if isinstance(o, (list, tuple)):
        return [s for v in o for s in _strings(v)]
    return []


def _call(provider: str, key: str, model: str, user: str) -> str:
    if provider == "gemini":
        config: dict = {"temperature": 0.2}
        if model.startswith("gemini-3"):
            config["thinkingConfig"] = {"thinkingLevel": GEMINI_THINKING}
        r = requests.post(GEMINI_URL.format(model=model), timeout=TIMEOUT,
                          headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                          json={"system_instruction": {"parts": [{"text": SYSTEM}]},
                                "contents": [{"role": "user", "parts": [{"text": user}]}],
                                "generationConfig": config})
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))
    r = requests.post(GROQ_URL, timeout=TIMEOUT, headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "temperature": 0.2,
                            "messages": [{"role": "system", "content": SYSTEM},
                                         {"role": "user", "content": user}]})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def generate(facts: dict, lang: str) -> str | None:
    """Текст справки от LLM или None (нет ключа/модели, DEMO_MODE=1, сеть, неверный ответ)."""
    key, model = os.getenv("LLM_API_KEY", "").strip(), os.getenv("LLM_MODEL", "").strip()
    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    if os.getenv("DEMO_MODE") == "1" or not key or not model or lang not in LANG:
        return None
    # Под pytest — без сети (тесты A и C вызывают get_brief, а ключ лежит в .env); мои тесты LLM включают это явно.
    if os.getenv("PYTEST_CURRENT_TEST") and os.getenv("BRIEF_LLM_IN_TESTS") != "1":
        return None
    if not isinstance(facts, dict) or _has_personal_ids(facts):
        return None
    try:
        user = _prompt(facts, lang)
    except Exception:
        return None
    for i in range(ATTEMPTS):
        try:
            text = _call(provider, key, model, user)
            if isinstance(text, str) and text.strip():
                return text.strip()
            _log(f"{provider} {lang} попытка {i + 1}: пустой ответ")
        except Exception as e:  # ключ не печатаем: только тип ошибки и HTTP-код
            code = getattr(getattr(e, "response", None), "status_code", "")
            _log(f"{provider} {lang} попытка {i + 1}: {type(e).__name__} {code}".rstrip())
    return None


def _log(msg: str) -> None:
    print(f"brief.llm: {msg}", file=sys.stderr)

