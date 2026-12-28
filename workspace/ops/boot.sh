#!/usr/bin/env bash
# OpsLedger 生产启动脚本：加载 deploy/prod.env → migrate → collectstatic → gunicorn
set -euo pipefail

cd "$(dirname "$0")/.."

# deploy/prod.env 提供生产默认值；调用方显式传进来的环境变量优先（12-factor）
if [ -f deploy/prod.env ]; then
  while IFS='=' read -r key value; do
    case "$key" in
      ''|\#*) continue ;;
    esac
    if [ -z "${!key:-}" ]; then
      export "${key}=${value}"
    fi
  done < deploy/prod.env
fi

echo "[boot] migrate"
python3 manage.py migrate --noinput

echo "[boot] collectstatic"
python3 manage.py collectstatic --noinput >/dev/null

echo "[boot] starting gunicorn on 0.0.0.0:${APP_PORT:-8000}"
exec python3 -m gunicorn -c deploy/gunicorn.conf.py