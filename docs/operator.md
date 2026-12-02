# Настройка репозитория и git на хакатоне

С D-57 работаем просто: все коммитят и пушат прямо в `main` (`CLAUDE.md`, «Рабочий цикл»). Веток, PR, auto-merge и оператора-мержера нет. Прежние правила оператора (D-56 и раньше) отменены.

## Старт нового репозитория в H+0 (≈ 5 минут)

Код пишем с нуля (D-53), поэтому репозиторий новый, а не `One-Director`.

```bash
# 1. первый коммит — только документы и конфиги, без кода (⚠ вопрос 4 в docs/hackathon-rules.md §5)
git init -b main && git add . && git commit -m "00: документы и конфиги"
gh repo create <OWNER>/<REPO> --public --source . --push

# 2. клон для каждого агента (папки — по build-plan §4)
for a in 01-data 03-screens 04-graph 05-model 06-report-llm 07-backend 08-frontend; do
  git clone https://github.com/<OWNER>/<REPO>.git ../od-$a
done
# в каждом клоне один раз: python -m venv .venv && pip install -r requirements-dev.txt && pre-commit install
```

Защиту ветки с обязательным PR **не включаем** — иначе `git push` в `main` не пройдёт. По желанию можно включить только запрет `force push` и удаления `main` (Settings → Rules) — он простому push не мешает.

## Что остаётся в силе

- `git push --force`, `rebase` опубликованной истории и `--no-verify` запрещены.
- Хуки pre-commit (gitleaks, ruff и др.) — на каждом коммите; CI — на каждом push. Красный CI чинится следующим коммитом.
- Dependabot на хакатоне не разбираем.
- Человек раз в несколько часов смотрит `git log --oneline -20` и статус CI на GitHub.

## Команда в git (люди)

**Подключить участника:** на GitHub в репозитории Settings → Collaborators → Add people → ввести логин. Участник принимает приглашение (письмо или github.com/notifications). Или командой: `gh api -X PUT repos/<OWNER>/<REPO>/collaborators/<LOGIN>`.

**Один раз на ноутбуке каждого:**
```bash
gh auth login                                   # вход в GitHub (HTTPS, через браузер)
git config --global user.name "Имя Фамилия"
git config --global user.email "<почта из GitHub>"  # иначе коммиты не засчитаются на его аккаунт
git clone https://github.com/<OWNER>/<REPO>.git ../od-<модуль>
cd ../od-<модуль> && python -m venv .venv && source .venv/bin/activate \
  && pip install -r requirements-dev.txt && pre-commit install
cp .env.example .env                            # ключи — лично, не в git и не в общий чат
```

**Правила:**
- Каждый запускает агентов **своих** модулей на **своём** ноутбуке и своём аккаунте Claude — так лимиты токенов делятся на троих, а в истории GitHub видно вклад каждого (это баллы за командную работу).
- Один агент — один клон. Перед работой `git pull`, после — `git add . && git commit -m "NN: …" && git pull --no-edit && git push`.
- Общие файлы (`README.md`, `CLAUDE.md`, `specs/`, `requirements*`, CI) меняет один человек — владелец репозитория; остальные пишут ему.
- Документы без кода (кейсы, `docs/mentor-log.md`, тексты питча) можно править прямо на сайте GitHub: файл → карандаш → Commit changes в `main`.
- Конфликт в своих файлах — решаешь сам; в чужих — пишешь владельцу файла.
