#!/usr/bin/env bash
# Установка у участника одной командой: bash scripts/setup.sh A|B|C
# A = Dilmurod, B = Islom, C = Shahriyor. Повторный запуск безопасен.
set -euo pipefail
ROLE="${1:-}"
case "$ROLE" in A|B|C) ;; *) echo "Использование: bash scripts/setup.sh A|B|C  (A=Dilmurod, B=Islom, C=Shahriyor)"; exit 1 ;; esac
cd "$(git rev-parse --show-toplevel)"

PY=$(command -v python3.12 || command -v python3.11 || command -v python || command -v python3) || { echo "Python не найден. Установи Python 3.12 (python.org, галочка Add to PATH)"; exit 1; }
"$PY" -c 'import sys; assert sys.version_info >= (3, 11), "нужен Python 3.11+"; print("Python", sys.version.split()[0])'
[ -d .venv ] || "$PY" -m venv .venv
if [ -d .venv/Scripts ]; then VBIN=.venv/Scripts; else VBIN=.venv/bin; fi   # Windows / Linux, macOS
VPY=$VBIN/python
$VPY -m pip install -q --upgrade pip
if [ -f requirements.txt ]; then $VPY -m pip install -q -r requirements.txt; else echo "!! requirements.txt ещё нет — дождитесь пуша от A и запустите скрипт снова"; fi

# корень репо в sys.path venv: `import contracts` работает из pytest и любого каталога
$VPY -c "import sysconfig,os;open(os.path.join(sysconfig.get_paths()['purelib'],'repo_root.pth'),'w').write(os.getcwd()+'\n')"
echo "$ROLE" > .owner
tr -d '\r' < scripts/pre-commit > .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
mkdir -p .claude && cp "scripts/claude-settings-$ROLE.json" .claude/settings.local.json
if [ ! -f .env ] && [ -f .env.example ]; then cp .env.example .env; fi
mkdir -p data/raw data/cache data/out

# Реальные данные для всех: выгрузка DealsList из tests/fixtures → data/out/deals.parquet
if [ -f scraper/load_sql.py ] && [ ! -f data/out/deals.parquet ]; then
  $VPY -m scraper.load_sql || echo "!! deals.parquet не собран — сообщите A"
fi

echo
echo "Готово: роль $ROLE. Дальше:"
echo "  source $VBIN/activate && claude"
echo "  /model sonnet"
echo "  стартовая фраза — docs/team/00-razdelenie.md §4"
