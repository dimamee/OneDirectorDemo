"""Тесты справки (brief/: template, check, llm, api, build). Сеть не трогаем: requests.post подменён.
Описание модуля — brief/TECH.md.
"""
import copy
import json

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
                                   {"signals": [{"code": "P3"}, {"code": "X9", "text_ru": "что-то"}, 5]}])
@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_template_never_fails(facts, lang):
    t = render(facts, lang)
    assert t.endswith(REFS["disclaimer"][lang])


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


def test_get_brief_llm_ok_adds_disclaimer(with_key, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: groq_answer("Фирма B проиграла Фирме A в 9 из 9 эпизодов."))
    b = api.get_brief("G01", SAMPLE_FACTS)
    assert b["source"] == "llm"
    assert b["ru"].endswith(REFS["disclaimer"]["ru"]) and b["uz"].endswith(REFS["disclaimer"]["uz"])


def test_get_brief_llm_unsafe_falls_back(with_key, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: groq_answer("Это картель: 777 лотов."))
    b = api.get_brief("G01", SAMPLE_FACTS)
    assert b["source"] == "template" and b["ru"] == render(SAMPLE_FACTS, "ru")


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


def test_build_selfcheck(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    assert build.main(["--selfcheck"]) == 0
