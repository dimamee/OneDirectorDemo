"""Тесты справочника норм brief/legal_refs.json (шаг 2). Описание — brief/TECH.md."""
import json
from pathlib import Path

import pytest

REFS = json.loads((Path(__file__).resolve().parents[1] / "brief" / "legal_refs.json").read_text(encoding="utf-8"))
CODES = ["P1", "P1p", "P2", "P3", "H1", "H2", "H3"]
FORBIDDEN = ["картель", "сговор установлен", "нарушитель", "штраф", "kartel", "jarima"]


@pytest.mark.parametrize("code", CODES)
def test_every_code_has_ref(code):
    r = REFS[code]
    assert {"law", "law_uz", "article", "part", "title_ru", "title_uz"} <= set(r)
    assert r["title_ru"] and r["title_uz"]
    for extra in r.get("also", []):
        assert extra["law"] and extra["article"]


@pytest.mark.parametrize("code,law,article,part", [
    ("P1", "ЗРУ-684", "23", "4"), ("P1p", "ЗРУ-684", "23", "4"), ("P2", "ЗРУ-850", "29", None),
    ("P3", None, None, None), ("H1", "ЗРУ-850", "4", None), ("H2", "ЗРУ-850", "29", None),
    ("H3", "ЗРУ-850", "19", "2")])
def test_norms_match_rulebook(code, law, article, part):
    r = REFS[code]
    assert (r["law"], r["article"], r["part"]) == (law, article, part)


def test_second_norms():
    assert {(x["law"], x["article"]) for x in REFS["P1"]["also"]} == {("ЗРУ-850", "29")}
    assert {(x["law"], x["article"]) for x in REFS["H1"]["also"]} == {("ЗРУ-850", "19")}


def test_disclaimer_exact():
    assert REFS["disclaimer"]["ru"] == ("Признаки возможного нарушения. Требует проверки. "
                                        "Решение принимает уполномоченное лицо (ЗРУ-1115).")
    assert REFS["disclaimer"]["uz"].endswith("(O'RQ-1115).")


def test_no_forbidden_words():
    text = json.dumps(REFS, ensure_ascii=False).lower()
    assert not [w for w in FORBIDDEN if w in text]
