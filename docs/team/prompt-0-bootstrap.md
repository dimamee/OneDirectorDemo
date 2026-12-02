# Промпт 0 — бутстрап репо (запускает только A, один раз)

> Запуск: в корне репо `claude` → `/model sonnet` → вставить всё ниже линии. После него B и C работают по `docs/team/00-razdelenie.md` §4: одна команда `bash scripts/setup.sh <роль>` и одна стартовая фраза.

---

Ты — Claude Code участника **A (Dilmurod, лид)**. Команда: A — Dilmurod, B — Islom, C — Shahriyor. Код-фриз 3.12 в 14:00. Это MVP: главное — чтобы работало, минимум кода.

Сначала прочитай `CLAUDE.md` целиком (владельцы файлов, контракт §6, правило `TECH.md` §4а). Проверь `cat .owner` = `A`; если нет — остановись и скажи мне.

**Задача:** довести репо до состояния «склонировал → `bash scripts/setup.sh <роль>` → `claude` → одна фраза → работа идёт». Пиши только в зоне A. Не открывай `tests/fixtures/etender_deals_1000.sql` инструментом Read (770 КБ) — смотри `head -c 3000`.

## Что сделать (по порядку, без вопросов, если не упрёшься в ошибку)

1. **`requirements.txt`** (Python 3.12): pandas, pyarrow, scikit-learn, shap, networkx, streamlit, pyvis, requests, python-dotenv, pytest. Создай `.venv` (`python3.12 -m venv .venv`), поставь их, затем запиши **ровно 10 строк `пакет==версия`** с фактически установленными версиями (без транзитивных). Проверь `import` всех 10.
2. **`.env.example`**: `DEMO_MODE=0`, `LLM_PROVIDER=groq`, `LLM_API_KEY=`, `LLM_MODEL=`, `HMAC_SALT=`.
3. **`contracts.py`** — по `CLAUDE.md` §6, ничего сверх:
   - `ROOT` (от расположения файла), `RAW`, `CACHE`, `OUT` = `data/raw`, `data/cache`, `data/out`; `FIXTURES = tests/fixtures`.
   - `BANDS` — 5 строк полос ровно как в §6; `band_of(score: int) -> str` (0 / 1–24 / 25–44 / 45–69 / 70–100).
   - `SCHEMAS` — колонки и типы для `deals`, `bids`, `markets`, `pairs`, `groups` из таблицы §6; `validate(df, name) -> None` — понятная ошибка с именем колонки, если её нет или тип не тот (лишние колонки разрешены).
   - Даты: `datetime64[ns]`, наивные, местное время Ташкента (так приходят из etender) — напиши это комментарием.
4. **`scraper/load_sql.py`** — реальная выгрузка `DealsList` → `data/out/deals.parquet`:
   - Читает `tests/fixtures/etender_deals_1000.sql` через стандартный `sqlite3` (`:memory:` + `executescript`), таблица `etender_deals`.
   - Маппинг: `deal_id`=`deal_id`; `lot_url`=`https://etender.uzex.uz/lot/{trade_id}`; `customer_inn`, `customer_name` как есть; `title`=`category_name` (это название лота); `date`=`deal_date`; `start_price`=`start_cost`; `contract_sum`=`deal_cost`; `winner_inn`=`provider_inn` (у 35 сделок NULL); `n_participants`=`participants_count`. Доп. поля: `currency` (`currency_name`; 22 сделки не в сумах — суммы не конвертируем, при агрегации берём только «Сум»), `trade_id`, `deal_status`.
   - ИНН — строки. `validate(df, "deals")` перед записью.
   - `python -m scraper.load_sql` пишет файл и печатает ≤ 5 строк сводки; `--selfcheck` — проверки без записи.
   - Формат ссылки `lot_url` не проверен — отметь это в `scraper/TECH.md` («Ограничения»), A проверит в браузере.
5. **Пакеты:** `scraper/__init__.py`, `pipeline/__init__.py` (пустые).
6. **Тесты:**
   - `tests/test_contracts.py`: `band_of` на 0/1/24/25/44/45/69/70/100; `validate` ловит отсутствующую колонку.
   - `tests/test_scraper.py`: `load_sql` на фикстуре → 1000 строк, `deal_id` уникален, ИНН — строки, ровно 35 пустых `winner_inn`, `validate` проходит.
7. **`TECH.md` по шаблону `CLAUDE.md` §4а:**
   - `scraper/TECH.md` — заполнен для `load_sql.py` (sqlite3 из stdlib — почему: без лишних зависимостей; маппинг колонок; цифры фикстуры: 1000 сделок, 12.11–02.12.2026, 343 заказчика, 583 поставщика, только победители — проигравших нет, поэтому нужен `GetProposalUsers`). «Статус шагов»: Шаг 0 — готово; Шаг 1 (DealsList 24 мес., GetProposalUsers) — не начат.
   - `pipeline/TECH.md` — каркас разделов (synth, pairs, features, rules, model, groups, api) со статусом «не начат».
   - `markets/`, `brief/`, `app/` **не создавай** — это зоны B и C, хук не даст закоммитить; свои `TECH.md` они создадут сами.
8. **`docs/requests/A.md`** — заголовок «Запросы A к другим» (B.md и C.md не создавай).
9. **`README.md`** — добавь: «Быстрый старт» (3 команды из `00-razdelenie.md` §4) и таблицу модулей: модуль → владелец → ссылка на его `TECH.md` (scraper, pipeline — A; markets, brief — B; app — C).
10. **Проверка «с нуля»:** `bash scripts/setup.sh A` проходит без ошибок и собирает `data/out/deals.parquet`; `pytest -q` зелёный; `python -m scraper.load_sql --selfcheck` ок. Если что-то падает 2 раза одинаково — остановись и опиши причину.
11. **Коммит и пуш** (только явные пути, без `--no-verify`):
    ```bash
    git add requirements.txt .env.example contracts.py scraper/ pipeline/ tests/ docs/ scripts/ CLAUDE.md README.md
    git commit -m "A: бутстрап — зависимости, контракт, load_sql на реальной выгрузке, тесты, TECH.md, setup.sh"
    git pull --rebase && git push
    ```
12. **Отчёт мне** (≤ 15 строк): что сделано, результат `pytest`, сводка `deals.parquet`, что сказать Islom и Shahriyor (ссылка на репо + их строка из `00-razdelenie.md` §4). Дальше **жди**: следующий шаг — `docs/team/prompt-A-lead.md`, Шаг 1 (скрапер), начну его сам фразой из §4.
