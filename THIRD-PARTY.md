# THIRD-PARTY · 来源与授权说明

## 1. 本仓库内容来源

- `workspace/`（OpsLedger 应用代码、Dockerfile、docker-compose.yml、部署脚本）、`verifier/`、`ref-solution/`、`examples/`、`TASK.md`、`rubric.md`、`REVIEW.md` 均为**原创**，由作者（Song Dehao / dehaosong）为本题从零编写，以 MIT License 发布（见 `LICENSE`）。
- 种子数据（3 名工程师、8 张 IT 报修工单：标题/描述/报修人/时间）为**虚构样例数据**，不来自任何真实系统、真实工单或生产库。
- 没有复制任何第三方代码片段、题目或数据集；没有真实凭证、个人信息或生产数据。
- `deploy/prod.env` 与 `settings.py` 里的 `SECRET_KEY` 为明显的占位示例值（`...-change-me`），不是任何真实环境的密钥。

## 2. 运行依赖（由使用方通过 pip / Docker 镜像安装，未随仓库分发）

| 组件 | 版本 | 许可证 | 用途 |
| --- | --- | --- | --- |
| Django | 5.1.15 | BSD-3-Clause | Web 框架 |
| psycopg（含 psycopg-binary） | 3.3.11 | LGPL-3.0-only | PostgreSQL 驱动 |
| gunicorn | 27.0.1 | MIT | WSGI 服务器 |
| whitenoise | 6.12.0 | MIT | 生产静态文件服务 |
| pytest | 9.2.0 | MIT | verifier 测试运行器 |
| PostgreSQL | 16.x（docker 镜像 `postgres:16`） | PostgreSQL License | 数据库 |
| Python | 3.12（docker 镜像 `python:3.12-slim`） | PSF License | 运行时 |

## 3. 复核环境额外使用的工具（不随本仓库分发、不进入交付物）

| 组件 | 版本 | 说明 |
| --- | --- | --- |
| pgserver（pip 包，内置 PostgreSQL 16.2 二进制） | - | 复核机器没有 Docker，用它提供的 `initdb` / `pg_ctl` 在 `127.0.0.1:55432` 起了同版本（16.2）PostgreSQL 来跑 verifier，详见 `REVIEW.md` §2 |