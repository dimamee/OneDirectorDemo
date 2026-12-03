# pipeline — техническое описание
Владелец: A, Dilmurod Yorqinov · обновлено: 2026-12-02

Каркас; общие пути, полосы и схемы — `contracts.py`.

## Назначение
Из deals/bids → пары → признаки → правила → модель M2 → группы → API для интерфейса.

## Вход → выход
См. CLAUDE.md §6.

## Что использовали и почему
| Компонент | Библиотека / метод | Ключевые параметры | Почему так (и что отвергли) |
|---|---|---|---|
| synth | `numpy` + `pandas`, `pipeline/synth.py` | seed=42; фон 60 заказчиков / ~3000 лотов; 6 типов групп × 3 (cover, rotation, market_split, only_own, perma_loser, mixed) и ловушки (newcomers, narrow_market, capacity, broker, holding, namesakes, series) | Свои данные с известными метками: на реальных проигравших ИНН нет. Фирмы `S########`, отдельные файлы `synth_*`, чтобы не смешивать с реальными `deals/bids` |
| pairs | `pipeline/pairs.py` | пары из общих лотов, мин. 2 эпизода; `market_id` из `markets.parquet` (B) или `customer_inn`; `--source real\|synth\|both` | Эпизод = лоты одного заказчика за один день (серия из 5 лотов = 1 эпизод) |
| features | `pipeline/features.py`, pandas | n_episodes, n_eff (затухание: >12 мес. ×0,5, >24 мес. не учитываем), share_a/b_with_*, lift = эпизоды / ожидание при независимости внутри рынка, wins_a/b, n_switches vs ожидание, share_two_bidders, n_pair_only_lots, n_customers/markets, mean_gap_days, customer_concentration, recency_days | Только сырые статистики, без цены и без флагов правил (иначе утечка в M2). Рынок для lift = заказчик × категория M1: с одной лишь категорией (8 кластеров на 60 заказчиков) lift раздувался до 50, ловушки шли в очередь, precision@10 падал 1.0 → 0.7 |
| rules | `pipeline/rules.py` | P1 40, P1′ 20, P3 10 (адрес у ≤ 5 фирм), P2 +10 к P1; H1 15, H2 25, H3 25, +10 за следующий; семейства ≤ 50; полосы по §4.1 | Строго по `scoring-rulebook` §3–§4, цена баллов не даёт. Отступление: пара с H1 + (H2 или H3) и ≥ 10 эпизодов получает «Историю» не ниже 45 (для одной пары H2 и H3 несовместимы, сумма была бы 35) |
| model | `pipeline/model.py`: sklearn `LogisticRegression` (база) и `HistGradientBoostingClassifier` (основная), `shap.TreeExplainer` | признаки = только `FEATURES` (сырые статистики, без цены и без баллов/флагов правил); `class_weight=balanced`, `random_state=42`; учим на cover/only_own/perma_loser/mixed, проверяем на отложенных rotation и market_split + половине отрицательных; лучшая по precision@10 | Флаги правил в признаках дали бы утечку. Вклады: SHAP, при ошибке — coef × z логрегрессии. Отметки инспектора (`feedback.csv`) добавляются с весом 5 |
| groups | `pipeline/groups.py`, `networkx.community.louvain_communities` | seed=42; сильные группы — пары ≥ 45, слабые (25–44) — среди фирм вне сильных; ранг: model_score (до 2 знаков) → балл → сумма под риском; очередь = топ-N, остальные ≥ 45 — резерв, прочие — наблюдение; «ложная тревога» → наблюдение | `sum_at_risk` = договоры лотов, где ≥ 2 фирм группы (только «Сум»). Факты `facts/G##.json` — псевдонимы «Фирма A», без ИНН/ФИО, без запрещённых слов |
| analytics | `pipeline/analytics.py`, `pipeline/dashboard.py` (Streamlit + Altair, без новых зависимостей) | KPI: охват данных, конкуренция (одна/две заявки, скидка — контекст), концентрация, воронка выявления (реальные пары отдельно от синтетики), очередь, модель, отметки инспектора | Без названий фирм и ИНН. `streamlit run pipeline/dashboard.py`; встроить в интерфейс: `from pipeline.dashboard import render; render()` |
| api | `pipeline/api.py` (контракт §6), `run_pipeline.py` | кэш `lru_cache`, сброс после `retrain`; источник данных — `data/out/run_meta.json`; `retrain()` пересчитывает model_score и ранги, состав групп не меняется | Интерфейс (C) подключается к `pipeline.api`, когда `ready()` = True |

## Как запустить и проверить
Реестр реальных фирм: `python -m pipeline.registry` → `data/out/registry_todo.csv` (топ-30 реальных пар с известными ИНН) → заполнить (person_id, role, address, date_from, date_to, confirmed) → сохранить как `data/out/registry_real.csv` → `python run_pipeline.py`.
`python -m pipeline.synth [--seed 42] [--selfcheck]` · `python -m pipeline.pairs --source synth|real|both` · `python -m pipeline.model [--selfcheck]` · `python run_pipeline.py [--source auto|real|synth|both] [--sample N] [--n-queue 10]` · `pytest -q tests/test_pipeline*.py`

## Результаты / метрики
synth (seed 42): 3 535 лотов, 835 фирм, 54 положительные пары + 33 пары-ловушки с метками. pairs (синтетика, 4 222 пары, ~15 с): положительные пары — 25 «Требует проверки», 8 «Приоритет», 4 «Наблюдение», 16 «Фон», 1 «Нет признаков»; ловушек и фоновых пар в очереди (≥ 45) — 0. model (отложенные rotation + market_split, 2026-12-03): HGB ROC-AUC 0.998, precision@10 1.00, precision@50 0.54 (потолок: в тесте 27 положительных пар), trap_rate_top50 0.18; логрегрессия: AUC 0.995, precision@10 0.70, precision@50 0.42, trap_rate_top50 0.16 (на синтетике задача лёгкая — разница между моделями в верхушке очереди, а не в AUC); обучаем и проверяем только на синтетических парах (n_train = n_test = 2 111), реальные пары без отметки инспектора в обучение не входят (иначе «нет метки» читалось бы как «не сговор»). Топ признаков: lift, share_a_with_b, mean_gap_days, wins_a, share_b_with_a. Обучение + оценка ≈ 2 с. run_pipeline --synth (2026-12-03): 4 222 пары, 48 групп (очередь 10, резерв 5, наблюдение 33), медиана балла пары 0, прогон ≈ 18 с; в очереди только положительные типы синтетики (rotation 3, market_split 3, perma_loser 3, only_own 2, cover 2, mixed 2), ловушек нет. Файлы: `data/out/synth_deals.parquet`, `synth_bids.parquet`, `synth_labels.parquet` (pair_id, synth_type, group_key, label, is_trap, has_registry_link, n_joint), `registry.csv` (firm_inn, person_id, role, address, date_from, date_to, confirmed).

## Ограничения и известные проблемы
- В синтетике у половины положительных групп общий учредитель в реестре (`confirmed=True`); тёзки — `confirmed=False` (P1′); брокер — 30 фирм с общим адресом.
- Пары `holding` и `broker` почти не пересекаются в лотах, поэтому меток у них мало.
- Группы помечены `synthetic` (есть фирма `S########`); интерфейс должен показывать плашку «ДЕМО: синтетические данные». На реальных данных (2026-12-03, 1 226 пар) выше «Наблюдения» нет ни одной пары, лучшая — 35 баллов.
- Положительные пары без реестра дают ≥ 45 только если H1 + H2/H3 при ≥ 10 эпизодов; пары вида B–C в «прикрытии» (оба проигрывают A) ловит группа через пары с A.
- Метрики M2 — на синтетике, которую генерируем мы же: ROC-AUC ≈ 1 говорит, что схемы различимы, а не о качестве на реальных данных. Реальных меток нет, на реальных парах модель только ранжирует; реальные пары в обучении — только с отметкой инспектора (вес 5).
- У финальной модели (обучена на всех типах) оценки положительных пар насыщены ≈ 1.0; порядок внутри очереди дальше решают правила и сумма под риском.
- «Ложная тревога» убирает группу из очереди (в «наблюдение»), «подтверждено» усиливает пары группы при переобучении (вес 5). `need_data` ничего не меняет.
- `--sample N` — число фоновых лотов синтетики; на реальных данных выборки нет.
- `markets.train` (B) и `brief.api` (B) вызываются, если модули есть; иначе `market_id = customer_inn` и справки пропускаются (в логе).
- Реальные связи реестра (`registry.csv`) утром добавляются вручную.

## supplier — индекс поставщика (`pipeline/supplier.py`)
Индекс S 0–100 по `docs/supplier-rating-spec.md` §5: `S = 100·Σ wᵢfᵢ / Σ wᵢ` по доступным признакам. Вход: deals, bids, (markets, registry, bid_prices). Выход: `data/out/suppliers.parquet` (firm_inn, n_part, wins, f1–f8, S, confidence, band, top_b, loss_top, co_top, b1).
- f1 `cover` = `(1 − wins/n_part) · f2_adj · [n_part ≥ 5] · [co_top ≥ 3]`, при 0 проигрышей = 0; без сглаживания. f2 = max проигрышей одному победителю / все проигрыши, сглаживание k=5 к медиане по рынку; в балл не входит (w=0), хранится для объяснения.
- Веса: f1 .25, f2 0, f3 .15, f4 .15, f5 .15, f6 .05, f7 .15, f8 .05 (сумма 0.95, нормировка по доступным). f7 — только если фирма есть в реестре, f8 — только при `bid_prices` (≥ 3 проигранных лота).
- B1 (`b1`) берёт `top_b`/`loss_top` оттуда же, что f1. Объяснение f1 — `explain_f1` (ru/uz).
- API: `pipeline.api.load_supplier(inn)` → dict (S, band, confidence, f1–f8, b1, top_partner, explanation_f1) или None, если нет `suppliers.parquet` / фирмы.
- `run_pipeline.py` вызывает `compute_index` после групп и пишет `suppliers.parquet`.
- Запуск: `python -m pipeline.supplier --source real|synth|both`; тесты `tests/test_pipeline_supplier.py`.
- Прогон 2026-12-03: synth — 835 фирм, 12 в высокой полосе; real — 3 201 фирма, с баллом 378 (остальные < 5 участий), высокая полоса 33, B1 — 32. Ограничение: `f9`, пояснения для f3–f8 не сделаны; лота 526876 нет в кэше (тест пропущен).

## Статус шагов
- Шаг 2 synth — готово (тесты `tests/test_pipeline_synth.py` зелёные).
- Шаг 3 pairs, features, rules — готово (`tests/test_rules.py` 14 сценариев, `tests/test_pipeline_pairs.py`).
- Шаг 4 model — готово (`tests/test_model.py`, `--selfcheck`).
- Шаг 5 groups, facts, api, run_pipeline — готово (`tests/test_pipeline.py`).
- Шаг 6 (реальные данные, реестр топ-30, архив) — после завершения сбора участников.
- supplier (индекс поставщика, f1–f8) — готово.
