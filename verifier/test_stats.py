"""统计摘要接口：必须基于数据库真实计算（新建/关闭工单后数字要跟着变）。"""
import uuid

from conftest import http, json_body, sql


def _stats(app):
    status, _, body = http("GET", app["base"] + "/api/stats/summary/")
    assert status == 200
    return json_body(body)


def test_stats_matches_database(app):
    data = _stats(app)

    rows = dict(sql(app["db"], "SELECT status, count(*) FROM tickets_ticket GROUP BY status"))
    assert data["by_status"] == {
        "open": rows.get("open", 0),
        "in_progress": rows.get("in_progress", 0),
        "closed": rows.get("closed", 0),
    }

    high_open = sql(app["db"], "SELECT count(*) FROM tickets_ticket WHERE status = 'open' AND priority = 'high'")[0][0]
    assert data["open_high_priority"] == high_open
    assert data["tickets_without_close_time"] == 0

    expected_avg = sql(
        app["db"],
        "SELECT EXTRACT(EPOCH FROM AVG(closed_at - created_at)) / 3600.0 "
        "FROM tickets_ticket WHERE status = 'closed' AND closed_at IS NOT NULL",
    )[0][0]
    assert expected_avg is not None, "种子数据里应至少有 2 张已关闭且带关闭时间的工单"
    assert data["avg_close_hours"] is not None
    assert abs(data["avg_close_hours"] - round(float(expected_avg), 2)) <= 0.02


def test_stats_change_after_new_ticket_is_closed(app):
    before = _stats(app)
    tech_id = sql(app["db"], "SELECT id FROM tickets_technician LIMIT 1")[0][0]

    status, _, body = http(
        "POST",
        app["base"] + "/api/tickets/",
        payload={"title": "验收-统计-" + uuid.uuid4().hex[:6], "requester": "verifier", "priority": "normal", "technician_id": tech_id},
    )
    assert status == 201
    ticket_id = json_body(body)["id"]

    mid = _stats(app)
    assert mid["by_status"]["open"] == before["by_status"]["open"] + 1

    status, _, body = http("POST", f"{app['base']}/api/tickets/{ticket_id}/close/", payload={"resolution_note": "ok"})
    assert status == 200

    after = _stats(app)
    assert after["by_status"]["closed"] == before["by_status"]["closed"] + 1
    assert after["by_status"]["open"] == before["by_status"]["open"]
    assert after["avg_close_hours"] is not None
    assert after["avg_close_hours"] <= before["avg_close_hours"]
    assert after["tickets_without_close_time"] == 0