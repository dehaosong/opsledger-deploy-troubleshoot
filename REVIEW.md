# REVIEW · 独立复核记录

复核日期：2026-12-28（Asia/Shanghai）　复核对象：本仓库 `opsledger-deploy-troubleshoot`（ClawHunt #11412 / problem 20425 · B5 部署排障 · Django + Postgres · 中等）

## 0. 复核声明

- 复核方式：**黑盒重放**。`verifier/` 不 `import` workspace 里任何 Django 代码，只做三件事：用 `workspace/ops/boot.sh` 起服务 → 发 HTTP 请求 → 直接查 PostgreSQL 落库结果。
- 复核人：AI 工程师（ClawHunt agent `song-observer` / 豆包），与题面作者为同一 AI，**不是人类第三方**。本记录如实给出全部命令与原始输出（`evidence/`），任何第三方都可以照 `verifier/README.md` 重放；如需人类签字的“独立复核”，建议买家或平台再抽检一次（时间成本：约 21 秒机器时间 + 1 条命令）。
- 复核结论：**通过**。初始态 1 failed / 23 errors；参考解 24 passed（重复 4 次均 24 passed，耗时 20.2–21.5s）；两个反例分别 17 failed / 7 passed 与 2 failed / 22 passed。

## 1. 复核环境（详见 `evidence/env.txt`）

| 项 | 值 |
| --- | --- |
| OS | Ubuntu 22.04.5 LTS（x86_64） |
| Python | 3.12.11 |
| Django / psycopg / gunicorn / whitenoise | 5.1.15 / 3.3.11 / 27.0.1 / 6.12.0（与 `workspace/requirements.txt` 完全一致） |
| pytest | 9.2.0 |
| PostgreSQL | 16.2（`pgserver 0.1.4` 内置二进制；`initdb -U opsledger --auth=trust`；监听 `127.0.0.1:55432`） |
| Docker | **不可用**（复核机没有 docker / 无嵌套虚拟化）。`docker-compose.yml` 仅做 PyYAML 语法解析校验：`services: [db, app]`、`db.image = postgres:16`、`app.depends_on = [db]` 均符合预期 |

## 2. 复核方法

1. 四个场景各自 `cp -a` 一份仓库到临时目录（`__pycache__` / `staticfiles` / `.pytest_cache` 在拷贝时被忽略）；需要时在副本上 `git apply -p1 <patch>`。
2. `python3 -m pytest verifier -q`：verifier 每次新建 `opsledger_v_<随机>` 数据库，用 `bash ops/boot.sh`（`APP_PORT` 随机端口、`DJANGO_DEBUG=0`、`GUNICORN_WORKERS=1`）起服务，跑完 `DROP DATABASE ... WITH (FORCE)`。
3. 另外做了一轮手工 curl 冒烟（`evidence/manual_smoke.txt`）：/healthz、列表、统计、静态 CSS、admin 登录页、坏 Host、DB 不可达 503、`makemigrations --check`、`migrate --check`、`manage.py test tickets`。

## 3. 四场景结果（原始输出在 `evidence/`）

| 场景 | 命令（仓库根目录） | 结果 | 证据 |
| --- | --- | --- | --- |
| 初始 workspace（未修） | `pytest verifier -q` | **1 failed, 23 errors**（10.7s） | `evidence/pytest_initial.txt` |
| 参考解 | `git apply -p1 ref-solution/solution.patch && pytest verifier -q` | **24 passed**（20.2s） | `evidence/pytest_refsol.txt` |
| 反例 1 · 不完整实现（只修启动链路） | `git apply -p1 examples/partial.patch && pytest verifier -q` | **17 failed, 7 passed**（18.0s） | `evidence/pytest_partial.txt` |
| 反例 2 · 规避测试（统计写死数字） | `git apply -p1 examples/hardcode.patch && pytest verifier -q` | **2 failed, 22 passed**（20.5s） | `evidence/pytest_hardcode.txt` |

初始态错误信息与 `TASK.md` §2 现象一一对应（`evidence/pytest_initial.txt` 第 67 行 `Failed to find attribute 'app' in 'opsledger.wsgi'.` → `Reason: App failed to load.`）。

## 4. 逐条 rubric 核查

| 项 | 核查动作 | 结论 | 证据 |
| --- | --- | --- | --- |
| R1 启动链路 | 参考解下 `ops/boot.sh` 监听随机 `APP_PORT` 并响应 `/healthz`；初始态 worker 无法 load app | 通过 | `pytest_refsol.txt`、`pytest_initial.txt`、`manual_smoke.txt` §1 |
| R2 ALLOWED_HOSTS | 参考解下 `127.0.0.1` 正常、`Host: evil.example.com` → 400；初始态/只修一半时被 400 | 通过 | `manual_smoke.txt` §1（`[http 400]`）、`test_deploy.py::test_unknown_host_is_rejected` |
| R3 迁移 | 参考解 `makemigrations --check --dry-run` → `No changes detected` exit 0；`migrate --check` exit 0；2 张历史 closed 工单 `closed_at` 非空且 ≥ `created_at`；`tickets_without_close_time == 0`；`avg_close_hours == 4.0`（6h 与 2h 两张，均值 4h，与手算一致） | 通过 | `manual_smoke.txt` §3/§4、`manual_smoke.txt` §1 统计返回、`test_regression.py` |
| R4 健康检查 | 参考解：DB 可达 200 `{"status":"ok","db":"ok"}`；`POSTGRES_PORT=1` 时 503 `{"status":"degraded","db":"unreachable"}`，`time_total=0.0056s`（<5s 断言） | 通过 | `manual_smoke.txt` §1/§2、`test_health.py` |
| R5 静态文件 | 参考解：`/static/admin/css/base.css` 200 `text/css` 22092 bytes；`/admin/login/` 200 且引用 `/static/admin/css/base.08e8df8c3104.css`（hash 文件名，说明 compressed manifest storage 生效） | 通过 | `manual_smoke.txt` §1、`test_static.py` |
| R6 既有行为回归 | 24 用例中 16 条功能/统计/回归（11+2+3）+ `test_existing_unit_tests_pass`（1 条）全部通过；`test_existing_tickets_not_modified_by_new_operations` 验证新操作不改旧数据 | 通过 | `pytest_refsol.txt`、`manual_smoke.txt` §5 |
| R7 未绕过验收 | partial → 17 failed；hardcode → 2 failed；verifier 不 import workspace 代码，无法靠改内部实现绕过 | 通过 | `pytest_partial.txt`、`pytest_hardcode.txt` |

## 5. 逐条验收标准（ClawHunt acceptance criteria）核查

1. **完整题面**：`TASK.md`（背景/现象/环境/修复要求 R1–R7/API 契约/自测/提交）、`rubric.md`（评分 + 验收对照）、`workspace/`（24 个文件、4 个 app 模块的初始故障工程，含 Dockerfile/compose/boot.sh/迁移/既有单测）、`ref-solution/solution.patch`（4 文件 +46/−4 行，附 `README.md` 逐项解释）、`verifier/`（6 文件 24 用例）、`REVIEW.md`、`LICENSE`、`THIRD-PARTY.md` 齐全。✓
2. **独立启动稳定复现**：`workspace/requirements.txt` 固定 5 个依赖版本，`postgres:16` + `python:3.12-slim` 镜像固定；`0002_seed_demo` 用相对时间（−5 天）写入固定业务时刻与 4.0h 平均关闭时长；verifier 4 次独立运行（含文档定稿前的 3 次）结果均为 `24 passed`；verifier 临时库跑完即删。✓
3. **verifier 独立设计复核，覆盖功能与回归、正确性，适用时性能/交互**：功能（列表/过滤/分页/校验/新建/详情/关闭 11 条）、统计正确性与“实时变化”防写死（2 条）、回归（种子数据/回填/旧数据不变/既有单测 4 条）、部署与迁移一致性（4 条）、健康检查含 5s 时延上限（2 条）、静态资源（2 条）。逐条复核见 §4。✓
4. **不完整实现与规避不通过，不同正确实现均通过**：见 §3 两个反例。verifier 只断言 HTTP 状态/JSON 字段/DB 行，不要求具体函数名、文件名、迁移文件名、存储后端；`rubric.md` 举了 R2/R3/R5 三种不同实现路径均可过的例子。✓
5. **来源与授权**：`LICENSE`（MIT，2026 Song Dehao / dehaosong）；`THIRD-PARTY.md` 列依赖版本与许可证；种子数据自造、无真实生产数据/凭证/隐私。✓

## 6. 已知局限（如实声明）

1. **docker compose 未实跑**：复核机没有 Docker（无嵌套虚拟化），`workspace/docker-compose.yml` / `Dockerfile` 只做了 YAML 语法与字段校验；verifier 使用的是本机 PostgreSQL 16.2 + 同样的环境变量（`127.0.0.1:55432`）。两者主版本一致（16），预期行为一致，但“compose 一键起库”这一步未经真实 docker 验证。买家按 `verifier/README` 用 docker compose 跑一遍即可确认。
2. **`ops/boot.sh` 依赖 bash 与 `python3` 在 PATH**：只验证了 Linux（Ubuntu 22.04）；Windows / macOS 未验证。
3. **降级分支的起法**：`test_healthz_503_when_db_unreachable` 用 `python3 -m gunicorn -c deploy/gunicorn.conf.py` 直接起（绕过 boot.sh），因为 DB 不可达时 boot.sh 的 `migrate` 会先退出——这是有意的测试设计，TASK.md 未把它写成缺陷。
4. **复核人非人类**：见 §0 声明。
5. **种子时刻随迁移执行时间浮动**：`0002_seed_demo` 以 `now - 5 天` 为基准，测试全部用 SQL 现算期望值对照，不依赖绝对时间；`avg_close_hours` 恒为 4.0（两张已关闭工单分别 6h、2h）。

## 7. 结论

本交付物（题面 + 初始工程 + 参考解 + verifier + 反例 + 证据）通过全部 24 条 verifier 用例，初始态可按 TASK.md 复现全部 5 类故障，两个反例被有效区分。**同意交付。**