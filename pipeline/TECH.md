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
| pairs | — | — | — |
| features | — | — | — |
| rules | — | — | — |
| model | — | — | — |
| groups | — | — | — |
| api | — | — | — |

## Как запустить и проверить
`python -m pipeline.synth [--seed 42] [--selfcheck]` · `pytest -q tests/test_pipeline*.py`

## Результаты / метрики
synth (seed 42): 3 535 лотов, 835 фирм, 54 положительные пары + 33 пары-ловушки с метками. Файлы: `data/out/synth_deals.parquet`, `synth_bids.parquet`, `synth_labels.parquet` (pair_id, synth_type, group_key, label, is_trap, has_registry_link, n_joint), `registry.csv` (firm_inn, person_id, role, address, date_from, date_to, confirmed).

## Ограничения и известные проблемы
- В синтетике у половины положительных групп общий учредитель в реестре (`confirmed=True`); тёзки — `confirmed=False` (P1′); брокер — 30 фирм с общим адресом.
- Пары `holding` и `broker` почти не пересекаются в лотах, поэтому меток у них мало.
- Реальные связи реестра (`registry.csv`) утром добавляются вручную.

## Статус шагов
- Шаг 2 synth — готово (тесты `tests/test_pipeline_synth.py` зелёные).
- pairs, features, rules, model, groups, api — не начат.
