# 参考解：OpsLedger v1.4 部署排障

`solution.patch` 是针对初始 `workspace/` 的完整修复（5 处），`bash ref-solution/apply.sh` 即可应用。

| # | 文件 | 问题 | 修复 |
| --- | --- | --- | --- |
| 1 | `workspace/deploy/gunicorn.conf.py` | `wsgi_app = "opsledger.wsgi:app"`，而 `opsledger/wsgi.py` 暴露的是 `application`，gunicorn 启动即退出 | 改为 `wsgi_app = "opsledger.wsgi:application"` |
| 2 | `workspace/opsledger/settings.py` | `ALLOWED_HOSTS` 读的是 `ALLOWED_HOSTS` 环境变量，而 `deploy/prod.env` 给的是 `DJANGO_ALLOWED_HOSTS`，结果 `ALLOWED_HOSTS = []`，DEBUG=False 下所有请求 400 DisallowedHost | 改读 `DJANGO_ALLOWED_HOSTS`（默认 `localhost,127.0.0.1`），逐项 strip 并丢弃空值；不设 `*` |
| 3 | `workspace/tickets/migrations/0003_*.py`（缺失） | v1.4 的 `Ticket.closed_at` / `resolution_note` 只写进了 models.py，没生成迁移：任何查询都报 `column tickets_ticket.closed_at does not exist`；历史已关闭工单也没有关闭时间 | 新增迁移：`AddField` ×2 + `RunPython` 把 `status='closed'` 的历史工单 `closed_at` 回填为 `updated_at` |
| 4 | `workspace/tickets/views.py` | `/healthz` 写死返回 200 `{"status":"ok","db":"ok"}`，数据库挂了也不会被负载均衡摘除 | 执行 `SELECT 1` 探活；捕获 `DatabaseError` 返回 503 `{"status":"degraded","db":"unreachable"}` |
| 5 | `workspace/opsledger/settings.py` | 静态文件配置用的是 Django 4.x 的 `STATICFILES_STORAGE`（Django 5.1 已移除，不生效），`MIDDLEWARE` 里也没有 WhiteNoise，DEBUG=False 下 `/static/admin/css/base.css` 404 | 在 `SecurityMiddleware` 后加入 `whitenoise.middleware.WhiteNoiseMiddleware`，改用 `STORAGES["staticfiles"] = whitenoise.storage.CompressedManifestStaticFilesStorage` |

应用后单测与 verifier 全绿（证据见 `evidence/`）。