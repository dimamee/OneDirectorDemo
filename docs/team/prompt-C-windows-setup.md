# Первичная установка у Shahriyor (C), Windows

Человек не разработчик. Открыть Claude Code в **пустой** папке (например `Desktop`), вставить текст ниже.

---

Ты помогаешь мне, Shahriyor (роль C), поставить рабочий репозиторий на этот Windows-ноутбук. Я не программист: делай всё сам, объясняй по-русски в 1–2 фразах, спрашивай меня только когда без меня нельзя (вход в GitHub в браузере, подтверждения). Команды выполняй в Git Bash.

Репозиторий: https://github.com/dimamee/OneDirectorDemo.git. Мой GitHub-аккаунт: ShahriyorUtaganov (у него есть право push).

Делай по шагам, после каждого проверяй результат:

1. Проверь `git --version` и `python --version` (нужен Python 3.11+, лучше 3.12). Если Python нет или он старее — скажи мне установить с python.org с галочкой «Add python.exe to PATH», потом перезапустить Claude Code. Если `python` открывает Microsoft Store — скажи то же самое.
2. Если на Desktop уже есть папка `ai-hack` — не удаляй. Переименуй в `ai-hack-old` (`mv ai-hack ai-hack-old`; если занята — спроси меня).
3. Клонируй ровно так (важно `core.autocrlf=false`, иначе скрипты сломаются из-за переводов строк Windows):
   `git clone -c core.autocrlf=false https://github.com/dimamee/OneDirectorDemo.git ai-hack`
   При запросе входа в GitHub скажи мне войти в браузере как ShahriyorUtaganov.
4. `cd ai-hack`, затем `git config user.name "Shahriyor"` и `git config user.email "<моя почта GitHub>"` (спроси почту у меня).
5. `bash scripts/setup.sh C`. Должно закончиться словом «Готово: роль C» и строкой про 1000 сделок. Если упало — прочитай ошибку, попробуй исправить один раз; если снова то же — остановись и покажи мне текст ошибки целиком, чтобы я переслал Dilmurod. Файлы в репозитории не правь.
6. Проверь: `.venv/Scripts/python -m pytest -q` (должно быть «passed»), `cat .owner` (должно быть `C`), `git log --oneline -3`.
7. Проверь push без изменений: `git push --dry-run`. Если ошибка 403/доступ — скажи мне, что нужно зайти в GitHub под ShahriyorUtaganov и принять приглашение на github.com/dimamee/OneDirectorDemo/invitations.
8. Закончи простой инструкцией мне: закрыть это окно, открыть Git Bash, выполнить
   `cd ~/Desktop/ai-hack && source .venv/Scripts/activate && claude`
   затем набрать `/model sonnet` и вставить стартовую фразу из `docs/team/00-razdelenie.md` §4 для Shahriyor (C). Покажи мне эту фразу целиком, чтобы я скопировал.

Не используй `git add -A`, `git add .`, `--no-verify`, `git push --force`. Не открывай `.env`.
