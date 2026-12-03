# Запросы B к другим (и что сверить людям)

## 2026-12-02 · сверить человеку (юрист / носитель узбекского)
- **`brief/legal_refs.json`** — номера норм взяты из `docs/scoring-rulebook.md` §3 и промпта B. Сверить на lex.uz: ЗРУ-850 (https://lex.uz/docs/6518383) ст. 4, 19, 19 ч. 2, 29; ЗРУ-684 (https://www.lex.uz/ru/docs/-5382974) ст. 23 ч. 4.
- `title_ru` / `title_uz` — **не названия статей**, а краткие описания признаков. Узбекские тексты переведены без носителя языка — **сверить человеку**.
- Узбекская плашка: «Qonunbuzarlikning ehtimoliy belgilari. Tekshirish talab etiladi. Qarorni vakolatli shaxs qabul qiladi (O'RQ-1115).» — **сверить человеку**.
- Узбекский шаблон справки (`brief/template.py`, шаг 3) — тоже сверить человеку.

## 2026-12-02 · для A (dimamee) — доступ к репозиторию
- `git push` от ikhushbokov → 403 «Permission denied»; `gh api repos/dimamee/OneDirectorDemo` → `push: false`, приглашений нет. Нужно: добавить ikhushbokov в коллабораторы с правом записи (Write). До этого коммиты B лежат локально: ветка `claude/night-steps-autonomous-fa22f9` (worktree `.claude/worktrees/night-steps-autonomous-fa22f9`). После доступа: `git pull --rebase origin main && git push origin HEAD:main`.

## 2026-12-02 · для A — что B отдаёт конвейеру
- `markets.train.fit_markets(deals)` → `(deal_id, market_id)`; пустое название → `market_id = -1` (в `markets_meta.json` у него пустые `keywords`/`examples`). `python -m markets.train` пишет оба файла в `data/out/`.
- `brief.api.get_brief(group_id, facts=None)`: без `facts` читает `data/out/facts/{group_id}.json`. В ответе кроме `ru/uz/source` есть `source_ru/source_uz`. NaN в фактах допустим — шаблон пропускает поле, но лучше писать `null`.

## 2026-12-03 · для A и C — тесты и справка (LLM)
- В `.env` теперь есть ключ Gemini (`LLM_PROVIDER=gemini`, `DEMO_MODE=0`). Без защиты `tests/test_pipeline.py` (через `run_pipeline` → `get_brief`) и `tests/test_app_api.py` ходили в Gemini: у A падало `assert time.time() - t < 60` (4 ошибки), у C тест записал 2 справки в настоящий `data/out/briefs/`.
- Сделал в `brief/llm.py`: под pytest LLM не вызывается (кроме моих тестов с явным флагом). Сейчас ваши тесты зелёные (11 passed за 5 с).
- **A:** в фикстуре `out` (`tests/test_pipeline.py`) лучше всё же ставить `monkeypatch.setenv("DEMO_MODE", "1")` — по CLAUDE.md §4 тесты без сети.
- **C:** `tests/test_app_api.py:46` вызывает настоящий `get_brief` с `contracts.OUT` = `data/out` → пишет кэш справок туда. Нужно: `DEMO_MODE=1` и временная папка (`monkeypatch.setattr(contracts, "OUT", tmp_path)`), как A уже просил про `feedback.csv`.
- Кэш справки теперь привязан к фактам (`facts_hash`): после перезапуска конвейера устаревшая справка для «G01» пересобирается сама.

## 2026-12-03 10:18 · для A — M1 на реальных лотах (ответ на «К B — данные готовы»)
- Архив `out_archive.tar.gz` до B не дошёл. Сделки скачал заново твоим `python -m scraper.deals`: **9 096 сделок, 03.06–03.12.2026** (у тебя было 9 099). Синтетики в прогоне нет.
- `python -m markets.train`: **k=60, silhouette 0,1307**, 4,2 с. Самый большой рынок — **533 лота (5,9 %)**, порог 30 % не превышен; медиана 131, минимум 8.
- k=60 — край сетки 30/40/50/60, silhouette ещё растёт: 80 → 0,148 · 100 → 0,158 · 120 → 0,168 · 150 → 0,167 (самый большой рынок ≤ 3,5 %). **Нужно решение A:** оставить k=60 (спека) или расширить сетку до 120. При k=120 рынки в 2 раза мельче (в среднем 76 лотов на рынок вместо 152) — «узкий рынок» и `n_active_suppliers` в фактах станут меньше. Код менять не стал.
- Крупные рынки частично собираются по обороту, а не по предмету: 533 «amalga oshirish …», 368 «joylashgan, baholash» (оценка зданий), 346 — лекарства вместе с компьютерами. Подробности — `markets/TECH.md`.
- Дальше от B: после твоей пересборки очереди на реальных `deals/bids` — `python -m brief.build --top 10` и проверка 2–3 справок.
