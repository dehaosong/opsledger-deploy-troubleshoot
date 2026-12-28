# evidence · 复核证据索引

所有证据均在 2026-12-28 由 `verifier/` 实际运行产生，可按下表命令重放（需先按 `verifier/README.md` 准备好 PostgreSQL 与依赖，并把 `POSTGRES_HOST/PORT/USER/PASSWORD` 指到你的库）。

| 文件 | 场景 | 怎么复现 | 结果 |
| --- | --- | --- | --- |
| `pytest_initial.txt` | 初始 `workspace/`（未修复） | `python3 -m pytest verifier -q` | **1 failed, 23 errors**（10.7s）：`app` 夹具报 `Failed to find attribute 'app' in 'opsledger.wsgi'.` → `App failed to load.` |
| `pytest_refsol.txt` | 参考解（`git apply ref-solution/solution.patch`） | 同上 | **24 passed**（20.2s） |
| `pytest_partial.txt` | 反例 1：只修启动链路（`git apply examples/partial.patch`） | 同上 | **17 failed, 7 passed**（18.0s） |
| `pytest_hardcode.txt` | 反例 2：统计接口写死数字（`git apply examples/hardcode.patch`） | 同上 | **2 failed, 22 passed**（20.5s）：`test_stats_matches_database`、`test_stats_change_after_new_ticket_is_closed` 挂 |
| `manual_smoke.txt` | 参考解下的手工 curl 冒烟 | `bash /tmp/smoke.sh <repo>`（脚本内容即文件里的命令） | `/healthz` 200；`/api/tickets/?limit=2` 200；`/api/stats/summary/` 200 `avg_close_hours: 4.0`；`/static/admin/css/base.css` 200 text/css 22092 bytes；`/admin/login/` 200 且引用 `/static/admin/css/base.08e8df8c3104.css`；坏 Host 400；DB 不可达时 503（0.006s）；`makemigrations --check` exit 0；`manage.py test tickets` OK |
| `env.txt` | 复核环境版本 | - | Python 3.12.11 / Django 5.1.15 / PostgreSQL 16.2 / 无 Docker |
| `sha256sums.txt` | 关键文件校验和 | `sha256sum -c evidence/sha256sums.txt`（在仓库根目录） | - |

> 说明：4 份 pytest 输出都是一次会话内的完整 stdout+stderr（`-q`，含失败摘要）。临时数据库由 verifier 自动创建/删除（`opsledger_v_<随机>`），不会污染 `opsledger` 库。