# Запуск проекта (для B и C)

Быстрая памятка: как получить код, данные, запустить интерфейс, дашборд и тесты. Правила зон, контракт и Git — в `CLAUDE.md`.

## 1. Первый раз (один раз)

```bash
git clone https://github.com/dimamee/OneDirectorDemo.git ai-hack && cd ai-hack
bash scripts/setup.sh B        # своя роль: B (Islom) или C (Shahriyor)
source .venv/bin/activate      # Windows (Git Bash): source .venv/Scripts/activate
```

- **Windows:** только Git Bash, клонировать с `git clone -c core.autocrlf=false ...`. Пошагово для Claude Code — `docs/team/prompt-C-windows-setup.md`.
- Скрипт ставит зависимости, роль (`.owner`), хук, настройки Claude Code и `.env`. Проверка: `cat .owner` должно показать вашу букву.
- Дальше каждый день: `git pull --rebase` перед работой, `source .venv/bin/activate`.

## 2. Данные (`data/out/`, в git не хранятся)

`data/` не коммитится, поэтому после клонирования папка пустая. Два способа:

**Быстро, без сети (≈ 20 с) — синтетика:**
```bash
python run_pipeline.py --synth
```
Соберёт синтетические сделки, пары, группы, факты, модель и метрики. Очередь будет демонстрационная (в ней фирмы вида `S00000…`).

**С реальными данными etender:**
- Проще всего попросить у A архив `data/out/` (Dilmurod) и распаковать в `data/out/`.
- Или самому: `python -m scraper.deals` (≈ 2 мин, 9 тыс. сделок) → `python -m scraper.bids --max 3000` (≈ 1 ч, участники; можно прервать и продолжить) → `python run_pipeline.py`. Правила сбора — `docs/scraping-policy.md` (1 запрос/с, при 401/403/429 — стоп).

Если нужны данные от другого участника (рынки от B, справки от B), `run_pipeline.py` подхватывает `markets.train.fit_markets` и `brief.api.get_brief` сам, если модули есть.

## 3. Интерфейс инспектора

```bash
streamlit run app/main.py --server.headless true --browser.gatherUsageStats false
```
Откройте http://localhost:8501. Разделы: «Очередь недели», «Карточка группы», «Лоты группы», «По жалобе» (номер лота или ИНН), «Модель», «Аналитика».

- Без `data/out/` интерфейс работает на моке (`app/mock_api.py`) и показывает ДЕМО-данные; с готовыми данными он сам берёт `pipeline/api.py`.
- Первый запуск Streamlit может спросить email — оставьте пустым (флаги выше это отключают).

## 4. Аналитический дашборд

Встроен в интерфейс (вкладка «Аналитика»). Отдельно: `streamlit run pipeline/dashboard.py`. Показатели считает `pipeline/analytics.py` (без названий фирм и ИНН).

## 5. Тесты

```bash
pytest -q                          # всё
pytest -q tests/test_<модуль>*.py  # только своё
```
- **Тесты интерфейса пока пишут в `data/out/`:** кнопки «Подтвердилось» и «Переобучить» вызывают настоящий API и создают `data/out/feedback.csv`. После `pytest tests/test_app*.py` удалите `data/out/feedback.csv` и пересоберите данные (`python run_pipeline.py --synth`). Исправление (принудительный мок в тестах) — в `docs/requests/A.md`.
- Два теста интерфейса (`test_complaint_hit_opens_card`, `test_card_feedback_and_retrain`) ждут данные мока и падают на реальных данных — известная проблема, тот же запрос.

## 6. Перед коммитом

- Только свои пути: `git add <свои папки>` (никогда `git add -A` и `git add .`), сообщение `B: ...` / `C: ...`.
- Хук `pre-commit` отклонит чужие файлы; не отключайте его и не используйте `--no-verify`.
- `git pull --rebase && git push`; обновите свой `TECH.md` в том же коммите.
- Журнал работы — `track/<РОЛЬ>/track_date.md`.

## 7. Что важно помнить

- В интерфейсе и текстах о фирмах запрещены слова «картель», «сговор установлен», «нарушитель», «штраф». Плашка: «Признаки возможного нарушения. Требует проверки. Решение принимает уполномоченное лицо (ЗРУ-1115).»
- Очередь сейчас **синтетическая**: у групп есть поле `synthetic` (в `load_queue()` и `load_group()["group"]`). На экране должна быть заметная плашка «ДЕМО: синтетические данные», когда оно `True`.
- Метрики модели получены на синтетике и не равны точности на реальных данных — так и говорим жюри.
- Цена и скидка — только контекст, баллов не дают.
- Нужна правка у другого участника — запишите в `docs/requests/<ТЫ>.md` и скажите человеку; не обходите зоны.

## 8. Если что-то не работает

| Симптом | Что делать |
|---|---|
| `streamlit: command not found` | `source .venv/bin/activate` (Windows: `.venv/Scripts/activate`) |
| Пустая очередь / ДЕМО-плашка мока | нет `data/out/`: `python run_pipeline.py --synth` |
| `git push` отклонён | `git pull --rebase`, затем снова `git push` |
| Хук ругается на чужие файлы | `git restore --staged <файл>` и коммитьте только своё |
| Тесты интерфейса оставили `data/out/feedback.csv` | удалить файл и пересобрать данные |
