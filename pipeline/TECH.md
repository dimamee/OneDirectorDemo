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
| features | `pipeline/features.py`, pandas | n_episodes, n_eff (затухание: >12 мес. ×0,5, >24 мес. не учитываем), share_a/b_with_*, lift = эпизоды / ожидание при независимости внутри рынка, wins_a/b, n_switches vs ожидание, share_two_bidders, n_pair_only_lots, n_customers/markets, mean_gap_days, customer_concentration, recency_days | Только сырые статистики, без цены и без флагов правил (иначе утечка в M2) |
| rules | `pipeline/rules.py` | P1 40, P1′ 20, P3 10 (адрес у ≤ 5 фирм), P2 +10 к P1; H1 15, H2 25, H3 25, +10 за следующий; семейства ≤ 50; полосы по §4.1 | Строго по `scoring-rulebook` §3–§4, цена баллов не даёт. Отступление: пара с H1 + (H2 или H3) и ≥ 10 эпизодов получает «Историю» не ниже 45 (для одной пары H2 и H3 несовместимы, сумма была бы 35) |
| model | — | — | — |
| groups | — | — | — |
| api | — | — | — |

## Как запустить и проверить
`python -m pipeline.synth [--seed 42] [--selfcheck]` · `python -m pipeline.pairs --source synth|real|both` · `pytest -q tests/test_pipeline*.py`

## Результаты / метрики
synth (seed 42): 3 535 лотов, 835 фирм, 54 положительные пары + 33 пары-ловушки с метками. pairs (синтетика, 4 222 пары, ~15 с): положительные пары — 25 «Требует проверки», 8 «Приоритет», 4 «Наблюдение», 16 «Фон», 1 «Нет признаков»; ловушек и фоновых пар в очереди (≥ 45) — 0. Файлы: `data/out/synth_deals.parquet`, `synth_bids.parquet`, `synth_labels.parquet` (pair_id, synth_type, group_key, label, is_trap, has_registry_link, n_joint), `registry.csv` (firm_inn, person_id, role, address, date_from, date_to, confirmed).

## Ограничения и известные проблемы
- В синтетике у половины положительных групп общий учредитель в реестре (`confirmed=True`); тёзки — `confirmed=False` (P1′); брокер — 30 фирм с общим адресом.
- Пары `holding` и `broker` почти не пересекаются в лотах, поэтому меток у них мало.
- Положительные пары без реестра дают ≥ 45 только если H1 + H2/H3 при ≥ 10 эпизодов; пары вида B–C в «прикрытии» (оба проигрывают A) ловит группа через пары с A.
- Реальные связи реестра (`registry.csv`) утром добавляются вручную.

## Статус шагов
- Шаг 2 synth — готово (тесты `tests/test_pipeline_synth.py` зелёные).
- Шаг 3 pairs, features, rules — готово (`tests/test_rules.py` 14 сценариев, `tests/test_pipeline_pairs.py`).
- model, groups, api — не начат.
