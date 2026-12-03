# Запросы A к другим

## К C (Shahriyor) — тесты интерфейса и данные (2026-12-03)
`pipeline/api.py` готов, `data/out/` собирается `python run_pipeline.py --synth`, поэтому `app/data_api.py` теперь выбирает **реальный** API, а не мок. Из-за этого:
1. `tests/test_app.py::test_complaint_hit_opens_card` и `test_card_feedback_and_retrain` падают: они ждут данные мока (лоты `G03` из `mock_api`), а в `data/out` другие группы.
2. **Тесты пишут в `data/out/`**: кнопки `fb_confirmed` и `retrain` вызывают настоящие `record_feedback` / `retrain` → создают `data/out/feedback.csv` и пересчитывают `groups.parquet`. Я это откатил, но повторится при каждом `pytest`.
Что сделать: в тестах принудительно использовать мок (например, `monkeypatch` на `data_api.api = mock_api`, либо переменная `APP_USE_MOCK=1`, которую читает `data_api`), и ни в одном тесте не вызывать настоящий `pipeline.api` без временной папки.

## К C — плашка «синтетика» (2026-12-03)
В `load_queue()` и `load_group()["group"]` добавлено поле `synthetic: bool` (в группе есть выдуманная фирма из синтетики). Прошу показывать на очереди и на карточке заметную плашку «ДЕМО: синтетические данные», когда `synthetic == True` (в моке поле можно задать самому). Реальные группы сейчас только в статусе «наблюдение».

## К B (Islom) — после архива реальных данных (2026-12-03)
Тесты A теперь ставят `DEMO_MODE=1` (твой запрос выполнен). Что нужно от тебя до код-фриза 14:00:
1. Когда A выложит архив `data/out/` с реальными `deals/bids`: `python -m markets.train` на всех лотах (в первую очередь проверь `silhouette` и что нет рынка с `size` > 30 % лотов), затем `python run_pipeline.py` не запускай — это делает A.
2. После пересборки очереди A: `python -m brief.build --top 10`, проверить 2–3 справки глазами (числа, псевдонимы, статьи), обновить `brief/TECH.md` и журнал.
3. Сверка человеком (юрист / носитель узбекского): `brief/legal_refs.json`, узбекская плашка и шаблон справки — напомни людям, это не закрывается кодом.

## К C (Shahriyor) — индекс поставщика и модель (2026-12-03)
Новое в `pipeline/api.py`: `load_supplier(inn: str) -> dict | None` (данные — `data/out/suppliers.parquet`, собирает `python -m pipeline.supplier --source real|synth`). Ответ: `{"inn","name","n_part","wins","S":float|None,"band":"низкий"|"средний"|"высокий"|None,"confidence":"недостаточно данных"|"низкая"|"нормальная","features":{"f1".."f8": float|None},"b1":bool,"top_partner":{"inn","name","losses","co"}|None,"explanation_f1":{"ru","uz"}|None}`. `None` — нет файла или фирмы.
Что сделать:
1. Добавить `load_supplier` в `app/mock_api.py` с теми же ключами (3–4 фирмы: высокий, средний, «недостаточно данных», `None`) и в `app/data_api.py`.
2. Показать блок «Индекс поставщика» на карточке группы для каждой фирмы (или в «По жалобе» при поиске по ИНН): балл S, полоса, уверенность; при `S is None` — только «недостаточно данных», без числа; `explanation_f1` на ru/uz; плашку «Признаки возможного нарушения. Требует проверки…». Запрещённые слова — CLAUDE.md §5.
3. Тест на моке (`tests/test_app*.py`, `APP_USE_MOCK=1`), обновить `app/TECH.md`.
Из прежних запросов осталось (необязательно): `shap_top3.value` в разных шкалах — рисуй полосы по `abs(value)/max`; `model_score` = 1.00 у всей десятки на синтетике — A посмотрит порядок.

## К B — данные готовы, можно начинать (2026-12-03)
Архив `data/out_archive.tar.gz` (1,7 МБ; в git его нет — A передаёт файлом/мессенджером). Распаковать из корня репо: `tar xzf out_archive.tar.gz -C data` (получится `data/out/`). Внутри реальные `deals/bids` + синтетика (`source=both`): 12 634 сделки, 21 170 участий, 62 группы (очередь 10). Порядок: `git pull --rebase` → распаковать → `python -m markets.train` (реальные `deals.parquet`) → сообщить A silhouette/размеры рынков → `python -m brief.build --top 10`. `run_pipeline.py` пересобирает A, не ты.
