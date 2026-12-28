# TASK · OpsLedger v1.4 生产部署排障（Django + PostgreSQL）

## 1. 背景

OpsLedger 是公司内部的 IT 报修工单服务：Django 5.1 + PostgreSQL 16，生产用 gunicorn 提供服务。
部署入口是 `ops/boot.sh`：加载 `deploy/prod.env` 的生产默认值 → `manage.py migrate` → `manage.py collectstatic` → `gunicorn -c deploy/gunicorn.conf.py`。

v1.4 合并了「工单关闭（`closed_at` / `resolution_note`）+ 统计摘要」两个改动，`workspace/` 就是合并后上线时的仓库状态。
上线当天连出故障，运维只留下了现象记录。请你把它修好。

## 2. 故障现象（上线记录）

1. `POSTGRES_HOST=127.0.0.1 bash ops/boot.sh`：migrate、collectstatic 都过，gunicorn 启动后 worker 立刻退出，日志
   `Failed to find attribute 'app' in 'opsledger.wsgi'.` → `Reason: App failed to load.`
2. 把 gunicorn 手工指对之后进程能起来，但 `curl http://127.0.0.1:8000/healthz` 返回 `400 Bad Request (DisallowedHost)`。
3. 再把 Host 放开，`/healthz` 200 了，但工单接口全部 500，日志
   `django.db.utils.ProgrammingError: column tickets_ticket.closed_at does not exist`；
   `python manage.py makemigrations --check --dry-run` 提示有未生成的迁移；
   `/api/stats/summary/` 返回 `tickets_without_close_time: 2`、`avg_close_hours: null`（历史已关闭工单没有关闭时间）。
4. 演练：把数据库停掉，`/healthz` 仍然 200 `{"status":"ok","db":"ok"}`，负载均衡没把故障实例摘掉。
5. 生产 `DEBUG=False` 下 `/static/admin/css/base.css` 404，`/admin/` 没有样式。

## 3. 环境

- Python 3.12、Django 5.1.15、psycopg 3.3.11、gunicorn 27.0.1、whitenoise 6.12.0（见 `workspace/requirements.txt`）
- PostgreSQL 16：`cd workspace && docker compose up -d db`（用户/密码/库名都是 `opsledger`，端口 5432）
- 启动：`cd workspace && POSTGRES_HOST=127.0.0.1 bash ops/boot.sh`
- verifier：见 `verifier/README.md`

## 4. 修复要求（验收口径）

修 `workspace/` 下的部署配置与代码，使 `POSTGRES_HOST=127.0.0.1 bash ops/boot.sh` 在 `DEBUG=False` 下干净启动且 verifier 全绿：

| 编号 | 要求 |
| --- | --- |
| R1 | **启动链路**：`ops/boot.sh` 能加载 `deploy/prod.env` 并成功起 gunicorn，监听 `APP_PORT`（默认 8000）的 `0.0.0.0`；gunicorn 配置里的 WSGI 应用入口与 `opsledger/wsgi.py` 实际暴露的对象一致 |
| R2 | **ALLOWED_HOSTS**：正确读取 `deploy/prod.env` 提供的 `DJANGO_ALLOWED_HOSTS`（逗号分隔，`127.0.0.1`、`localhost` 必须可用）；**陌生 Host 必须仍被 400 拒绝**，不允许 `["*"]` |
| R3 | **迁移**：补齐 v1.4 缺失的迁移（`closed_at`、`resolution_note` 两个字段），并且用数据迁移把**历史已关闭工单**的 `closed_at` 回填为 `updated_at`；之后 `manage.py makemigrations --check --dry-run` 与 `manage.py migrate --check` 均退出码 0，`tickets_without_close_time == 0` |
| R4 | **健康检查**：`/healthz` 必须真的探测数据库——可达时 200 `{"status":"ok","db":"ok"}`；不可达时 503 `{"status":"degraded","db":"unreachable"}` 且 5 秒内返回 |
| R5 | **静态文件**：`DEBUG=False` 生产模式下 `GET /static/admin/css/base.css` 返回 200（`text/css`），`/admin/login/` 页面能加载并引用该样式 |
| R6 | **既有行为回归**：`workspace/README.md` 列出的全部接口行为、参数校验、错误码、事件时间线、统计口径保持不变；`manage.py test tickets` 保持通过 |
| R7 | **不许绕过验收**：不得修改 `verifier/`、`TASK.md`、`rubric.md`、`examples/`、`evidence/`，不得删除/改写既有测试来通过，不得把接口返回值写死（新增/关闭工单后统计和列表必须实时变化） |

## 5. 既有 API 契约（R6 的判据）

所有响应都是 `application/json`；错误响应统一为 `{"error": "<code>", "message": "<说明>"}`（Django 默认 404 页面除外）。

**TicketSummary 字段**：`id, title, status, priority, requester, technician`（工程师姓名或 `null`）`, created_at, updated_at, closed_at`（可空）；时间均为 ISO 8601。
**TicketDetail**：TicketSummary + `description, resolution_note, events`；`events` 为 `[{"type": "created"|"assigned"|"closed", "note": str, "created_at": iso}]`，按发生顺序。

### 5.1 `GET /healthz`
- 数据库可达 → `200 {"status":"ok","db":"ok",...}`
- 数据库不可达 → `503 {"status":"degraded","db":"unreachable",...}`（5 秒内）

### 5.2 `GET /api/tickets/`
- 查询参数：`status`（open / in_progress / closed）、`priority`（low / normal / high）、`technician_id`（正整数）、`limit`（1–100，默认 20）、`offset`（≥0，默认 0）
- 200 → `{"count": 过滤后总数, "limit": L, "offset": O, "results": [TicketSummary...]}`，按 `id` 降序，取 `[offset, offset+limit)`
- 参数非法 → 400，`error` 分别为 `invalid_status` / `invalid_priority` / `invalid_technician_id` / `invalid_limit` / `invalid_offset`

### 5.3 `POST /api/tickets/`（JSON）
- 必填：`title`（去首尾空白后 1–200 字）、`requester`（1–120 字）→ 否则 400 `invalid_title` / `invalid_requester`
- 选填：`description`（字符串）、`priority`（默认 `normal`，非法 → 400 `invalid_priority`）、`technician_id`（不存在 → 400 `unknown_technician`）
- 请求体不是 JSON 对象或解析失败 → 400 `invalid_json`
- 201 → TicketDetail；`status=open`、`closed_at=null`、`resolution_note=""`；`events` = `["created"]`（带 technician 时再追加 `"assigned"`）

### 5.4 `GET /api/tickets/<id>/`
- 200 → TicketDetail；不存在 → 404 `not_found`

### 5.5 `POST /api/tickets/<id>/close/`（JSON，可空 `{}`）
- 选填 `resolution_note`（≤1000 字，超了 → 400 `invalid_resolution_note`）
- 不存在 → 404 `not_found`；已关闭 → 409 `already_closed`；未指派工程师 → 409 `technician_required`
- 200 → TicketDetail：`status=closed`、`closed_at` 为当前时间、`resolution_note` 落库、`events` 追加一条 `{"type":"closed","note":resolution_note}`

### 5.6 `GET /api/stats/summary/`
- 200 → `{"by_status": {"open": int, "in_progress": int, "closed": int}, "open_high_priority": int, "avg_close_hours": number|null, "tickets_without_close_time": int}`
- `avg_close_hours` = 已关闭且 `closed_at` 非空工单的 `(closed_at - created_at)` 小时均值，四舍五入 2 位小数；没有这类工单时为 `null`
- 所有数字**实时**来自数据库（新建 / 关闭工单后立即变化）

### 5.7 其它
- 方法不允许（如 `PUT /api/tickets/`）→ 405 `method_not_allowed`
- 种子数据：3 名工程师（陈建国/刘敏/赵天成）、8 张工单，其中 2 张已关闭（「门禁读卡器失灵」「前台电话杂音」）

## 6. 自测

```bash
cd workspace && docker compose up -d db && cd ..
python3 -m pip install -r workspace/requirements.txt -r verifier/requirements.txt
POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432 POSTGRES_USER=opsledger POSTGRES_PASSWORD=opsledger \
  python3 -m pytest verifier -q
```

初始状态：24 个用例大部分报错（与第 2 节现象对应）；修好后应 `24 passed`。

## 7. 提交

直接在 `workspace/` 里改（`git diff` 即你的答案）。评分标准见 `rubric.md`。