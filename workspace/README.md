# OpsLedger v1.4（初始 workspace）

内部 IT 报修工单服务：Django 5.1 + PostgreSQL 16，生产由 gunicorn 提供服务。

## 本地起库（任选其一）

```bash
# 1) docker compose 只起数据库
docker compose up -d db

# 2) 已有 PostgreSQL 16，按 deploy/prod.env 里的默认值建库建用户即可
```

默认连接参数：`POSTGRES_HOST=db`（本机跑就传 `127.0.0.1`）、`POSTGRES_PORT=5432`、`POSTGRES_USER=opsledger`、`POSTGRES_PASSWORD=opsledger`、`POSTGRES_DB=opsledger`。

## 安装依赖

```bash
python3 -m pip install -r requirements.txt
```

## 生产启动（部署方式）

```bash
POSTGRES_HOST=127.0.0.1 bash ops/boot.sh
```

`ops/boot.sh` 会：加载 `deploy/prod.env` → `manage.py migrate` → `manage.py collectstatic` → `gunicorn -c deploy/gunicorn.conf.py`。

## 接口一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/healthz` | 健康检查（负载均衡探针） |
| GET | `/api/tickets/` | 工单列表，支持 `status`、`priority`、`technician_id`、`limit`、`offset` |
| POST | `/api/tickets/` | 新建工单 |
| GET | `/api/tickets/<id>/` | 工单详情（含事件时间线） |
| POST | `/api/tickets/<id>/close/` | 关闭工单 |
| GET | `/api/stats/summary/` | 状态分布 / 高优待处理 / 平均关闭时长 |
| GET | `/admin/` | Django Admin |

## 既有单元测试

```bash
POSTGRES_HOST=127.0.0.1 python3 manage.py test tickets
```