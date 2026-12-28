"""工单 API 功能验收：列表 / 过滤 / 分页 / 新建 / 详情 / 关闭。"""
import uuid

from conftest import http, http_raw, json_body, sql

SUMMARY_FIELDS = {"id", "title", "status", "priority", "requester", "technician", "created_at", "updated_at", "closed_at"}


def _new_payload(**overrides):
    payload = {"title": "验收-" + uuid.uuid4().hex[:8], "requester": "verifier", "priority": "normal"}
    payload.update(overrides)
    return payload


def _create(app, **overrides):
    payload = _new_payload(**overrides)
    status, _, body = http("POST", app["base"] + "/api/tickets/", payload=payload)
    return status, json_body(body), payload


def _tech_id(app, name="陈建国"):
    return sql(app["db"], "SELECT id FROM tickets_technician WHERE name = %s", (name,))[0][0]


def _detail(app, ticket_id):
    status, _, body = http("GET", f"{app['base']}/api/tickets/{ticket_id}/")
    return status, json_body(body)


def test_list_matches_database(app):
    status, _, body = http("GET", app["base"] + "/api/tickets/")
    assert status == 200
    data = json_body(body)

    total = sql(app["db"], "SELECT count(*) FROM tickets_ticket")[0][0]
    assert data["count"] == total
    assert data["limit"] == 20
    assert data["offset"] == 0
    assert len(data["results"]) == min(total, 20)

    expected_ids = [r[0] for r in sql(app["db"], "SELECT id FROM tickets_ticket ORDER BY id DESC LIMIT 20")]
    assert [r["id"] for r in data["results"]] == expected_ids
    assert SUMMARY_FIELDS <= set(data["results"][0].keys())


def test_filter_by_status_and_priority(app):
    cases = [
        ("status=open", "status = %s", ("open",)),
        ("status=closed", "status = %s", ("closed",)),
        ("status=in_progress", "status = %s", ("in_progress",)),
        ("priority=high", "priority = %s", ("high",)),
        ("status=open&priority=high", "status = %s AND priority = %s", ("open", "high")),
        ("status=open&priority=low", "status = %s AND priority = %s", ("open", "low")),
    ]
    for qs, where, params in cases:
        status, _, body = http("GET", f"{app['base']}/api/tickets/?{qs}&limit=100")
        assert status == 200, qs
        data = json_body(body)
        expected = sql(app["db"], f"SELECT count(*) FROM tickets_ticket WHERE {where}", params)[0][0]
        assert data["count"] == expected, f"{qs}: count 不一致"
        assert len(data["results"]) == expected

    status, _, body = http("GET", app["base"] + "/api/tickets/?status=open&priority=high")
    assert all(r["status"] == "open" and r["priority"] == "high" for r in json_body(body)["results"])


def test_filter_by_technician(app):
    tech_id = _tech_id(app, "刘敏")
    status, _, body = http("GET", f"{app['base']}/api/tickets/?technician_id={tech_id}")
    assert status == 200
    data = json_body(body)
    expected = sql(app["db"], "SELECT count(*) FROM tickets_ticket WHERE technician_id = %s", (tech_id,))[0][0]
    assert data["count"] == expected
    assert all(r["technician"] == "刘敏" for r in data["results"])

    status, _, body = http("GET", app["base"] + "/api/tickets/?technician_id=99999999")
    assert status == 200
    assert json_body(body)["count"] == 0


def test_invalid_query_params_rejected(app):
    cases = [
        ("status=bogus", "invalid_status"),
        ("priority=urgent", "invalid_priority"),
        ("limit=0", "invalid_limit"),
        ("limit=101", "invalid_limit"),
        ("limit=abc", "invalid_limit"),
        ("offset=-1", "invalid_offset"),
        ("technician_id=abc", "invalid_technician_id"),
    ]
    for qs, error_code in cases:
        status, _, body = http("GET", f"{app['base']}/api/tickets/?{qs}")
        assert status == 400, f"{qs} 应返回 400"
        assert json_body(body)["error"] == error_code, qs


def test_pagination_slices_database_order(app):
    status, _, body = http("GET", app["base"] + "/api/tickets/?limit=3&offset=2")
    assert status == 200
    data = json_body(body)
    expected = [r[0] for r in sql(app["db"], "SELECT id FROM tickets_ticket ORDER BY id DESC LIMIT 3 OFFSET 2")]
    assert [r["id"] for r in data["results"]] == expected
    assert data["limit"] == 3 and data["offset"] == 2

    total = sql(app["db"], "SELECT count(*) FROM tickets_ticket")[0][0]
    assert data["count"] == total


def test_create_ticket_persists_and_returns_detail(app):
    tech_id = _tech_id(app, "陈建国")
    status, data, payload = _create(
        app, title="验收-新建-" + uuid.uuid4().hex[:6], requester="验收员-甲", priority="high",
        description="投影仪无画面", technician_id=tech_id,
    )
    assert status == 201, data
    assert data["title"] == payload["title"]
    assert data["status"] == "open"
    assert data["priority"] == "high"
    assert data["requester"] == "验收员-甲"
    assert data["technician"] == "陈建国"
    assert data["closed_at"] is None
    assert [e["type"] for e in data["events"]] == ["created", "assigned"]

    row = sql(
        app["db"],
        "SELECT title, status, priority, requester, technician_id, closed_at FROM tickets_ticket WHERE id = %s",
        (data["id"],),
    )[0]
    assert row == (payload["title"], "open", "high", "验收员-甲", tech_id, None)

    status2, detail = _detail(app, data["id"])
    assert status2 == 200
    assert detail["id"] == data["id"]
    assert detail["description"] == "投影仪无画面"
    assert [e["type"] for e in detail["events"]] == ["created", "assigned"]


def test_create_ticket_validation(app):
    base = app["base"] + "/api/tickets/"

    status, _, body = http("POST", base, payload={"requester": "x"})
    assert status == 400 and json_body(body)["error"] == "invalid_title"

    status, _, body = http("POST", base, payload={"title": "   ", "requester": "x"})
    assert status == 400 and json_body(body)["error"] == "invalid_title"

    status, _, body = http("POST", base, payload={"title": "缺报修人"})
    assert status == 400 and json_body(body)["error"] == "invalid_requester"

    status, _, body = http("POST", base, payload={"title": "坏优先级", "requester": "x", "priority": "urgent"})
    assert status == 400 and json_body(body)["error"] == "invalid_priority"

    status, _, body = http("POST", base, payload={"title": "坏工程师", "requester": "x", "technician_id": 99999999})
    assert status == 400 and json_body(body)["error"] == "unknown_technician"

    status, _, body = http_raw("POST", base, b"{not json")
    assert status == 400 and json_body(body)["error"] == "invalid_json"

    status, _, body = http("POST", base, payload=["not", "an", "object"])
    assert status == 400 and json_body(body)["error"] == "invalid_json"

    count = sql(app["db"], "SELECT count(*) FROM tickets_ticket WHERE title IN ('坏优先级', '坏工程师', '缺报修人')")[0][0]
    assert count == 0


def test_close_ticket_updates_database_and_events(app):
    _, created, _ = _create(app, technician_id=_tech_id(app, "刘敏"))
    ticket_id = created["id"]

    status, _, body = http(
        "POST", f"{app['base']}/api/tickets/{ticket_id}/close/", payload={"resolution_note": "已更换电源适配器"}
    )
    assert status == 200, body
    data = json_body(body)
    assert data["status"] == "closed"
    assert data["closed_at"] is not None
    assert data["resolution_note"] == "已更换电源适配器"
    assert data["events"][-1]["type"] == "closed"
    assert data["events"][-1]["note"] == "已更换电源适配器"

    row = sql(app["db"], "SELECT status, closed_at, resolution_note FROM tickets_ticket WHERE id = %s", (ticket_id,))[0]
    assert row[0] == "closed"
    assert row[1] is not None
    assert row[2] == "已更换电源适配器"

    # 已关闭的工单不能再关
    status, _, body = http("POST", f"{app['base']}/api/tickets/{ticket_id}/close/", payload={})
    assert status == 409 and json_body(body)["error"] == "already_closed"

    # 不存在的工单
    status, _, body = http("POST", f"{app['base']}/api/tickets/99999999/close/", payload={})
    assert status == 404 and json_body(body)["error"] == "not_found"

    # 详情接口能看到关闭后的状态
    status, detail = _detail(app, ticket_id)
    assert status == 200 and detail["status"] == "closed" and detail["closed_at"] is not None


def test_close_requires_technician(app):
    _, created, _ = _create(app)
    ticket_id = created["id"]
    status, _, body = http("POST", f"{app['base']}/api/tickets/{ticket_id}/close/", payload={"resolution_note": "x"})
    assert status == 409, body
    assert json_body(body)["error"] == "technician_required"
    row = sql(app["db"], "SELECT status, closed_at FROM tickets_ticket WHERE id = %s", (ticket_id,))[0]
    assert row == ("open", None)


def test_close_note_length_limit(app):
    _, created, _ = _create(app, technician_id=_tech_id(app, "赵天成"))
    ticket_id = created["id"]
    status, _, body = http(
        "POST", f"{app['base']}/api/tickets/{ticket_id}/close/", payload={"resolution_note": "x" * 1001}
    )
    assert status == 400
    assert json_body(body)["error"] == "invalid_resolution_note"
    row = sql(app["db"], "SELECT status FROM tickets_ticket WHERE id = %s", (ticket_id,))[0]
    assert row[0] == "open"


def test_detail_404_and_method_not_allowed(app):
    status, body = _detail(app, 99999999)
    assert status == 404 and body["error"] == "not_found"

    status, _, body = http("PUT", app["base"] + "/api/tickets/", payload={})
    assert status == 405 and json_body(body)["error"] == "method_not_allowed"

    status, _, body = http("GET", app["base"] + "/api/stats/summary/")
    assert status == 200