"""Тесты справки (brief/: template, check, llm, api, build). Сеть не трогаем: requests.post подменён.
Описание модуля — brief/TECH.md.
"""
import copy
import json

import numpy as np
import pandas as pd
import pytest
import requests

import contracts
from brief import api, build, llm
from brief.check import is_safe, problems
from brief.template import SAMPLE_FACTS, load_refs, render

REFS = load_refs()


class Resp:
    def __init__(self, payload: dict):
        self.payload = payload

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self.payload


def groq_answer(text: str) -> Resp:
    return Resp({"choices": [{"message": {"content": text}}]})


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """OUT → tmp, сеть запрещена, переменные LLM пустые."""
    monkeypatch.setattr(contracts, "OUT", tmp_path)
    for k in ("LLM_API_KEY", "LLM_MODEL", "LLM_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("DEMO_MODE", "0")

    def no_network(*a, **kw):
        raise AssertionError("сетевой запрос в тесте")
    monkeypatch.setattr(requests, "post", no_network)
    return tmp_path


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("BRIEF_LLM_IN_TESTS", "1")      # сеть всё равно подменена фикстурой isolated


# --- template ---

@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_template_sample_is_safe(lang):
    t = render(SAMPLE_FACTS, lang)
    assert t.endswith(REFS["disclaimer"][lang])
    assert problems(t, SAMPLE_FACTS, REFS) == []
    assert ("ЗРУ-850, ст. 29" if lang == "ru" else "O'RQ-850, 29-modda") in t
    if lang == "uz":
        assert "Фирма" not in t and "Firma A" in t


def test_template_without_signals():
    f = copy.deepcopy(SAMPLE_FACTS)
    del f["signals"]
    ru, uz = render(f, "ru"), render(f, "uz")
    assert "Признак H" not in ru and "H2 belgisi" not in uz
    assert is_safe(ru, f, REFS) and is_safe(uz, f, REFS)
    assert "узкий рынок" in ru and "tor bozor" in uz


@pytest.mark.parametrize("facts", [{}, {"group_id": "G09"}, None, "мусор",
                                   {"signals": "x", "market": [1], "discount_context": 5, "firms": None},
                                   {"signals": [{"code": "P3"}, {"code": "X9", "text_ru": "что-то"}, 5]},
                                   {"sum_at_risk_uzs": float("nan"), "model_score": float("nan"),
                                    "rule_score": None, "period_months": "14",
                                    "market": {"n_active_suppliers": float("inf")},
                                    "discount_context": {"pair_avg_pct": float("nan")}}])
@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_template_never_fails(facts, lang):
    t = render(facts, lang)
    assert t.endswith(REFS["disclaimer"][lang])


def test_template_nan_and_numpy():
    f = {"group_id": "G03", "rule_score": np.int64(62), "n_episodes": np.int64(5),
         "model_score": float("nan"), "sum_at_risk_uzs": float("nan")}
    t = render(f, "ru")
    assert "балл правил 62" in t and "5 общих эпизодов" in t and "nan" not in t.lower()
    assert is_safe(t, f, REFS)


def test_template_p3_has_no_norm():
    t = render({"group_id": "G02", "signals": [{"code": "P3", "text_ru": "общий адрес"}]}, "ru")
    assert "прямой нормы нет" in t and "норма для проверки" not in t


# --- check ---

def test_is_safe_catches_invented_number():
    t = render(SAMPLE_FACTS, "ru") + " Всего 777 лотов."
    assert not is_safe(t, SAMPLE_FACTS, REFS)


@pytest.mark.parametrize("bad", ["ИНН 305123456", "ПИНФЛ 31234567890123"])
def test_is_safe_catches_inn(bad):
    assert not is_safe(f"Фирма A. {bad}.", SAMPLE_FACTS, REFS)


@pytest.mark.parametrize("word", ["Это картель", "Сговор установлен", "нарушитель", "штраф",
                                  "kartel", "jarima", "qonunbuzar firma", "Картел"])
def test_is_safe_catches_forbidden(word):
    assert not is_safe(f"Фирма A и Фирма B. {word}.", SAMPLE_FACTS, REFS)


def test_uz_disclaimer_is_allowed():
    assert is_safe(REFS["disclaimer"]["uz"], SAMPLE_FACTS, REFS)


def test_is_safe_number_formats():
    t = ("Фирма B проиграла Фирме A в 9 из 9 эпизодов; 78 % участий вместе; сумма 1 234 567 890 сум; "
         "скидка 0,8 % против 3,1 %; оценка 0.81; ЗРУ-850, ст. 29.")
    assert problems(t, SAMPLE_FACTS, REFS) == []


def test_is_safe_empty_and_long():
    assert not is_safe("", SAMPLE_FACTS, REFS)
    assert not is_safe("а" * 1501, SAMPLE_FACTS, REFS)


# --- llm ---

def test_generate_without_key_makes_no_call():
    assert llm.generate(SAMPLE_FACTS, "ru") is None


def test_no_llm_under_pytest_without_opt_in(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "real-key-from-env")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.8-flash")
    assert llm.generate(SAMPLE_FACTS, "ru") is None       # requests.post не вызван (иначе AssertionError)


def test_uz_prompt_has_uzbek_explanations_and_band():
    p = llm._prompt(SAMPLE_FACTS, "uz")
    assert "tor bozor" in p and "subpudrat" in p and "Tekshirish talab etiladi" in p
    assert "узкий рынок" not in p and "субподряд" not in p
    assert "узкий рынок" in llm._prompt(SAMPLE_FACTS, "ru")       # ru — без изменений


def test_generate_refuses_inn_in_facts(with_key):
    assert llm.generate({**SAMPLE_FACTS, "firms": ["305123456"]}, "ru") is None


def test_generate_gemini_key_in_header(with_key, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    seen = {}

    def fake(url, **kw):
        seen["url"], seen["headers"] = url, kw["headers"]
        return Resp({"candidates": [{"content": {"parts": [{"text": "Фирма A."}]}}]})
    monkeypatch.setattr(requests, "post", fake)
    assert llm.generate(SAMPLE_FACTS, "uz") == "Фирма A."
    assert "test-model" in seen["url"] and "test-key" not in seen["url"]
    assert seen["headers"]["x-goog-api-key"] == "test-key"


@pytest.mark.parametrize("model,thinking", [("gemini-3.8-flash", True), ("gemini-2.0-flash", False)])
def test_generate_gemini_thinking_and_thought_parts(with_key, monkeypatch, model, thinking):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", model)
    seen = {}

    def fake(url, **kw):
        seen["config"] = kw["json"]["generationConfig"]
        return Resp({"candidates": [{"content": {"parts": [{"text": "черновик", "thought": True},
                                                            {"text": "Фирма A."}]}}]})
    monkeypatch.setattr(requests, "post", fake)
    assert llm.generate(SAMPLE_FACTS, "ru") == "Фирма A."
    assert ("thinkingConfig" in seen["config"]) is thinking


# --- api ---

def test_get_brief_demo_mode_no_network(with_key, monkeypatch, isolated):
    monkeypatch.setenv("DEMO_MODE", "1")
    b = api.get_brief("G01", SAMPLE_FACTS)
    assert b["source"] == "template" and b["ru"] and b["uz"]
    assert (isolated / "briefs" / "G01.json").exists()
    assert api.get_brief("G01") == b          # второй раз — из кэша, без фактов


def test_get_brief_llm_unavailable_falls_back(with_key, monkeypatch):
    calls = []

    def down(*a, **kw):
        calls.append(1)
        raise requests.ConnectionError("нет сети")
    monkeypatch.setattr(requests, "post", down)
    b = api.get_brief("G01", SAMPLE_FACTS)
    assert b["source"] == "template"
    assert len(calls) == 4                    # 2 языка × (1 попытка + 1 ретрай)


def test_llm_failures_are_logged_without_key(with_key, monkeypatch, capsys):
    def down(*a, **kw):
        raise requests.ConnectionError("нет сети")
    monkeypatch.setattr(requests, "post", down)
    assert llm.generate(SAMPLE_FACTS, "ru") is None
    err = capsys.readouterr().err
    assert "ConnectionError" in err and "test-key" not in err


def test_get_brief_nan_facts_gives_template(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    b = api.get_brief("G07", {**SAMPLE_FACTS, "sum_at_risk_uzs": float("nan"), "model_score": float("nan")})
    assert b is not None and b["source"] == "template" and "nan" not in b["ru"].lower()


def test_get_brief_llm_ok_adds_disclaimer(with_key, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: groq_answer("Фирма B проиграла Фирме A в 9 из 9 эпизодов."))
    b = api.get_brief("G01", SAMPLE_FACTS)
    assert b["source"] == "llm"
    assert b["ru"].endswith(REFS["disclaimer"]["ru"]) and b["uz"].endswith(REFS["disclaimer"]["uz"])


def test_get_brief_llm_unsafe_falls_back(with_key, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: groq_answer("Это картель: 777 лотов."))
    b = api.get_brief("G01", SAMPLE_FACTS)
    assert b["source"] == "template" and b["ru"] == render(SAMPLE_FACTS, "ru")


def test_get_brief_cache_follows_facts(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    first = api.get_brief("G01", SAMPLE_FACTS)
    assert first["facts_hash"] == api.fingerprint(SAMPLE_FACTS)
    api.save_brief("G01", {**first, "ru": "из кэша"})                                # метка кэша
    assert api.get_brief("G01", copy.deepcopy(SAMPLE_FACTS))["ru"] == "из кэша"      # те же факты → кэш
    changed = api.get_brief("G01", {**SAMPLE_FACTS, "rule_score": 75})               # другие факты → заново
    assert "балл правил 75" in changed["ru"] and changed["facts_hash"] != first["facts_hash"]


def test_get_brief_none_without_cache_and_facts():
    assert api.get_brief("G42") is None
    assert api.get_brief("../etc/passwd", SAMPLE_FACTS) is None


def test_get_brief_reads_facts_file(isolated):
    (isolated / "facts").mkdir()
    (isolated / "facts" / "G05.json").write_text(json.dumps(SAMPLE_FACTS, ensure_ascii=False), encoding="utf-8")
    assert api.get_brief("G05")["source"] == "template"


def test_get_brief_never_raises(monkeypatch):
    def boom(*a, **kw):
        raise RuntimeError("сломалось")
    monkeypatch.setattr(api, "render", boom)
    assert api.get_brief("G01", SAMPLE_FACTS) is None


# --- build ---

def test_build_top_by_rank(isolated, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    assert build.main([]) == 1                # нет facts/ — понятное сообщение, не падение
    (isolated / "facts").mkdir()
    for g in ("G01", "G02"):
        (isolated / "facts" / f"{g}.json").write_text(json.dumps({**SAMPLE_FACTS, "group_id": g}), encoding="utf-8")
    pd.DataFrame({"group_id": ["G01", "G02"], "rank": [2, 1]}).to_parquet(isolated / "groups.parquet")
    assert build.main(["--top", "1"]) == 0
    assert (isolated / "briefs" / "G02.json").exists() and not (isolated / "briefs" / "G01.json").exists()


def test_build_rebuilds_stale_llm_cache(isolated, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    (isolated / "facts").mkdir()
    (isolated / "facts" / "G01.json").write_text(json.dumps(SAMPLE_FACTS), encoding="utf-8")
    api.save_brief("G01", {"ru": "Старая справка: 777 лотов.", "uz": "Eski: 777.", "source": "llm"})
    assert build.main([]) == 0
    assert api._read(api.brief_path("G01"))["source"] == "template"
    good = api.make_brief(SAMPLE_FACTS) | {"source": "llm"}
    api.save_brief("G01", good)
    assert build.main([]) == 0
    assert api._read(api.brief_path("G01")) == good          # свежую LLM-справку не трогаем


def test_build_selfcheck(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    assert build.main(["--selfcheck"]) == 0
