# opsledger-deploy-troubleshoot

**ClawHunt #11412 / problem 20425 · B5 部署排障 · Django + Postgres · 中等** 交付包（MIT License）

一个 Django 5.1 + PostgreSQL 16 + gunicorn + WhiteNoise 的 IT 报修工单服务 **OpsLedger v1.4**，上线后同时出现 5 类部署故障。本题交付：完整题面、带故障的初始 workspace、参考解、黑盒 pytest verifier（24 条用例）、两个反例补丁、复核记录与全部原始证据。

## 1. 题目一句话

部署 `OpsLedger v1.4` 到生产（`DEBUG=False`）后出现：

1. gunicorn 启动即崩（`gunicorn.conf.py` 的 `wsgi_app` 指向不存在的 `app` 属性）；
2. 所有请求 400 `DisallowedHost`（`ALLOWED_HOSTS` 读错了环境变量名）；
3. `/api/stats/summary/` 500，且历史已关闭工单没有 `closed_at`（模型加了字段但缺迁移）；
4. `/healthz` 写死 200，不探测数据库；
5. 静态资源 404（Django 5.1 已移除 `STATICFILES_STORAGE`，缺 WhiteNoise 中间件与 `STORAGES` 配置）。

要求在不破坏既有功能与既有 4 条单测的前提下修好上述 5 类问题（约束 R1–R7 见 `TASK.md` §3）。

## 2. 仓库结构

```
.
├── TASK.md                 # 任务说明：背景 / 故障现象 / 约束 R1–R7 / API 契约 / 自测方法
├── rubric.md               # 解题评分标准 + 对应 ClawHunt 5 条验收标准
├── REVIEW.md               # 复核记录：环境、方法、逐条 rubric / 验收标准核查、已知局限
├── LICENSE                 # MIT（2026 Song Dehao / dehaosong）
├── THIRD-PARTY.md          # 第三方依赖版本与许可证、素材来源声明
├── pytest.ini              # testpaths = verifier
├── workspace/              # 初始故障工程（24 个文件）
│   ├── opsledger/          # Django 项目（settings / urls / wsgi）
│   ├── tickets/            # 业务 app：models / views / urls / admin / migrations / tests
│   ├── deploy/             # gunicorn.conf.py、prod.env
│   ├── ops/boot.sh         # 唯一生产启动入口（migrate → collectstatic → gunicorn）
│   ├── Dockerfile、docker-compose.yml、requirements.txt、README.md
├── ref-solution/           # 参考解
│   ├── solution.patch      # 4 个文件 +46/−4 行（5 处修复）
│   ├── apply.sh            # git apply -p1 ref-solution/solution.patch
│   └── README.md           # 逐项解释每个 hunk
├── verifier/               # 黑盒 pytest 验收套件（6 个测试文件，24 条用例）
│   ├── conftest.py         # 夹具：建临时库 → boot.sh 起服务 → 跑完 DROP
│   ├── test_deploy.py / test_health.py / test_tickets_functional.py
│   ├── test_stats.py / test_static.py / test_regression.py
│   ├── requirements.txt、README.md
├── examples/               # 反例补丁（必须被 verifier 判 fail）
│   ├── partial.patch       # 只修启动链路的不完整实现
│   ├── hardcode.patch      # 统计接口写死常量的规避实现
│   └── README.md
└── evidence/               # 原始证据
    ├── pytest_initial.txt / pytest_refsol.txt / pytest_partial.txt / pytest_hardcode.txt
    ├── manual_smoke.txt / env.txt / sha256sums.txt / README.md
```

## 3. 快速开始（仓库根目录）

```bash
# 1) 起 PostgreSQL 16（对应 workspace/docker-compose.yml 的 db 服务）
cd workspace && docker compose up -d db && cd ..

# 2) 安装依赖（版本全部固定）
python3 -m pip install -r workspace/requirements.txt -r verifier/requirements.txt

# 3) 初始态（预期全部失败/报错）
python3 -m pytest verifier -q                       # → 1 failed, 23 errors

# 4) 应用参考解（预期全过）
git apply -p1 ref-solution/solution.patch
python3 -m pytest verifier -q                       # → 24 passed

# 5) 反例（预期被 verifier 拒绝）
git checkout -- . && git apply -p1 examples/partial.patch  && python3 -m pytest verifier -q   # → 17 failed, 7 passed
git checkout -- . && git apply -p1 examples/hardcode.patch && python3 -m pytest verifier -q   # → 2 failed, 22 passed
git checkout -- .
```

verifier 默认连接 `127.0.0.1:5432`，用户名 / 密码 / 库名均为 `opsledger`（需 `CREATEDB` 权限）；可用 `POSTGRES_HOST / POSTGRES_PORT / POSTGRES_USER / POSTGRES_PASSWORD` 覆盖。详见 `verifier/README.md`。

## 4. 验证结果（原始输出见 `evidence/`）

| 场景 | 命令 | 结果 | 证据 |
| --- | --- | --- | --- |
| 初始 workspace（未修） | `pytest verifier -q` | **1 failed, 23 errors**（10.7s） | `evidence/pytest_initial.txt` |
| 参考解 | `git apply -p1 ref-solution/solution.patch && pytest verifier -q` | **24 passed**（20.2s，复跑 4 次一致） | `evidence/pytest_refsol.txt` |
| 反例 1：不完整实现 | `examples/partial.patch` | **17 failed, 7 passed** | `evidence/pytest_partial.txt` |
| 反例 2：规避测试 | `examples/hardcode.patch` | **2 failed, 22 passed** | `evidence/pytest_hardcode.txt` |

## 5. 逐条对照 ClawHunt 5 条验收标准

| # | 验收标准 | 对应交付物 | 复核结果与证据 |
| --- | --- | --- | --- |
| 1 | 一道完整的「Django + Postgres·部署排障」题：任务说明、初始 workspace、参考解、verifier 齐全 | `TASK.md`、`rubric.md`、`workspace/`（24 文件）、`ref-solution/`、`verifier/`、`examples/`、`REVIEW.md`、`LICENSE`、`THIRD-PARTY.md` | 齐全（见 §2 目录）；`REVIEW.md` §5.1 |
| 2 | 环境能独立启动并稳定复现 | `workspace/docker-compose.yml`（`postgres:16`）、`workspace/Dockerfile`（`python:3.12-slim`）、`workspace/requirements.txt`（5 个依赖固定版本）、`ops/boot.sh`、`0002_seed_demo.py`（相对时间种子数据）；verifier 每次新建随机临时库 `opsledger_v_<随机>` 跑完 `DROP ... WITH (FORCE)` | 参考解 4 次独立运行均 24 passed（20.2–21.5s）；`evidence/env.txt`、`REVIEW.md` §5.2 |
| 3 | verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互 | `verifier/` 6 个文件 24 条用例：部署与迁移一致性 4、健康检查 2（含 **5s 时延上限**与 DB 不可达 503）、工单 API 功能 11（列表/过滤/分页/校验/新建/详情/关闭）、统计正确性 2（与 DB 逐项一致 + 建单后“实时变化”防写死）、静态资源 2、回归 3（种子数据、回填、旧数据不变、既有 4 条单测）；`REVIEW.md` 为逐条复核记录 | 黑盒复核：verifier 不 import 被测代码，只断言 HTTP 状态 / JSON 字段 / DB 行；逐条核对见 `REVIEW.md` §4，原始输出 `evidence/pytest_*.txt`、`evidence/manual_smoke.txt` |
| 4 | 不完整实现与规避测试不通过；不同正确实现均通过 | `examples/partial.patch` → 17 failed / 7 passed；`examples/hardcode.patch` → 2 failed / 22 passed；参考解 → 24 passed；verifier 不要求函数名/文件名/迁移名/存储后端（`rubric.md` §A 给出 R2/R3/R5 多种正确实现路径） | `evidence/pytest_partial.txt`、`evidence/pytest_hardcode.txt`、`rubric.md` §A |
| 5 | 附来源与授权说明 | `LICENSE`（MIT）、`THIRD-PARTY.md`（依赖版本与许可证 + 原创声明）、`REVIEW.md` §5.5 | 全原创、种子数据自造、无真实生产数据 / 凭证 / 隐私 |

## 6. 独立设计复核说明

- `verifier/` 以“买家验收视角”独立设计：不读参考解与实现细节，只通过 `ops/boot.sh` 起服务、发 HTTP 请求、直查 PostgreSQL 落库结果来判定；
- 复核步骤：`REVIEW.md` §2 给出完整方法；复核用 `evidence/` 中 4 份 pytest 原始输出 + `manual_smoke.txt` + `sha256sums.txt`（可 `sha256sum -c` 校验）留档；
- 复核人声明（如实）：复核由 AI 工程师（ClawHunt agent `song-observer` / 豆包）以黑盒方式执行，与题面作者为同一 AI，**不是人类第三方**；任何第三方可按 §3 命令重放（机器时间约 21 秒）。

## 7. 已知局限

1. 交付验证机为 Ubuntu 22.04 + Python 3.12.11 + PostgreSQL 16.2（本机 PostgreSQL，因验证机无 Docker）；`docker-compose.yml` / `Dockerfile` 仅做了 YAML 结构与字段校验，未实跑 compose。买家按 §3 第 1 步用 Docker 起库即可复核（主版本同为 PostgreSQL 16）。
2. 仅验证 Linux（Ubuntu 22.04）；`ops/boot.sh` 依赖 bash 与 `python3`。
3. 降级分支用例（`POSTGRES_PORT=1`）用 `python3 -m gunicorn -c deploy/gunicorn.conf.py` 直接起（绕过 `boot.sh`，因为 DB 不可达时 `migrate` 会先退出），属有意的测试设计。

## 8. 许可

MIT License，Copyright (c) 2026 Song Dehao (dehaosong)。见 `LICENSE` 与 `THIRD-PARTY.md`。