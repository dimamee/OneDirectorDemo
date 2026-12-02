### 2026-12-02 23:10 · C · старт сессии
- Прочитал CLAUDE.md, auto-mode.md, prompt-C-frontend.md; TECH.md у C ещё нет, шаги не начаты.
- git log: 92a4fc3 (A: автономный режим). pipeline/api.py ещё нет → работаю на моке.
- Дальше: Шаг 0 «мок + data_api».


### 2026-12-02 23:11 · C · Шаг 0 «мок + data_api» — готово
- Сделано: app/mock_api.py (seed=42, 15 групп, все 5 полос), app/data_api.py (USING_MOCK, заглушка справки)
- Проверка: pytest 7 passed; selfcheck мока и data_api ок
- Решил сам: справка без brief.api → None (как в промпте), не делаю свой шаблон, чтобы не дублировать зону B
- Дальше: дизайн (config.toml, ui.py) + навигация + экран 1 «Очередь»

### 2026-12-02 23:12 · C · Шаг 1 «дизайн + навигация + Очередь недели» — готово
- Сделано: .streamlit/config.toml, app/ui.py (CSS, band_badge, money, pct, disclaimer), app/main.py (5 разделов), app/pages_/queue.py
- Проверка: pytest 15 passed; AppTest: 10 строк, слайдер 5 → 5 строк, «Открыть карточку» → карточка
- Коммит: предыдущий — 3c8eb0f
- Решил сам: навигация через st.radio + nav_to (не st.navigation): радио из 5 пунктов прямо по промпту
- Дальше: Шаг 2 «Карточка группы»
