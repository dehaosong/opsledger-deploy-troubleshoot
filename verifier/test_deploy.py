"""部署健康度：启动链路、Host 校验、迁移一致性、既有单测。"""
import subprocess
import sys

from conftest import http


def test_unknown_host_is_rejected(app):
    """ALLOWED_HOSTS 不能是 '*'：陌生 Host 必须被 400 拒绝。"""
    status, _, _ = http("GET", app["base"] + "/healthz", headers={"Host": "evil.example.com"})
    assert status == 400, f"陌生 Host 应返回 400，实际 {status}"


def test_migrations_in_sync_with_models(app):
    proc = subprocess.run(
        [sys.executable, "manage.py", "makemigrations", "--check", "--dry-run"],
        cwd=str(app["work"]),
        env=app["env"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, "还有未生成的迁移：\n" + proc.stdout[-2000:] + proc.stderr[-2000:]


def test_no_unapplied_migrations(app):
    proc = subprocess.run(
        [sys.executable, "manage.py", "migrate", "--check"],
        cwd=str(app["work"]),
        env=app["env"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, "存在未应用的迁移：\n" + proc.stdout[-2000:] + proc.stderr[-2000:]


def test_existing_unit_tests_pass(app):
    """workspace 自带单测（manage.py test tickets）必须在修复后通过。"""
    proc = subprocess.run(
        [sys.executable, "manage.py", "test", "tickets", "--verbosity", "1"],
        cwd=str(app["work"]),
        env=app["env"],
        capture_output=True,
        text=True,
        timeout=240,
    )
    assert proc.returncode == 0, "既有单测未通过：\n" + (proc.stderr or proc.stdout)[-3000:]