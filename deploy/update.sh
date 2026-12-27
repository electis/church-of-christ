#!/usr/bin/env bash
# Обновление сайта на VPS. Запускать от root: sudo bash /www/church-of-christ/deploy/update.sh
#
# Что делает:
#   1. забирает последний код из git (fast-forward, без слияний);
#   2. обновляет зависимости через uv в окружении backend/.venv;
#   3. перезапускает программу в supervisor и проверяет, что API отвечает.
#
# Git и uv выполняются от пользователя church, которому принадлежит папка сайта.
# Локальная копия snapshot/site.js не теряется: скрипт сохраняет её и возвращает после pull.
set -euo pipefail

APP=/www/church-of-christ
RUN_AS=church
PROGRAM=church-of-christ
HEALTH_URL=http://127.0.0.1:8200/api/site

as_church() {
  runuser -u "$RUN_AS" -- env UV_PYTHON_INSTALL_DIR=/opt/uv-python UV_CACHE_DIR=/var/cache/uv-church "$@"
}

cd "$APP"

echo "== сохраняю локальную копию данных"
keep=$(mktemp)
if [ -f snapshot/site.js ]; then cp -p snapshot/site.js "$keep"; fi
as_church git checkout -- snapshot/site.js 2>/dev/null || true

echo "== git pull"
before=$(as_church git rev-parse HEAD)
as_church git pull --ff-only --quiet
after=$(as_church git rev-parse HEAD)
echo "commit: ${before:0:7} -> ${after:0:7}"

if [ -s "$keep" ]; then
  cp -p "$keep" snapshot/site.js
  chown "$RUN_AS:$RUN_AS" snapshot/site.js
fi
rm -f "$keep"

echo "== зависимости"
cd backend
as_church uv pip install -q --python .venv/bin/python -r requirements.txt

echo "== перезапуск $PROGRAM"
supervisorctl restart "$PROGRAM"
sleep 3

echo "== проверка"
if curl -fsS --max-time 10 -o /dev/null "$HEALTH_URL"; then
  echo "OK: $HEALTH_URL отвечает"
else
  echo "ОШИБКА: API не отвечает. Лог: /var/log/church-of-christ/app.log" >&2
  exit 1
fi
