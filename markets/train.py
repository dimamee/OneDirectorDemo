"""M1 «Рынки»: названия лотов → char TF-IDF → SVD → KMeans (k по силуэту) → market_id + ключевые слова.
Описан в markets/TECH.md («Что использовали и почему»).
Запуск: python -m markets.train --in data/out/deals.parquet [--sample N] | --selfcheck
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import MiniBatchKMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import Normalizer

import contracts

SEED = 42
KS_FULL = (30, 40, 60, 80, 100, 120)  # сетка k для реальных данных (решение A 2026-12-03: плато silhouette с 120)
KS_SMALL = (3, 5, 8, 10)            # мало уникальных названий (< 600) — иначе темы дробятся
SMALL_N = 600
SIL_SAMPLE = 5000
EMPTY_MARKET = -1

# Узбекская кириллица → латиница: одно и то же слово в двух алфавитах даёт общие n-граммы.
_TRANSLIT = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z",
    "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
})
_APOS = re.compile(r"[\'`ʻʼ‘’]")
_NONWORD = re.compile(r"[\W\d_]+")

# Общие слова закупок — не говорят, какой это рынок.
STOP = {
    "uchun", "xizmat", "xizmati", "xizmatlari", "xizmatlar", "xizmatlarni", "xarid", "xaridi",
    "qilish", "etish", "bilan", "hamda", "yetkazib", "berish", "sotib", "olish", "tashkil", "boyicha",
    "хизмат", "хизмати", "хизматлари", "учун", "харид", "билан", "ҳамда", "етказиб", "бериш",
    "сотиб", "олиш", "қилиш", "этиш", "бўйича", "буйича", "тайёрлаш",
    "для", "услуги", "услуга", "услуг", "оказание", "поставка", "закупка", "приобретение", "нужд",
    "по", "на", "из", "при", "или", "the", "and", "отбор", "наилучшего", "предложения", "предложение",
    "eng", "yaxshi", "taklif", "энг", "яхши", "таклиф", "otbor", "ishlari", "ishlarini", "bajarish",
    "ишлари", "ишларини", "бажариш", "korsatish", "курсатиш", "кўрсатиш", "xizmatlarini", "хизматларини",
}


def normalize(title: object) -> str:
    """Нижний регистр, без апострофов, цифр и пунктуации, пробелы схлопнуты."""
    if not isinstance(title, str):
        return ""
    s = _APOS.sub("", title.lower())
    return _NONWORD.sub(" ", s).strip()


def _empty_meta() -> dict:
    return {"k": 0, "silhouette": 0.0, "markets": []}


def _vectors(texts: list[str]) -> np.ndarray | None:
    """Транслит → char TF-IDF → SVD → L2. None, если словарь пуст (слишком мало текста)."""
    min_df = 3 if len(texts) >= 30 else 1
    tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=min_df,
                            max_features=200_000, sublinear_tf=True, dtype=np.float32)
    try:
        X = tfidf.fit_transform([t.translate(_TRANSLIT) for t in texts])
    except ValueError:
        return None
    n_comp = min(100, X.shape[1] - 1, X.shape[0] - 1)
    if n_comp < 2:
        return None
    Z = TruncatedSVD(n_comp, random_state=SEED).fit_transform(X)
    return Normalizer().fit_transform(Z)


def _choose_k(Z: np.ndarray, ks: tuple[int, ...] | None) -> tuple[int, float, np.ndarray, np.ndarray]:
    """Пробует k из сетки, берёт лучший силуэт. Возвращает k, силуэт, метки, центры."""
    n = len(Z)
    grid = [k for k in (ks or (KS_FULL if n >= SMALL_N else KS_SMALL)) if k < n] or [min(2, n)]
    rng = np.random.RandomState(SEED)
    idx = rng.choice(n, size=min(SIL_SAMPLE, n), replace=False)
    best: tuple[int, float, np.ndarray, np.ndarray] | None = None
    for k in grid:
        km = MiniBatchKMeans(n_clusters=k, random_state=SEED, n_init=3, batch_size=2048)
        labels = km.fit_predict(Z)
        sil = float(silhouette_score(Z[idx], labels[idx])) if len(set(labels[idx])) > 1 else -1.0
        if best is None or sil > best[1]:
            best = (k, sil, labels, km.cluster_centers_)
    assert best is not None
    return best


def _keywords(texts: list[str], labels: np.ndarray, top: int = 5) -> dict[int, list[str]]:
    """5 самых отличительных слов кластера: средний word-TF-IDF в кластере минус средний по всем
    (общие слова вроде «ishlarini» уходят сами). Слова — в исходном алфавите, чтобы читал инспектор.
    """
    vec = TfidfVectorizer(token_pattern=r"(?u)\b[^\W\d_]{3,}\b", stop_words=sorted(STOP),
                          min_df=2 if len(texts) >= 30 else 1, max_features=50_000, sublinear_tf=True)
    try:
        W = vec.fit_transform(texts)
    except ValueError:
        return {int(c): [] for c in set(labels)}
    vocab = vec.get_feature_names_out()
    overall = np.asarray(W.mean(axis=0)).ravel()
    out: dict[int, list[str]] = {}
    for c in sorted(set(labels)):
        mean = np.asarray(W[labels == c].mean(axis=0)).ravel()
        score = mean - overall
        order = [i for i in np.argsort(-score, kind="stable")[:top] if mean[i] > 0 and score[i] > 0]
        out[int(c)] = [str(vocab[i]) for i in order]
    return out


def fit_markets(deals: pd.DataFrame, ks: tuple[int, ...] | None = None) -> tuple[pd.DataFrame, dict]:
    """deals[deal_id, title] → (DataFrame[deal_id, market_id], meta по контракту markets_meta.json).
    ks — своя сетка k (для тестов); по умолчанию 30/40/60/80/100/120, а при < 600 уникальных названий 3/5/8/10.
    """
    d = deals[["deal_id", "title"]].copy()
    d["deal_id"] = d["deal_id"].astype("int64")
    d["norm"] = d["title"].map(normalize)
    uniq = sorted(set(d["norm"]) - {""})
    market: dict[str, int] = {"": EMPTY_MARKET}
    meta = _empty_meta()

    Z = _vectors(uniq) if len(uniq) >= 3 else None
    if Z is None:                                   # слишком мало текста — один рынок
        market.update({t: 0 for t in uniq})
        labels = np.zeros(len(uniq), dtype=int)
        sil, centers = 0.0, None
    else:
        _, sil, labels, centers = _choose_k(Z, ks)
        # перенумеровать по размеру (в лотах): 0 — самый большой рынок
        weight = d["norm"].value_counts()
        size = pd.Series([weight[t] for t in uniq]).groupby(labels).sum()
        remap = {old: new for new, old in enumerate(size.sort_values(ascending=False, kind="stable").index)}
        labels = np.array([remap[c] for c in labels])
        centers = centers[[old for old, _ in sorted(remap.items(), key=lambda kv: kv[1])]]
        market.update(dict(zip(uniq, labels.tolist())))

    out = pd.DataFrame({"deal_id": d["deal_id"], "market_id": d["norm"].map(market).astype("int64")})
    first_title = d[d["norm"] != ""].drop_duplicates("norm").set_index("norm")["title"]
    kw = _keywords(uniq, labels) if uniq else {}
    sizes = out["market_id"].value_counts()
    for c in sorted(set(labels.tolist())) if uniq else []:
        members = np.flatnonzero(labels == c)
        if centers is not None:                     # 3 примера — ближе всего к центру
            members = members[np.argsort(-(Z[members] @ centers[c]), kind="stable")]
        # нет отличительных слов (напр. «IT-услуги»: «it» < 3 букв, «услуги» — стоп-слово) → само название
        meta["markets"].append({"market_id": int(c), "keywords": kw.get(int(c)) or [uniq[members[0]]],
                                "size": int(sizes.get(c, 0)),
                                "examples": [str(first_title[uniq[i]]) for i in members[:3]]})
    if EMPTY_MARKET in sizes.index:
        meta["markets"].append({"market_id": EMPTY_MARKET, "keywords": [],
                                "size": int(sizes[EMPTY_MARKET]), "examples": []})
    meta["k"] = int(len(set(labels.tolist()))) if uniq else 0
    meta["silhouette"] = round(float(sil), 4)
    return out, meta


def save(markets: pd.DataFrame, meta: dict, out_dir: Path | None = None) -> None:
    out_dir = out_dir or contracts.OUT
    contracts.validate(markets, "markets")
    out_dir.mkdir(parents=True, exist_ok=True)
    markets.to_parquet(out_dir / "markets.parquet", index=False)
    (out_dir / "markets_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


# 5 явных тем для --selfcheck и тестов: (якоря ru / uz-латиница / uz-кириллица, уточнения).
# Внутри темы общий корень, как в реальных лотах («kislorod», «krovlya», «produkt»); переводы
# без общего корня (бумага / qog'oz) char-n-граммы не связывают — см. TECH.md «Ограничения».
THEMES = {
    "oxygen": (["медицинский кислород", "tibbiy kislorod", "тиббий кислород"],
               ["газообразный", "gazi", "в баллонах", "ballonda", "жидкий", "suyuq"]),
    "paper": (["офисная бумага", "ofis qog'ozi", "офис қоғози"],
              ["а4", "для принтера", "printer uchun", "принтер учун", "белая", "oq"]),
    "roof": (["ремонт кровли", "krovlyani ta'mirlash", "кровляни таъмирлаш"],
             ["здания", "binosi", "школы", "maktab", "мягкой", "kapital"]),
    "pc": (["компьютеры", "kompyuterlar", "компьютерлар"],
           ["и ноутбуки", "va noutbuk", "в сборе", "shaxsiy", "техникаси", "monitor bilan"]),
    "food": (["продукты питания", "oziq-ovqat produktlari", "озиқ-овқат продуктлари"],
             ["для столовой", "oshxona uchun", "молочные", "sut", "мясные", "go'sht"]),
}
_NOISE = ["", "", "для нужд учреждения", "uchun", "поставка", "xarid qilish", "2026 год", "№ 15",
          "maktab uchun", "для больницы", "етказиб бериш", "услуги"]


def synthetic_deals(per_theme: int = 60, seed: int = SEED) -> pd.DataFrame:
    """5 тем × per_theme названий, uz/ru вперемешку, с шумовыми словами и регистром."""
    rnd = random.Random(seed)
    rows = []
    for theme, (anchors, mods) in THEMES.items():
        for _ in range(per_theme):
            t = (f"{rnd.choice(_NOISE)} {rnd.choice(anchors)} {rnd.choice(mods)} "
                 f"{rnd.choice(_NOISE)} {rnd.randint(1, 999)}")
            rows.append({"deal_id": len(rows) + 1, "title": t.upper() if rnd.random() < .2 else t,
                         "theme": theme})
    return pd.DataFrame(rows)


def theme_purity(syn: pd.DataFrame, markets: pd.DataFrame) -> pd.Series:
    """Доля лотов темы в её самом крупном кластере."""
    j = syn.merge(markets, on="deal_id")
    return j.groupby("theme")["market_id"].agg(lambda s: s.value_counts(normalize=True).iloc[0])


def _selfcheck() -> None:
    syn = synthetic_deals()
    m, meta = fit_markets(syn)
    contracts.validate(m, "markets")
    assert len(m) == len(syn) and m["deal_id"].is_unique
    assert set(meta) == {"k", "silhouette", "markets"}
    assert sum(x["size"] for x in meta["markets"]) == len(syn)
    assert all(len(x["keywords"]) <= 5 and len(x["examples"]) <= 3 for x in meta["markets"])
    p5 = theme_purity(syn, fit_markets(syn, ks=(5,))[0])
    assert (p5 >= 0.8).all(), p5.to_dict()
    print(f"selfcheck ok: {len(syn)} названий, k по силуэту={meta['k']} (silhouette {meta['silhouette']}); "
          f"при k=5 чистота тем min={p5.min():.2f}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M1 «Рынки»")
    ap.add_argument("--in", dest="inp", default=str(contracts.OUT / "deals.parquet"))
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args(argv)
    if a.selfcheck:
        _selfcheck()
        return 0
    path = Path(a.inp)
    if not path.exists():
        print(f"markets: нет файла {path} — сначала python -m scraper.load_sql (или deals.parquet от A)")
        return 1
    deals = pd.read_parquet(path, columns=["deal_id", "title"])
    if 0 < a.sample < len(deals):
        deals = deals.sample(n=a.sample, random_state=SEED)
    t0 = time.time()
    m, meta = fit_markets(deals)
    save(m, meta)
    print(f"markets: {len(m)} лотов, k={meta['k']}, silhouette={meta['silhouette']}, "
          f"{time.time() - t0:.1f} с → {contracts.OUT}")
    for x in sorted(meta["markets"], key=lambda x: -x["size"])[:15]:
        print(f"{x['market_id']:>3} {x['size']:>6}  {', '.join(x['keywords'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
