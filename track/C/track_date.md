### 2026-12-02 23:10 · C · старт сессии
- Прочитал CLAUDE.md, auto-mode.md, prompt-C-frontend.md; TECH.md у C ещё нет, шаги не начаты.
- git log: 92a4fc3 (A: автономный режим). pipeline/api.py ещё нет → работаю на моке.
- Дальше: Шаг 0 «мок + data_api».


### 2026-12-02 23:11 · C · Шаг 0 «мок + data_api» — готово
- Сделано: app/mock_api.py (seed=42, 15 групп, все 5 полос), app/data_api.py (USING_MOCK, заглушка справки)
- Проверка: pytest 7 passed; selfcheck мока и data_api ок
- Решил сам: справка без brief.api → None (как в промпте), не делаю свой шаблон, чтобы не дублировать зону B
- Дальше: дизайн (config.toml, ui.py) + навигация + экран 1 «Очередь»
