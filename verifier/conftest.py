"""OpsLedger v1.4 部署排障 · verifier 公共夹具。

verifier 只通过「公开行为」验证：起进程（ops/boot.sh）、发 HTTP 请求、直接查 PostgreSQL 落库结果，
不 import workspace 里的任何 Django 代码，因此不绑定具体实现写法。

需要的环境变量（默认值对应 workspace/docker-compose.yml 的 db 服务）：
  POSTGRES_HOST=127.0.0.1  POSTGRES_PORT=5432  POSTGRES_USER=opsledger  POSTGRES_PASSWORD=opsledger
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import psycopg
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_SRC = REPO_ROOT / "workspace"

PG_HOST = os.environ.get("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
PG_USER = os.environ.get("POSTGRES_USER", "opsledger")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "opsledger")

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "staticfiles", ".pytest_cache", ".git")

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# --------------------------------------------------------------------------- #
# HTTP / port helpers
# --------------------------------------------------------------------------- #
def http(method, url, payload=None, headers=None, timeout=10):
    """返回 (status_code, headers_dict, body_bytes)；4xx/5xx 不抛异常。"""
    hdrs = dict(headers or {})
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def http_raw(method, url, data_bytes, headers=None, timeout=10):
    """发送原始字节请求体（用于构造非法 JSON）。"""
    hdrs = dict(headers or {})
    hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data_bytes, method=method, headers=hdrs)
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def json_body(body_bytes):
    return json.loads(body_bytes.decode("utf-8"))


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_port(port, proc, log_path, timeout=60.0):
    """等待端口可连接；进程提前退出则带着日志尾部报错，便于定位。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                f"服务进程在端口 {port} 就绪前退出（returncode={proc.returncode}）。日志尾部：\n"
                + _tail(log_path)
            )
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.25)
    raise RuntimeError(f"等待端口 {port} 超时（{timeout:.0f}s）。日志尾部：\n" + _tail(log_path))


def _tail(path, n_lines=120):
    try:
        lines = Path(path).read_text(errors="replace").splitlines()
    except OSError:
        return "(no log)"
    return "\n".join(lines[-n_lines:])


def stop_process(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), 15)
    except (ProcessLookupError, PermissionError):
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), 9)
        except (ProcessLookupError, PermissionError):
            proc.kill()


# --------------------------------------------------------------------------- #
# Database helpers
# --------------------------------------------------------------------------- #
def _admin_conn():
    return psycopg.connect(
        host=PG_HOST, port=PG_PORT, user=PG_USER, password=PG_PASSWORD, dbname="postgres", autocommit=True
    )


def create_database():
    name = "opsledger_v_" + uuid.uuid4().hex[:10]
    with _admin_conn() as conn:
        conn.execute(f'CREATE DATABASE "{name}"')
    return name


def drop_database(name):
    try:
        with _admin_conn() as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    except Exception:  # 清理失败不影响测试结论
        pass


def sql(dbname, query, params=None):
    """直接查 PostgreSQL，返回所有行（tuple 列表）。"""
    with psycopg.connect(
        host=PG_HOST, port=PG_PORT, user=PG_USER, password=PG_PASSWORD, dbname=dbname, autocommit=True
    ) as conn:
        cur = conn.execute(query, params or ())
        return cur.fetchall()


# --------------------------------------------------------------------------- #
# App launchers
# --------------------------------------------------------------------------- #
def app_env(dbname, port, **overrides):
    """模拟生产环境：deploy/prod.env 之外的部署者环境变量由这里注入。"""
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "LANG": "C.UTF-8",
        "PYTHONUNBUFFERED": "1",
        "DJANGO_DEBUG": "0",
        "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost",
        "POSTGRES_HOST": PG_HOST,
        "POSTGRES_PORT": str(PG_PORT),
        "POSTGRES_USER": PG_USER,
        "POSTGRES_PASSWORD": PG_PASSWORD,
        "POSTGRES_DB": dbname,
        "APP_PORT": str(port),
        "GUNICORN_WORKERS": "1",
    }
    env.update({k: str(v) for k, v in overrides.items()})
    return env


def copy_workspace(dest_parent, name="workspace"):
    dest = Path(dest_parent) / name
    shutil.copytree(WORKSPACE_SRC, dest, ignore=IGNORE)
    return dest


def launch_boot(work_dir, dbname, port, log_path):
    """按生产方式启动：bash ops/boot.sh（加载 prod.env → migrate → collectstatic → gunicorn）。"""
    log_file = open(log_path, "wb")
    proc = subprocess.Popen(
        ["bash", "ops/boot.sh"],
        cwd=str(work_dir),
        env=app_env(dbname, port),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    proc._log_file = log_file  # 防止被 GC 提前关闭
    return proc


def launch_gunicorn(work_dir, dbname, port, log_path, pg_port="1"):
    """绕过 boot.sh 直接起 gunicorn（用于「数据库不可达」场景：migrate 会先失败，不能再走 boot.sh）。"""
    log_file = open(log_path, "wb")
    proc = subprocess.Popen(
        [sys.executable, "-m", "gunicorn", "-c", "deploy/gunicorn.conf.py"],
        cwd=str(work_dir),
        env=app_env(dbname, port, POSTGRES_PORT=pg_port),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    proc._log_file = log_file
    return proc


# --------------------------------------------------------------------------- #
# Session fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def app(tmp_path_factory):
    """主服务实例：workspace 当前状态 + ops/boot.sh，连一个全新数据库。"""
    tmp = tmp_path_factory.mktemp("opsledger_app")
    work = copy_workspace(tmp)
    dbname = create_database()
    port = free_port()
    log_path = tmp / "boot.log"
    proc = launch_boot(work, dbname, port, log_path)
    handle = {
        "base": f"http://127.0.0.1:{port}",
        "port": port,
        "work": work,
        "db": dbname,
        "log": log_path,
        "proc": proc,
        "env": app_env(dbname, port),
    }
    try:
        wait_for_port(port, proc, log_path, timeout=60.0)
        # 端口通不代表 worker 已经能处理请求：轮询 /healthz 直到有响应
        deadline = time.time() + 20
        last_err = None
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(
                    f"服务进程已退出（returncode={proc.returncode}），/healthz 无响应。日志尾部：\n" + _tail(log_path)
                )
            try:
                http("GET", handle["base"] + "/healthz", timeout=5)
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                time.sleep(0.3)
        else:
            raise RuntimeError(f"/healthz 一直没有响应：{last_err}\n" + _tail(log_path))
        yield handle
    finally:
        stop_process(proc)
        drop_database(dbname)


@pytest.fixture(scope="session")
def degraded(tmp_path_factory):
    """次要实例：同一个 workspace，但把数据库端口指向不可达端口，用来验 /healthz 的 503 分支。"""
    tmp = tmp_path_factory.mktemp("opsledger_degraded")
    work = copy_workspace(tmp)
    port = free_port()
    log_path = tmp / "gunicorn_degraded.log"
    proc = launch_gunicorn(work, "opsledger", port, log_path, pg_port="1")
    handle = {
        "base": f"http://127.0.0.1:{port}",
        "port": port,
        "work": work,
        "log": log_path,
        "proc": proc,
    }
    try:
        wait_for_port(port, proc, log_path, timeout=30.0)
        yield handle
    finally:
        stop_process(proc)


@pytest.fixture(scope="session")
def db(app):
    return app["db"]


def pytest_report_header(config):
    return (
        f"opsledger verifier: POSTGRES_HOST={PG_HOST} POSTGRES_PORT={PG_PORT} "
        f"POSTGRES_USER={PG_USER} | workspace={WORKSPACE_SRC}"
    )