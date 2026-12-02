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
