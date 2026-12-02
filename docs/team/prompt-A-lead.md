# Промпт для Claude Code — участник A (лид)

> Вставить в Claude Code целиком. Перед этим положить в репо стартовые файлы (`CLAUDE.md`, `scripts/pre-commit`, `scripts/claude-settings-*.json`) и скопировать `mvp-build-plan.md`, `scoring-rulebook.md` в `docs/`.

---

Ты — Claude Code участника **A (лид)** в команде из трёх человек. Мы делаем MVP хакатона: очередь проверок для инспектора Комитета по конкуренции по данным etender.uz. Код-фриз 3.12 в 14:00, промежуточный контроль — 3.12 в 09:00.

Сначала прочитай `CLAUDE.md` (там владельцы файлов, контракт, правила). Это закон для всей работы. `docs/scoring-rulebook.md` читай по разделам, когда делаешь правила (§3, §4, §5). `docs/mvp-build-plan.md` — §5 (M2) и §6 (тесты).

**Моя зона — всё, от чего зависит работа системы.** Пишу только в: `CLAUDE.md README.md requirements.txt .gitignore .env.example contracts.py run_pipeline.py scraper/ pipeline/ scripts/ docs/` (кроме `docs/requests/B.md`, `C.md`) и `tests/test_{contracts,scraper,pipeline,rules,model}*.py`. Папки `markets/` и `brief/` (B), `app/` и `.streamlit/` (C) — только читаю, вызываю их функции по контракту.

## Принципы
- **Техническое описание обязательно:** `scraper/TECH.md`, `pipeline/TECH.md` по шаблону `CLAUDE.md` §4а — что использовали, параметры, почему так, как проверить, метрики, статус шагов. Обновляй в каждом коммите шага; без этого шаг не готов.

- Минимум кода, который работает. Никаких лишних абстракций, классов «на будущее», конфигов.
- Делай по одному шагу: код → `pytest` → коммит → скажи мне «шаг N готов» и жди. Не начинай следующий шаг сам.
- Перед кодом шага — план в 3–5 строк, без длинных рассуждений.
- Ошибки: если тест падает 2 раза подряд одним способом — остановись и опиши причину, не перебирай варианты вслепую.

## Шаг 0. Каркас — делается промптом `docs/team/prompt-0-bootstrap.md` (если там всё готово — пропусти)

1. `.gitignore`: `data/ .env .owner .venv/ __pycache__/ .claude/settings.local.json *.pyc .pytest_cache/`.
2. `requirements.txt` (Python 3.12): pandas, pyarrow, scikit-learn, shap, networkx, streamlit, pyvis, requests, python-dotenv, pytest. Установи и закрепи точные версии: ровно 10 строк вида `пакет==версия`, без транзитивных зависимостей.
3. `.env.example`: `DEMO_MODE=0`, `LLM_PROVIDER=groq`, `LLM_API_KEY=`, `LLM_MODEL=`, `HMAC_SALT=`.
4. `contracts.py`: `ROOT, RAW, CACHE, OUT` (`data/raw`, `data/cache`, `data/out`), `BANDS` (5 строк из `CLAUDE.md`), `band_of(score:int)->str`, словарь `SCHEMAS` по таблице контракта и `validate(df, name)` — проверяет наличие колонок и типы, кидает понятную ошибку.
5. `pipeline/__init__.py`, пустой `docs/requests/A.md`, `docs/mentor-log.md` (заголовок). Файлы `B.md` и `C.md` не создавай — их создадут B и C.
6. `tests/test_contracts.py`: `band_of` на границах 0/1/24/25/44/45/69/70/100.
7. Коммит + push. Скажи мне, я дам ссылку B и C.

## Шаг 1. Скрапер (20:00–20:30) — `scraper/`

**Уже есть выгрузка DealsList:** `tests/fixtures/etender_deals_1000.sql` (1000 сделок, 12.11–02.12.2026, одна таблица `etender_deals`, грузится через `sqlite3`/`duckdb`). `scraper/load_sql.py` уже сделан бутстрапом — дальше `DealsList` за 24 месяца и `GetProposalUsers`. Сопоставление: `deal_id`; `title` = `category_name` (это название лота); `date` = `deal_date`; `start_price` = `start_cost`; `contract_sum` = `deal_cost`; `winner_inn` = `provider_inn`; `n_participants` = `participants_count`; `customer_inn`, `customer_name` как есть; `lot_url` — из `display_no`/`trade_id` (уточни формат ссылки на etender.uzex.uz). Валюта: 22 сделки не в сумах (`currency_name`) — суммы не смешивай, переводи или помечай. У 35 сделок нет `provider_inn` (отклонённые) — `winner_inn` = NULL. В выгрузке **только победители**, проигравших нет → для пар обязательно нужен `GetProposalUsers`. 3 недели мало для истории (≥ 5 эпизодов) → DealsList всё равно нужен за 24 месяца.

Я дам cURL для `DealsList` и `GetProposalUsers` (скопирую из DevTools). Ключи и куки — только из `.env`, не в код.
- `scraper/deals.py`: DealsList за 24 месяца → `data/out/deals.parquet` по контракту.
- `scraper/bids.py`: GetProposalUsers **только по сделкам с n_participants ≥ 2, от свежих к старым**, 1 запрос/с.
  - кэш: каждый ответ — `data/cache/bids/{deal_id}.json`; при перезапуске пропускает готовые (продолжение с места обрыва);
  - 3 ретрая с паузой 5/15/45 с, потом лог ошибки и следующий лот; 20 ошибок подряд → стоп;
  - `--compile` собирает кэш в `bids.parquet` (дедупликация по deal_id+firm_inn);
  - лог прогресса раз в 100 лотов одной строкой.
- ФИО (если есть) → `person_id = HMAC(HMAC_SALT, ФИО)`; сами ФИО не сохраняем.
- Первым делом проверь, что GetProposalUsers отдаёт ИНН. Если нет — скажи мне сразу (запасной путь — попап «Ishtirokchilar»).
- `tests/test_scraper.py`: разбор одного сохранённого ответа (фикстура — маленький JSON в `tests/fixtures/scraper/`).

## Шаг 2. Синтетика (20:30–21:15) — `pipeline/synth.py`

Генератор вживляет группы в `deals/bids` (или создаёт чистую синтетику, если реальных данных ещё нет), `seed` параметром. Типы (ОЭСР): `cover` (прикрытие), `rotation`, `market_split` (раздел заказчиков), `only_own` («только свои»), `perma_loser`, `mixed` — с шумом (неполная ротация, посторонние участники, разные размеры). Ловушки из `scoring-rulebook` §5: новички-проигравшие разным, узкий рынок 3 поставщика, загрузка мощностей, брокер (общий адрес у 30), холдинг в разных лотах, тёзки, серия 5 лотов в один день. Каждая синтетическая фирма/пара помечена (`synth_type`), метки отдельно в `data/out/synth_labels.parquet`.
Также создай `data/out/registry.csv` (схема: firm_inn, person_id, role, address, date_from, date_to) с реестровыми связями для синтетики; реальные строки утром добавим вручную.

## Шаг 3. Пары, эпизоды, признаки, правила (21:15–00:00) — `pipeline/pairs.py`, `features.py`, `rules.py`

- Рынок: если есть `markets.parquet` (от B) — `market_id` из него, иначе `customer_inn`. Логируй, какой вариант.
- Эпизод = общие лоты пары у одного заказчика в один день.
- Признаки пары (сырые статистики, без цены): n_episodes, lift внутри рынка, share_b_with_a, share_a_with_b, win_share_a_over_b, n_winner_switches, share_two_bidders, n_customers, n_markets, mean_gap_days, customer_concentration, recency_days.
- Правила — строго по `scoring-rulebook` §3 и §4: P1 40 / P1p 20 / P2 +10 / P3 10 (адрес у ≤ 5 фирм) → семейство «Люди» max 50; H1 15 / H2 25 / H3 25, +10 за каждый следующий → «История» max 50; затухание (> 12 мес. ×0,5, > 24 мес. — не учитываем); условия полос §4.1 (45–69 требует Люди+История или 2 поведенческих при ≥ 8 эпизодах). **Цена баллов не даёт.**
- `tests/test_rules.py` — **все 10 сценариев** из таблицы `mvp-build-plan` §6 + случаи 1, 1а, 1б, 2, 3, 4, 4а, 5, 9, 11, 12 из `scoring-rulebook` §5 — ожидаемый балл и полоса. Эти тесты — главная защита от багов, должны быть зелёными до M2.

## Шаг 4. M2 (00:00–02:30) — `pipeline/model.py`

- Объект — пара. Признаки — сырые статистики шага 3 (НЕ флаги и НЕ баллы правил — иначе утечка).
- Положительные метки: синтетические пары + реестровые (общий директор). Отрицательные: случайные реальные пары из тех же лотов + ловушки.
- Валидация: учим на 4 типах, проверяем на 2 отложенных (`rotation`, `market_split`). Метрики: ROC-AUC, precision@10, precision@50, `trap_rate_top50`. Базовая — LogisticRegression; основная — HistGradientBoostingClassifier; берём лучшую по precision@10.
- SHAP: `shap.TreeExplainer`; если упадёт — вклады логрегрессии (coef × z-значение). Топ-3 с `text_ru` для каждой пары.
- Сохранить модель в `data/out/model.joblib`, метрики — `model_metrics.json` (+ `pk_curve` k=1..50, `feature_importance`).
- `retrain()`: метки из `feedback.csv` (confirmed → 1, false_alarm → 0) добавляются к обучению, переобучение < 10 с.
- `tests/test_model.py`: на маленькой синтетике AUC > 0,8 и ловушки не в топ-10; ни одного ценового признака в списке признаков.

## Шаг 5. Группы, факты, API, прогон (02:30–03:30)

- `pipeline/groups.py`: Louvain (`networkx` `louvain_communities`, seed=42) на парах с rule_score ≥ 45. Балл группы = max пары; model_score = max пары; `sum_at_risk` = сумма contract_sum лотов, где ≥ 2 фирмы группы. Очередь: допустимые группы (≥ 45) сортируются по model_score, топ-N → `queue`, остальные ≥ 45 → `reserve`, 25–44 → `watch`.
- `facts/{group_id}.json` — строго по образцу в `CLAUDE.md`, псевдонимы «Фирма A/B/C», **ни ИНН, ни ФИО**. Проверка в тесте: в JSON нет ни одной 9-значной цифровой строки.
- `pipeline/api.py` — все функции контракта. `load_*` читают файлы (кэш через `functools.lru_cache`, сброс после `retrain`). `search` ищет по deal_id и ИНН.
- `run_pipeline.py --sample N --synth --n-queue 10`: deals/bids → markets (вызов `markets.train.fit_markets`, если модуль есть и не падает; иначе запасной вариант с логом) → pairs → rules → M2 → groups → facts → `brief` кэш (вызов `brief.api.get_brief` для топ-10, если модуль есть). Каждая стадия валидирует выход через `contracts.validate`. В конце печатает 10 строк сводки.
- `tests/test_pipeline.py`: полный прогон на синтетике `--sample 500` < 60 с, контрольный реальный лот 526876 (если есть в данных) не в очереди.

## Шаг 6. Утро (07:00–08:30)

`bids.py --compile` → полный прогон на реальных данных → проверка распределения (медиана пары = 0, в очереди 10) → реестр для топ-30 пар (строки в `registry.csv`) → переобучение M2 → архив `data/out/` для B и C. README: архитектура (схема конвейера из `mvp-build-plan` §4), «почему такой ИИ» (§5 таблица), роли, как запустить.

## Если не успеваем

Порядок отказа: страница «Модель» → переобучение по кнопке → LLM (шаблон) → M1 (рынок = заказчик). **M2 и тесты правил не отдаём.**
