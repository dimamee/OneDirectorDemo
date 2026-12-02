# One-director · etender-screen

MVP хакатона: «Очередь недели» для инспектора Комитета по конкуренции — группы фирм с признаками возможной координации в тендерах etender.uz, с объяснением, статьёй закона и оценкой модели. Решение всегда принимает уполномоченное лицо (ЗРУ-1115).

## Команда

| Роль | Кто | Зона |
|---|---|---|
| A — лид | Dilmurod Yorqinov | данные, контракт, конвейер, правила, M2, группы, API |
| B — бэкенд-модули | Islom | M1 «Рынки», LLM-справка uz/ru |
| C — фронтенд | Shahriyor | Streamlit: 5 экранов |

## Старт

Правила, владельцы файлов и контракт — `CLAUDE.md`. Установка и таймлайн — `docs/team/00-razdelenie.md`, промпты для Claude Code — `docs/team/prompt-{A,B,C}-*.md`.
Спецификации: `docs/mvp-build-plan.md`, `docs/scoring-rulebook.md`.

## Быстрый старт

```bash
git clone https://github.com/dimamee/OneDirectorDemo.git && cd OneDirectorDemo
bash scripts/setup.sh B        # своя роль: Dilmurod = A, Islom = B, Shahriyor = C
source .venv/bin/activate && claude
```
Затем `/model sonnet` и стартовая фраза из `docs/team/00-razdelenie.md` §4.

## Модули

| Модуль | Владелец | Описание |
|---|---|---|
| scraper | A | [scraper/TECH.md](scraper/TECH.md) |
| pipeline | A | [pipeline/TECH.md](pipeline/TECH.md) |
| markets | B | [markets/TECH.md](markets/TECH.md) |
| brief | B | [brief/TECH.md](brief/TECH.md) |
| app | C | [app/TECH.md](app/TECH.md) |
