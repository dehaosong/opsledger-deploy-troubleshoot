"""静态文件：DEBUG=False 生产模式下也要能访问 /static/。"""

from conftest import http


def test_admin_css_served_in_production(app):
    status, headers, body = http("GET", app["base"] + "/static/admin/css/base.css")
    assert status == 200, f"生产模式下 /static/admin/css/base.css 应返回 200，实际 {status}"
    content_type = headers.get("Content-Type", "")
    assert content_type.startswith("text/css"), content_type
    assert len(body) > 5000
    assert b"body" in body


def test_admin_login_page_loads_with_static_link(app):
    status, _, body = http("GET", app["base"] + "/admin/login/")
    assert status == 200
    html = body.decode("utf-8", errors="replace")
    assert "/static/admin/css/base" in html, "admin 登录页应引用 /static/admin/css/base*.css"