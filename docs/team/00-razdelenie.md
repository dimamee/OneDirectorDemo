# Деление MVP на троих + промпты для Claude Code

Ред. 1 · 02.12.2026, 19:40 · к `mvp-build-plan.md` (ред. 3) и `scoring-rulebook.md` (ред. 2)

## 1. Кто что делает

| | **A — Лид: Dilmurod** | **B — Бэкенд-модули: Islom** | **C — Фронтенд: Shahriyor** |
|---|---|---|---|
| Суть | Всё, из-за чего проект может упасть: данные, контракт, конвейер, правила, M2, группы, API | Два отдельных модуля, у каждого есть запасной вариант: M1 «Рынки» и LLM-справка | Streamlit: 5 экранов, дизайн, кнопки |
| Папки (пишет только он) | `CLAUDE.md`, `README.md`, `requirements.txt`, `.gitignore`, `.env.example`, `contracts.py`, `run_pipeline.py`, `scraper/`, `pipeline/`, `scripts/`, `docs/` (кроме `docs/requests/B.md`, `C.md`), `tests/test_{contracts,scraper,pipeline,rules,model}*.py`, `tests/fixtures/` | `markets/`, `brief/`, `docs/requests/B.md`, `tests/test_{markets,brief}*.py` | `app/`, `.streamlit/`, `docs/requests/C.md`, `tests/test_app*.py` |
| Если модуль не готов | — (M2 не отдаём) | M1 → рынок = заказчик; LLM → шаблон | — |
| Модель Claude Code | Sonnet; Opus только для отладки M2 и правил | Sonnet | Sonnet |

**Читать можно всё, редактировать — только своё.** Нужна правка в чужом файле → запись в свой `docs/requests/<X>.md` и сообщение в чат команды.

## 2. Как работают вместе, не ожидая друг друга

- A первым делом (до 20:00) пушит каркас: `CLAUDE.md` с контрактом, `contracts.py`, `requirements.txt`, хук. B и C клонируют.
- C работает на своём моке (`app/mock_api.py`) с теми же сигнатурами, что `pipeline/api.py`. Когда A готов — переключение автоматическое.
- B учит M1 на `deals.parquet` (A скидывает файл в Telegram в ~20:00), справку пишет по JSON-примеру фактов из `CLAUDE.md`.
- `data/` не в git. Утром в 07:30 A скидывает архив `data/out/` в Telegram; демо идёт с ноутбука A.

## 3. Защита от правки чужих файлов (3 слоя)

1. **Claude Code не даст редактировать** — правила `deny` в `.claude/settings.local.json` у каждого (файлы `scripts/claude-settings-A/B/C.json`; промпты — `docs/team/prompt-*.md`).
2. **Git не даст закоммитить** — хук `pre-commit` проверяет, что все файлы коммита из твоей зоны (`scripts/pre-commit`).
3. **Инструкция** в `CLAUDE.md` и в промпте: не менять чужое и через Bash (`sed`, `>`, `mv`, `rm`).

## 4. Установка и старт у каждого (5 минут)

```bash
git clone https://github.com/dimamee/OneDirectorDemo.git && cd OneDirectorDemo
bash scripts/setup.sh B        # своя роль: Dilmurod = A, Islom = B, Shahriyor = C
source .venv/bin/activate && claude
```
В Claude Code: `/model sonnet`, затем одна фраза (то же после каждого `/clear`):

| Кто | Стартовая фраза |
|---|---|
| Dilmurod (A) | Я — A (Dilmurod). Прочитай CLAUDE.md и docs/team/prompt-A-lead.md, посмотри «Статус шагов» в scraper/TECH.md и pipeline/TECH.md и `git log --oneline -10`, и продолжи с первого невыполненного шага. |
| Islom (B) | Я — B (Islom). Прочитай CLAUDE.md и docs/team/prompt-B-backend.md, посмотри «Статус шагов» в markets/TECH.md и brief/TECH.md и `git log --oneline -10`, и продолжи с первого невыполненного шага. |
| Shahriyor (C) | Я — C (Shahriyor). Прочитай CLAUDE.md и docs/team/prompt-C-frontend.md, посмотри «Статус шагов» в app/TECH.md и `git log --oneline -10`, и продолжи с первого невыполненного шага. |

**Windows:** запускать в Git Bash; клонировать с `git clone -c core.autocrlf=false ...`; активация — `source .venv/Scripts/activate`. Пошаговая установка для Shahriyor — `docs/team/prompt-C-windows-setup.md`.

`setup.sh` ставит зависимости, `.owner`, хук, настройки Claude Code, `.env` и собирает `data/out/deals.parquet` из реальной выгрузки etender (`tests/fixtures/etender_deals_1000.sql`, 1000 сделок).

## 5. Экономия лимитов (в промптах уже есть)

- B и C — Sonnet; A — Sonnet, Opus только для отладки M2 и правил.
- Стартовые файлы (`CLAUDE.md`, хук, настройки) готовы — кладёте руками, Claude Code их не генерирует.
- Claude не читает parquet и кэш (запрет `Read` в настройках), печатает ≤ 20 строк, отлаживает на `--sample`.
- Один шаг → тест → коммит → `/clear`. Claude ждёт «дальше», а не идёт сам.
- Спецификации в `docs/` читаются по разделам, а не целиком; всё нужное B и C уже внутри их промптов.

## 6. Таймлайн по людям

| Время | A | B | C |
|---|---|---|---|
| 19:40–20:00 | каркас, пуш | установка, `--selfcheck` M1 | установка, мок |
| 20:00–21:15 | скрапер на ночь, синтетика | M1 на `deals.parquet` | Очередь |
| 21:15–00:00 | пары, признаки, правила + тесты | `legal_refs`, справка, проверка чисел | Карточка, Лоты |
| 00:00–02:30 | M2, SHAP, метрики | тесты справки | По жалобе, Модель, тесты |
| 02:30–03:30 | группы, API, `run_pipeline` | сон | сон |
| 07:00–08:30 | реальный прогон, реестр, архив `data/out` | кэш справок топ-10, реестр вручную | переход на реальные данные, видео |
| 09:00 | промежуточный контроль | | |

---
