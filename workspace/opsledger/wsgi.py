"""OpsLedger 的 WSGI 入口。gunicorn 通过 opsledger.wsgi:application 加载本应用。"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "opsledger.settings")

application = get_wsgi_application()