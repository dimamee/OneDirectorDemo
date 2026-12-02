# scraper — техническое описание
Владелец: A, Dilmurod Yorqinov · обновлено: 2026-12-02

## Назначение
Превращает выгрузку etender (DealsList) в `data/out/deals.parquet` по контракту §6. Дальше — скрапер 24 мес. и участники лотов.

## Вход → выход
`tests/fixtures/etender_deals_1000.sql` → `data/out/deals.parquet`: deal_id, lot_url, customer_inn, customer_name, title, date, start_price, contract_sum, winner_inn, n_participants + доп.: currency, trade_id, deal_status.

## Что использовали и почему
| Компонент | Библиотека / метод | Ключевые параметры | Почему так (и что отвергли) |
|---|---|---|---|
| Чтение SQL | `sqlite3` (stdlib), `:memory:` + `executescript` | таблица `etender_deals` | Без лишних зависимостей; DuckDB отвергнут |
| Маппинг | `lot_url`=`https://etender.uzex.uz/lot/{trade_id}`; `title`=`category_name`; `date`=`deal_date`; `start_price`=`start_cost`; `contract_sum`=`deal_cost`; `winner_inn`=`provider_inn`; `n_participants`=`participants_count` | ИНН — строки | Суммы не в сумах не конвертируем (колонка `currency`, агрегируем только «Сум») |

## Как запустить и проверить
`python -m scraper.load_sql` · `python -m scraper.load_sql --selfcheck` · `pytest -q tests/test_scraper.py`

## Результаты / метрики
Фикстура: 1000 сделок, 12.11–02.12.2026, 343 заказчика, 583 поставщика, 35 без победителя (NULL), 22 сделки не в сумах. Только победители — проигравших нет, поэтому нужен `GetProposalUsers`.

## Ограничения и известные проблемы
- `lot_url` (`/lot/{trade_id}`) проверен 2026-12-02 в браузере: страница лота 526911 открывается без входа.
- `GetProposalUsers/{trade_id}` на завершённых сделках (526911, 526893, 520000; по 2 участника в выгрузке) вернул 200 и `[]`; страница лота участников не показывает и этот метод не вызывает (грузит `GetTrade/{id}/0`). ИНН участников пока не подтверждены — запасной путь: попап «Ishtirokchilar».
- Нет проигравших участников → `bids.parquet` пока не собрать.

## Статус шагов
- Шаг 0 — готово (load_sql, тесты).
- Шаг 1 (DealsList 24 мес., GetProposalUsers) — не начат.
