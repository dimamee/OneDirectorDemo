# etender-screen — очередь проверок для инспектора Комитета

MVP хакатона. Код-фриз 3.12 14:00. Главное — чтобы работало; минимум кода, никаких лишних функций.
Полные спецификации: `docs/mvp-build-plan.md`, `docs/scoring-rulebook.md`. Читай их **только нужный раздел** (grep по заголовку), не целиком.

## 1. Владельцы файлов — ЖЁСТКОЕ ПРАВИЛО

**Команда:** A — **Dilmurod Yorqinov** (лид, владелец репо) · B — **Islom** (M1 «Рынки», LLM-справка) · C — **Shahriyor** (Streamlit).
Перед началом работы сверь: кто ты по `.owner` и совпадает ли это с таблицей выше. Не уверен — спроси человека, не угадывай.

| Кто | Пишет только в |
|---|---|
| A (лид) | `track/A/` `CLAUDE.md README.md requirements.txt .gitignore .env.example contracts.py run_pipeline.py scraper/ pipeline/ scripts/ docs/` (кроме `docs/requests/B.md`, `C.md`), `tests/test_{contracts,scraper,pipeline,rules,model}*.py`, `tests/fixtures/` |
| B | `track/B/` `markets/ brief/ docs/requests/B.md tests/test_{markets,brief}*.py` |
| C | `track/C/` `app/ .streamlit/ docs/requests/C.md tests/test_app*.py` |

Своя роль — в файле `.owner`. **Читать можно всё. Создавать, менять, удалять, переименовывать файлы вне своей зоны нельзя — ни инструментами Edit/Write, ни через Bash (`sed -i`, `>`, `>>`, `mv`, `rm`, `git checkout --`).**
Нужна правка у другого → допиши в свой `docs/requests/<ТЫ>.md` (что, где, зачем, сигнатура) и скажи человеку. Не обходи: не копируй чужой модуль к себе, не делай monkey-patch.

## 2. Git

- `git pull --rebase` перед каждым push. Коммиты маленькие, сообщение `A: ...` / `B: ...` / `C: ...`.
- Добавляй только свои пути: `git add <свои папки>`. Никогда `git add -A` / `git add .`.
- `data/`, `.env`, `.owner`, `.claude/settings.local.json` — не в git.
- Хук `pre-commit` отклонит чужие файлы — не отключай его и не используй `--no-verify`.

## 3. Экономия лимитов

- Не открывай `.parquet`, `data/raw/`, `data/cache/` инструментом Read. Схему смотри так: `python -c "import pandas as pd; d=pd.read_parquet(P); print(d.dtypes); print(d.head(3))"`.
- Не печатай больше 20 строк данных. Логи — `| tail -20`.
- Отлаживай на выборке (`--sample 2000`), полный прогон — только когда шаг готов.
- Не исследуй репозиторий без нужды: всё, что нужно, — в этом файле.
- Одна задача → проверка → коммит → `/clear`.
- Никаких новых зависимостей без записи в `docs/requests/` (зависимости ведёт A).

## 4. Качество (чтобы не было багов)

- Python 3.12, типы в сигнатурах, без глобального состояния, `random_state=42` везде.
- Перед коммитом: `pytest -q tests/test_<твой_модуль>*.py` зелёный + свой `--selfcheck`.
- Не меняй контракт (§6) в одиночку. Добавить поле можно, удалить/переименовать — только через A.
- Пути — только из `contracts.py` (`OUT`, `RAW`…), не хардкодь.
- Нет данных / файл отсутствует → понятное сообщение, а не падение.
- `DEMO_MODE=1` → никаких сетевых запросов, всё из кэша.

## 4а. Техническое описание модуля — `TECH.md` (ОБЯЗАТЕЛЬНО)

В каждой своей папке-модуле держи `TECH.md`: A — `scraper/TECH.md`, `pipeline/TECH.md`; B — `markets/TECH.md`, `brief/TECH.md`; C — `app/TECH.md`.
Обновляй его **в том же коммите**, что и код. Шаг без обновлённого `TECH.md` не считается готовым. Пиши коротко, по делу, без воды; числа — только из реального прогона.

```markdown
# <модуль> — техническое описание
Владелец: <роль, имя> · обновлено: <дата время>

## Назначение            — 1–2 строки: что делает и зачем в продукте
## Вход → выход          — файлы/функции и колонки по контракту (§6)
## Что использовали и почему
| Компонент | Библиотека / метод | Ключевые параметры | Почему так (и что отвергли) |
## Как запустить и проверить — команды: запуск, --selfcheck, pytest
## Результаты / метрики  — числа последнего прогона (объём данных, метрики, время)
## Ограничения и известные проблемы
## Статус шагов          — «Шаг N — готово (коммит abc123)» / «в работе: …»
```
В начале каждого `.py` — docstring из 2–3 строк: что делает файл и какой раздел `TECH.md` его описывает.

## 4б. Как продолжать после `/clear` или перезапуска

Автономная работа без человека (коммит, пуш, журнал `track/<РОЛЬ>/track_date.md`) — правила в `docs/team/auto-mode.md`; они важнее строк «жди / скажи человеку» в промптах ролей.

Стартовая фраза: «Я — <роль> (<имя>). Прочитай CLAUDE.md и docs/team/prompt-<роль>-*.md, посмотри «Статус шагов» в своих TECH.md и `git log --oneline -10`, и продолжи с первого невыполненного шага.»
Ничего не переделывай заново, если шаг отмечен готовым и его тесты зелёные.

## 5. Слова и право (ЗРУ-1115)

- В UI и текстах о фирмах **запрещено**: «картель», «сговор установлен», «нарушитель», «штраф». Пишем «группа», «признаки возможного нарушения».
- Плашка везде на карточке: «Признаки возможного нарушения. Требует проверки. Решение принимает уполномоченное лицо (ЗРУ-1115).»
- Цена/скидка — только контекст, баллов не даёт и в признаки M2 не входит.
- В LLM уходят только псевдонимы («Фирма A»), без ФИО и ИНН.

## 6. КОНТРАКТ (менять только A)

Все выходы — `data/out/`. Даты — `Asia/Tashkent`, тип `datetime64`. ИНН — строка.

**Полосы (строки ровно такие):** `Приоритетная проверка` (70–100), `Требует проверки` (45–69), `Наблюдение` (25–44), `Фон` (1–24), `Нет признаков` (0).
**Коды признаков:** `P1 P1p P2 P3 H1 H2 H3`.

| Файл | Колонки | Кто пишет |
|---|---|---|
| `deals.parquet` | deal_id:int, lot_url:str, customer_inn, customer_name, title, date, start_price:float, contract_sum:float, winner_inn, n_participants:int | A |
| `bids.parquet` | deal_id, firm_inn, firm_name, is_winner:bool | A |
| `markets.parquet` | deal_id, market_id:int | B |
| `markets_meta.json` | `{"k":int,"silhouette":float,"markets":[{"market_id","keywords":[5 str],"size":int,"examples":[3 str]}]}` | B |
| `pairs.parquet` | pair_id "innA\|innB" (отсорт.), firm_a, firm_b, n_episodes, + признаки, people_score, history_score, rule_score:int, band, model_score:float, group_id (nullable) | A |
| `groups.parquet` | group_id "G01", firms:list[str], rule_score, band, model_score, families:str, n_episodes, sum_at_risk:float, status ∈ queue/reserve/watch, rank:int | A |
| `facts/{group_id}.json` | факты группы для справки (ниже) | A |
| `briefs/{group_id}.json` | `{"ru":str,"uz":str,"source":"llm"\|"template"}` | B |
| `model_metrics.json` | см. `load_model_page` | A |
| `feedback.csv` | group_id, label, ts | A (через api) |

**Факты группы (`facts/G01.json`) — вход для справки, без ИНН и ФИО:**
```json
{"group_id":"G01","firms":["Фирма A","Фирма B","Фирма C"],
 "band":"Требует проверки","rule_score":62,"model_score":0.81,
 "n_episodes":9,"period_months":14,"sum_at_risk_uzs":1234567890,
 "market":{"keywords":["kislorod","gaz","medical"],"n_active_suppliers":3},
 "signals":[{"code":"H2","text_ru":"Фирма B проиграла Фирме A в 9 из 9 эпизодов","numbers":[9,9]},
            {"code":"H1","text_ru":"78 % участий Фирмы B — вместе с Фирмой A","numbers":[78]}],
 "shap_top3":[{"feature":"share_b_with_a","text_ru":"доля участий B вместе с A","value":0.78,"effect":"+"}],
 "legal_explanations":["узкий рынок","загрузка мощностей","субподряд"],
 "discount_context":{"pair_avg_pct":0.8,"customer_avg_pct":3.1}}
```

**API для интерфейса — `pipeline/api.py` (A). У C мок с теми же сигнатурами в `app/mock_api.py`.**
```python
ready() -> bool                                   # есть ли data/out с готовыми файлами
load_queue(n: int = 10) -> pd.DataFrame           # group_id, rank, rule_score, band, model_score, families, n_episodes, sum_at_risk, status
load_group(group_id: str) -> dict                 # {"group": dict, "firms": DataFrame[firm_inn, firm_name, alias],
                                                  #  "edges": list[{"a","b","rule_score","band","label"}],  a/b = firm_inn
                                                  #  "signals": list[{"code","text_ru","law"}], "shap_top3": list,
                                                  #  "market": dict, "legal_explanations": list[str], "discount_context": dict,
                                                  #  "lots": DataFrame[deal_id, lot_url, customer_name, date, start_price, contract_sum, winner_name],
                                                  #  "facts": dict}
search(query: str) -> pd.DataFrame                # номер лота или ИНН → pair_id, firm_a_name, firm_b_name, rule_score, band, model_score, group_id
record_feedback(group_id: str, label: str) -> None   # label ∈ confirmed / false_alarm / need_data
retrain() -> dict                                 # {"metrics": dict, "moved": list[{"group_id","old_rank","new_rank"}]}
load_model_page() -> dict                         # {"metrics": {"roc_auc","p_at_10","p_at_50","trap_rate_top50","holdout_types","n_train","n_test"},
                                                  #  "pk_curve": list[{"k","precision"}], "feature_importance": list[{"feature","importance"}],
                                                  #  "markets": list (из markets_meta.json)}
```

**API справки — `brief/api.py` (B):**
```python
get_brief(group_id: str, facts: dict | None = None) -> dict | None   # {"ru","uz","source"}; кэш → (не DEMO_MODE) LLM → шаблон; None если нет ни кэша, ни фактов
```

**API рынков — `markets/train.py` (B):**
```python
fit_markets(deals: pd.DataFrame) -> tuple[pd.DataFrame, dict]   # (deal_id, market_id), meta как в markets_meta.json
```
Если `markets.parquet` нет — A использует `market_id = customer_inn` (запасной вариант).
