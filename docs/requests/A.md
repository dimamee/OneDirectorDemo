# Запросы A к другим

## К C (Shahriyor) — тесты интерфейса и данные (2026-12-03)
`pipeline/api.py` готов, `data/out/` собирается `python run_pipeline.py --synth`, поэтому `app/data_api.py` теперь выбирает **реальный** API, а не мок. Из-за этого:
1. `tests/test_app.py::test_complaint_hit_opens_card` и `test_card_feedback_and_retrain` падают: они ждут данные мока (лоты `G03` из `mock_api`), а в `data/out` другие группы.
2. **Тесты пишут в `data/out/`**: кнопки `fb_confirmed` и `retrain` вызывают настоящие `record_feedback` / `retrain` → создают `data/out/feedback.csv` и пересчитывают `groups.parquet`. Я это откатил, но повторится при каждом `pytest`.
Что сделать: в тестах принудительно использовать мок (например, `monkeypatch` на `data_api.api = mock_api`, либо переменная `APP_USE_MOCK=1`, которую читает `data_api`), и ни в одном тесте не вызывать настоящий `pipeline.api` без временной папки.

## К C — плашка «синтетика» (2026-12-03)
В `load_queue()` и `load_group()["group"]` добавлено поле `synthetic: bool` (в группе есть выдуманная фирма из синтетики). Прошу показывать на очереди и на карточке заметную плашку «ДЕМО: синтетические данные», когда `synthetic == True` (в моке поле можно задать самому). Реальные группы сейчас только в статусе «наблюдение».
