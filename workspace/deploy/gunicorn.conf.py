"""gunicorn 生产配置（由 ops/boot.sh 通过 `gunicorn -c deploy/gunicorn.conf.py` 加载）。"""
import os

bind = f"0.0.0.0:{os.environ.get('APP_PORT', '8000')}"
wsgi_app = "opsledger.wsgi:app"
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
timeout = 30
graceful_timeout = 20
keepalive = 5
accesslog = "-"
errorlog = "-"
loglevel = "info"