"""回归：种子数据、迁移回填、既有工单不受新操作影响。"""
import uuid

from conftest import http, json_body, sql


def test_seed_data_present(app):
    titles = {r[0] for r in sql(app["db"], "SELECT title FROM tickets_ticket")}
    assert {"会议室投影仪无信号", "门禁读卡器失灵", "食堂刷卡机黑屏"} <= titles
    technicians = {r[0] for r in sql(app["db"], "SELECT name FROM tickets_technician")}
    assert {"陈建国", "刘敏", "赵天成"} <= technicians


def test_seeded_closed_tickets_were_backfilled(app):
    rows = sql(
        app["db"],
        "SELECT count(*), count(closed_at), bool_and(closed_at >= created_at) "
        "FROM tickets_ticket WHERE status = 'closed'",
    )[0]
    total, with_time, ordered = rows
    assert total >= 2
    assert with_time == total, "历史已关闭工单的 closed_at 必须由迁移回填（用 updated_at）"
    assert ordered, "关闭时间不能早于创建时间"


def test_existing_tickets_not_modified_by_new_operations(app):
    query = (
        "SELECT id, title, status, priority, requester, technician_id, created_at, updated_at "
        "FROM tickets_ticket ORDER BY id LIMIT 8"
    )
    before = sql(app["db"], query)

    tech_id = sql(app["db"], "SELECT id FROM tickets_technician LIMIT 1")[0][0]
    status, _, body = http(
        "POST",
        app["base"] + "/api/tickets/",
        payload={"title": "回归-" + uuid.uuid4().hex[:6], "requester": "verifier", "technician_id": tech_id},
    )
    assert status == 201
    ticket_id = json_body(body)["id"]
    status, _, _ = http("POST", f"{app['base']}/api/tickets/{ticket_id}/close/", payload={"resolution_note": "done"})
    assert status == 200

    after = sql(app["db"], query)
    assert before == after, "新建/关闭新工单不应改动既有工单记录"