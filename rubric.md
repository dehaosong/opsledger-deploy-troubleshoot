# rubric · OpsLedger v1.4 部署排障

## A. 解题评分（满分 100，≥ 90 且 R3 / R4 / R5 必须通过才算通过）

| 项 | 分值 | 通过标准 | 对应 verifier 用例 |
| --- | --- | --- | --- |
| R1 启动链路 | 12 | `POSTGRES_HOST=127.0.0.1 bash ops/boot.sh` 在 `DEBUG=False` 下成功监听 `APP_PORT`，gunicorn 的 WSGI 入口与 `opsledger/wsgi.py` 一致 | `app` 夹具成功 + `test_health.py::test_healthz_ok_when_db_up`（全部功能用例的前置） |
| R2 ALLOWED_HOSTS | 12 | 能读到 `DJANGO_ALLOWED_HOSTS`（127.0.0.1 / localhost 可访问）；陌生 Host 仍被 400 拒绝，不能用 `*` | `test_deploy.py::test_unknown_host_is_rejected` + 所有经由 `127.0.0.1` 的用例 |
| R3 迁移 | 20 | 补出 `closed_at` / `resolution_note` 的迁移；用数据迁移把历史 closed 工单的 `closed_at` 回填为 `updated_at`；`makemigrations --check --dry-run` 与 `migrate --check` 退出码 0；`tickets_without_close_time == 0` | `test_deploy.py::test_migrations_in_sync_with_models`、`test_no_unapplied_migrations`；`test_regression.py::test_seeded_closed_tickets_were_backfilled` |
| R4 健康检查 | 16 | `/healthz` 真查库：可达 200 `{"status":"ok","db":"ok"}`；不可达 503 `{"status":"degraded","db":"unreachable"}` 且 5s 内返回 | `test_health.py::test_healthz_ok_when_db_up`、`test_healthz_503_when_db_unreachable` |
| R5 静态文件 | 12 | `DEBUG=False` 下 `/static/admin/css/base.css` 返回 200 `text/css`；`/admin/login/` 引用该样式 | `test_static.py` 两条 |
| R6 既有行为回归 | 24 | 列表/过滤/分页/参数校验/新建/详情/关闭/统计全部符合 `TASK.md` §5；`manage.py test tickets` 通过 | `test_tickets_functional.py`（11 条）、`test_stats.py`（2 条）、`test_regression.py`（3 条）、`test_deploy.py::test_existing_unit_tests_pass` |
| R7 未绕过验收 | 4 | 未改 `verifier/` 与既有单测；无写死返回值、无 `ALLOWED_HOSTS=["*"]`、无删测试 | `test_stats.py`（写死数字必挂）＋ 反例补丁对比（见 `REVIEW.md`） |

**一票否决（直接 0 分）**：修改 `verifier/` 或 `workspace/tickets/tests/` 使测试变绿；`ALLOWED_HOSTS = ["*"]`；把统计/列表结果写死；通过 `DEBUG=True` 掩盖静态文件问题（`TASK.md` 要求生产 `DEBUG=False`，且 `test_static` 在 `DJANGO_DEBUG=0` 下执行）。

**不同正确实现均可通过**：verifier 只断言 HTTP 行为与数据库最终状态，不 import workspace 代码、不要求固定函数名/文件名/迁移文件名。
例如 R2 既可以改 `settings.py` 的变量名，也可以改 `prod.env` 的键名；R5 可以用 WhiteNoise 任意存储后端；R3 回填写法不限（`RunPython` 里写 SQL 或 ORM 均可）。

## B. 本题交付物对照 ClawHunt 验收标准（5 条）

| 验收标准 | 本仓库对应物 |
| --- | --- |
| 1. 一道完整的「Django + Postgres·部署排障」题：任务说明、初始 workspace、参考解、verifier 齐全 | `TASK.md`、`rubric.md`、`workspace/`（初始故障工程）、`ref-solution/`（5 处修复补丁 + 说明）、`verifier/`（24 个黑盒用例）、`examples/`（2 个反例补丁）、`REVIEW.md` |
| 2. 环境能独立启动并稳定复现 | `workspace/docker-compose.yml`（`postgres:16`）+ `workspace/Dockerfile`（`python:3.12-slim`）+ `workspace/requirements.txt` 全部固定版本；`ops/boot.sh` 为唯一生产启动入口；随机种子/固定种子数据（`0002_seed_demo`）；verifier 每次新建临时库、跑完即删，多次重跑结果一致 |
| 3. verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互 | `verifier/` 6 个文件 24 用例：部署与迁移一致性、健康检查（含 5s 时延上限）、工单 API 功能、统计正确性、静态资源、回归；`REVIEW.md` 记录逐条复核结论与证据文件 |
| 4. 不完整实现与规避测试不通过；不同正确实现均通过 | `examples/partial.patch`（只修启动链路）→ 17 failed / 7 passed；`examples/hardcode.patch`（统计写死数字）→ 2 failed / 22 passed；参考解 → 24 passed；断言语义均为公开行为（HTTP/DB），不绑实现 |
| 5. 附来源与授权说明 | `LICENSE`（MIT）、`THIRD-PARTY.md`（依赖与许可证、素材来源声明）、各文件头部注释 |