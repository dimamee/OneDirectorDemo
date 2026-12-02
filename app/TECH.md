# app — техническое описание
Владелец: C, Shahriyor · обновлено: 2026-12-02 23:17

## Назначение
Streamlit-интерфейс инспектора: очередь групп с признаками, карточка группы, лоты, поиск по жалобе, страница модели.

## Вход → выход
- `app/data_api.py` — единая точка: `pipeline.api` (если импортируется и `ready()`), иначе `app/mock_api.py`; флаг `USING_MOCK`. Справка: `brief.api.get_brief`, иначе заглушка → `None`.
- Функции и структуры — ровно по CLAUDE.md §6 (`ready, load_queue, load_group, search, record_feedback, retrain, load_model_page`).

## Что использовали и почему
| Компонент | Библиотека / метод | Ключевые параметры | Почему так (и что отвергли) |
|---|---|---|---|
| mock_api | random.Random, pandas | seed=42, 15 групп, 2–5 фирм, 3–12 лотов | детерминированно, без файлов; не ждём A |
| data_api | try-import + ready() | — | переключение на реальные данные без правок кода |
| тема | .streamlit/config.toml | light, primary #1554F6 | высокий контраст для проектора |
| ui | CSS через st.markdown | база 18 px, h1 34 px, кнопки ≥ 48 px, мин. 15 px | крупно и читаемо; без своего JS |
| навигация | st.radio в сайдбаре, session_state page/nav_to/group_id | 5 разделов | проще st.navigation; переход «Открыть» через nav_to + rerun |
| кэш | st.cache_data | load_queue, load_group | экраны не дёргают API повторно; сброс после retrain |
| очередь | st.dataframe + ProgressColumn | 5–30 строк, высота под все строки | встроенный компонент, без AgGrid |
| граф | pyvis 0.3.2 → st.iframe | cdn_resources=in_line, forceAtlas2Based, stabilization 400 итераций, затем physics:false | vis встроен в HTML → работает без сети; внешние ссылки шаблона вырезаем; st.components.v1.html устарел в 1.68 |
| граф (фолбэк) | st.dataframe пар | — | если pyvis упал — таблица пар (порядок отказа из промпта) |
| SHAP | st.progress + подпись | нормировка на максимум топ-3 | без графиков-библиотек, крупно |
| лоты | st.dataframe + LinkColumn | текст ссылки = номер лота (regex по lot_url), даты ДД.ММ.ГГГГ | клик ведёт прямо на etender |
| по жалобе | st.form + text_input | поиск по Enter или кнопке; результат — пары с бейджем полосы | форма не перезапускает поиск на каждый символ |
| модель | st.metric ×4, st.line_chart, dataframe + ProgressColumn | precision@k по k; важность отсортирована | bar_chart(horizontal) мелкий на проекторе — таблица крупнее |
| отметка | 3 кнопки, цвет через .st-key-fb_* CSS | зелёная / серая / синяя, высота 64 px | Streamlit не даёт цвет кнопки параметром |

## Как запустить и проверить
```
python -m app.mock_api      # selfcheck мока
python -m app.data_api      # selfcheck точки данных
streamlit run app/main.py   # интерфейс
pytest -q tests/test_app*.py
```

## Результаты / метрики
- Мок: 15 групп, полос в очереди ≥ 4.
- pytest tests/test_app*.py: 19 passed.
- Мок-метрики (не реальные!): ROC-AUC 0,91, P@10 0,90, P@50 0,78, ловушки 4 %.

## Ограничения и известные проблемы
- Граф: подписи крайних узлов иногда обрезаются краем рамки (vis fit считает по узлам).
- `pipeline/api.py` и `brief/api.py` ещё нет → интерфейс на моке, справка «ещё не готова».

## Статус шагов
- Шаг 0 «мок + data_api» — готово
- Шаг 1 «дизайн + навигация + Очередь недели» — готово
- Шаг 2 «Карточка группы» — готово
- Шаг 3 «Лоты группы» — готово
- Шаг 4 «По жалобе» — готово
- Шаг 5 «Модель» — готово
