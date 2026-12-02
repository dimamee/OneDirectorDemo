# Запросы C (Shahriyor) к A и B

## К A — `pipeline/api.py` (2026-12-02, ночь)
Интерфейс готов на моке `app/mock_api.py` и сам переключится на `pipeline.api`, когда `import` пройдёт и `ready()` вернёт `True`. Что интерфейс ждёт (как в CLAUDE.md §6, проверено тестами на моке):
1. `ready()` → `True` только когда в `data/out/` есть groups/pairs/facts — иначе экран покажет ДЕМО-данные.
2. `load_queue(n)` — колонки ровно `group_id, rank, rule_score, band, model_score, families, n_episodes, sum_at_risk, status`; `status` ∈ queue/reserve/watch (в UI → «В очереди / Резерв / Наблюдение»).
3. `load_group(gid)` — ключи `group, firms, edges, signals, shap_top3, market, legal_explanations, discount_context, lots, facts`.
   - `signals[*].law` — строка нормы («ЗРУ-850 ст. 29»), выводится жирно.
   - `market` — `keywords: list[str]`, `n_active_suppliers: int`.
   - `discount_context` — `pair_avg_pct`, `customer_avg_pct` в процентах (0.8 = «0,8 %»).
   - `lots.lot_url` должен заканчиваться номером лота — номер берётся из URL как текст ссылки.
   - Неизвестный `group_id` → исключение (UI покажет «Не удалось загрузить данные группы»).
4. `search(q)` — пустой/несуществующий запрос → пустой DataFrame с колонками, не исключение. `group_id` может быть `None`.
5. `retrain()` → `{"metrics": {...}, "moved": [{"group_id","old_rank","new_rank"}]}`; после него UI сбрасывает `st.cache_data`.

## К B — `brief/api.py`
`get_brief(group_id, facts)` → `{"ru","uz","source"}` или `None`. Пока модуля нет, карточка пишет «Справка ещё не готова». Текст выводится как markdown, 18 px.
