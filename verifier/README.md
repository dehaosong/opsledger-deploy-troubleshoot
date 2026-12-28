# verifier 使用说明

verifier 只通过**公开行为**验收：用 `workspace/ops/boot.sh` 起服务 → 发 HTTP 请求 → 直接查 PostgreSQL 落库结果。
它不 import workspace 的 Django 代码，也不看实现细节（改什么文件、怎么改都行，只要行为对）。

## 依赖

- Python 3.12，且已经装好 `workspace/requirements.txt`（Django、gunicorn、whitenoise、psycopg）
- `pip install -r verifier/requirements.txt`
- 一个可连接的 PostgreSQL 16（默认值对应 `workspace/docker-compose.yml` 里的 `db` 服务：
  `POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432 POSTGRES_USER=opsledger POSTGRES_PASSWORD=opsledger`，且该用户有 CREATEDB 权限；
  用 `docker compose up -d db` 起的就是这个）

## 运行

```bash
cd workspace && docker compose up -d db && cd ..
python3 -m pip install -r workspace/requirements.txt -r verifier/requirements.txt
POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432 POSTGRES_USER=opsledger POSTGRES_PASSWORD=opsledger \
  python3 -m pytest verifier -q
```

在仓库根目录下运行即可（`pytest.ini` 已把 `testpaths` 指到 `verifier`）。
verifier 每次会新建一个临时数据库（`opsledger_v_<随机>`），跑完自动 `DROP ... WITH (FORCE)`，不会碰 `opsledger` 库本身。

## 覆盖内容（24 个用例）

| 文件 | 覆盖 |
| --- | --- |
| `test_deploy.py` | 陌生 Host 被 400 拒绝；`makemigrations --check --dry-run` 干净；`migrate --check` 无未应用迁移；`manage.py test tickets` 既有单测通过 |
| `test_health.py` | `/healthz` 数据库可达 200 `{"status":"ok","db":"ok"}`；数据库不可达 503 `{"status":"degraded","db":"unreachable"}` 且 5 秒内返回 |
| `test_tickets_functional.py` | 列表/计数与数据库一致、按 status/priority/technician 过滤、非法参数 400、分页切片、新建工单落库与事件、参数校验、关闭工单（409/400/404 分支） |
| `test_stats.py` | `/api/stats/summary/` 与数据库逐项一致；新建再关闭一张工单后 `by_status`、`avg_close_hours` 跟着变（防写死数字） |
| `test_static.py` | DEBUG=False 下 `/static/admin/css/base.css` 返回 200 text/css；`/admin/login/` 加载并引用静态 CSS |
| `test_regression.py` | 种子数据在；历史 closed 工单 `closed_at` 已回填且 ≥ `created_at`；新操作不修改既有工单 |

## 单独看初始状态的失败（预期）

```bash
python3 -m pytest verifier -q      # 初始 workspace：全部失败/报错
bash ref-solution/apply.sh && python3 -m pytest verifier -q   # 参考解：24 passed
```