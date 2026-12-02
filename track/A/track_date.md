# Журнал A (Dilmurod)

### 2026-12-03 01:10 · A · Шаги 1–5 — готово
- Сделано: scraper/deals.py (9 099 сделок за 6 мес.), scraper/bids.py (3 000 сделок, 8 984 участия, ИНН у 71 %), pipeline/synth, features, rules, pairs, model (M2), groups, api, run_pipeline, README, setup.sh под Windows.
- Проверка: pytest без tests/test_app.py — 125 passed; run_pipeline на реальных данных ≈ 27 с.
- Решил сам: lift считаем внутри заказчик × категория M1 (грубые рынки B раздували lift); пол 45 для пар с H1 + H2/H3 при ≥ 10 эпизодов.
- Результат на реальных данных: 1 226 реальных пар, выше «Наблюдения» нет ни одной (макс. 35); очередь — только синтетика, группы помечены synthetic.
- Блокеры / нужно от людей: реестр реальных фирм (orginfo без директоров, stat.uz 403, my.gov.uz — капча); два теста C падают и пишут в data/out (запрос в docs/requests/A.md).
- Дальше: реестр для 5–10 реальных пар вручную (data/out/registry_todo.csv → registry_real.csv), затем run_pipeline.py и архив data/out/ для B и C.
