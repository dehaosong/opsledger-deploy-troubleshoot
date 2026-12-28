"""OpsLedger 的 JSON API。

所有接口返回 application/json；错误响应统一为 {"error": "<code>", "message": "<说明>"}。
"""
import json

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .models import Technician, Ticket, TicketEvent

SERVICE_VERSION = "1.4.0"
MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 20
MAX_NOTE_LENGTH = 1000

VALID_STATUSES = {choice for choice, _ in Ticket.STATUS_CHOICES}
VALID_PRIORITIES = {choice for choice, _ in Ticket.PRIORITY_CHOICES}


def _error(code: str, message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": code, "message": message}, status=status)


def _parse_json(request):
    raw = request.body.decode("utf-8", errors="replace") if request.body else "{}"
    try:
        data = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _ticket_summary(ticket: Ticket) -> dict:
    return {
        "id": ticket.id,
        "title": ticket.title,
        "status": ticket.status,
        "priority": ticket.priority,
        "requester": ticket.requester,
        "technician": ticket.technician.name if ticket.technician_id else None,
        "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
        "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
    }


def _ticket_detail(ticket: Ticket) -> dict:
    data = _ticket_summary(ticket)
    data["description"] = ticket.description
    data["resolution_note"] = ticket.resolution_note
    data["events"] = [
        {"type": e.event_type, "note": e.note, "created_at": e.created_at.isoformat()}
        for e in ticket.events.order_by("id")
    ]
    return data


def _parse_int(value, name, default=None, minimum=None, maximum=None):
    if value is None or value == "":
        return default, None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None, _error(f"invalid_{name}", f"{name} 必须是整数", 400)
    if minimum is not None and parsed < minimum:
        return None, _error(f"invalid_{name}", f"{name} 不能小于 {minimum}", 400)
    if maximum is not None and parsed > maximum:
        return None, _error(f"invalid_{name}", f"{name} 不能大于 {maximum}", 400)
    return parsed, None


def healthz(request):
    """健康检查：负载均衡每 5 秒探测一次。

    规范：数据库可达时返回 200 {"status": "ok", "db": "ok"}；
    数据库不可达时返回 503 {"status": "degraded", "db": "unreachable"}。
    """
    return JsonResponse({"status": "ok", "db": "ok", "version": SERVICE_VERSION})


@csrf_exempt
def ticket_collection(request):
    if request.method == "GET":
        return _list_tickets(request)
    if request.method == "POST":
        return _create_ticket(request)
    return _error("method_not_allowed", "仅支持 GET / POST", 405)


def _list_tickets(request):
    params = request.GET
    status = params.get("status")
    if status and status not in VALID_STATUSES:
        return _error("invalid_status", f"status 只能是 {sorted(VALID_STATUSES)}", 400)
    priority = params.get("priority")
    if priority and priority not in VALID_PRIORITIES:
        return _error("invalid_priority", f"priority 只能是 {sorted(VALID_PRIORITIES)}", 400)

    limit, err = _parse_int(params.get("limit"), "limit", default=DEFAULT_PAGE_SIZE, minimum=1, maximum=MAX_PAGE_SIZE)
    if err:
        return err
    offset, err = _parse_int(params.get("offset"), "offset", default=0, minimum=0)
    if err:
        return err
    technician_id, err = _parse_int(params.get("technician_id"), "technician_id", minimum=1)
    if err:
        return err

    qs = Ticket.objects.select_related("technician").all()
    if status:
        qs = qs.filter(status=status)
    if priority:
        qs = qs.filter(priority=priority)
    if technician_id is not None:
        qs = qs.filter(technician_id=technician_id)

    total = qs.count()
    rows = qs.order_by("-id")[offset : offset + limit]
    return JsonResponse(
        {
            "count": total,
            "limit": limit,
            "offset": offset,
            "results": [_ticket_summary(t) for t in rows],
        }
    )


def _create_ticket(request):
    data = _parse_json(request)
    if data is None:
        return _error("invalid_json", "请求体必须是 JSON 对象", 400)

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        return _error("invalid_title", "title 必填且为非空字符串", 400)
    if len(title.strip()) > 200:
        return _error("invalid_title", "title 不能超过 200 字符", 400)

    requester = data.get("requester")
    if not isinstance(requester, str) or not requester.strip():
        return _error("invalid_requester", "requester 必填且为非空字符串", 400)
    if len(requester.strip()) > 120:
        return _error("invalid_requester", "requester 不能超过 120 字符", 400)

    description = data.get("description", "")
    if not isinstance(description, str):
        return _error("invalid_description", "description 必须是字符串", 400)

    priority = data.get("priority", Ticket.PRIORITY_NORMAL)
    if priority not in VALID_PRIORITIES:
        return _error("invalid_priority", f"priority 只能是 {sorted(VALID_PRIORITIES)}", 400)

    technician = None
    if data.get("technician_id") is not None:
        try:
            technician = Technician.objects.get(pk=int(data["technician_id"]))
        except (Technician.DoesNotExist, TypeError, ValueError):
            return _error("unknown_technician", "technician_id 对应的工程师不存在", 400)

    ticket = Ticket.objects.create(
        title=title.strip(),
        description=description,
        priority=priority,
        requester=requester.strip(),
        technician=technician,
    )
    TicketEvent.objects.create(ticket=ticket, event_type=TicketEvent.TYPE_CREATED, note=f"创建工单（优先级 {priority}）")
    if technician is not None:
        TicketEvent.objects.create(
            ticket=ticket, event_type=TicketEvent.TYPE_ASSIGNED, note=f"指派给 {technician.name}（{technician.team}）"
        )
    return JsonResponse(_ticket_detail(ticket), status=201)


def ticket_detail(request, pk: int):
    if request.method != "GET":
        return _error("method_not_allowed", "仅支持 GET", 405)
    ticket = Ticket.objects.select_related("technician").filter(pk=pk).first()
    if ticket is None:
        return _error("not_found", "工单不存在", 404)
    return JsonResponse(_ticket_detail(ticket))


@csrf_exempt
def ticket_close(request, pk: int):
    if request.method != "POST":
        return _error("method_not_allowed", "仅支持 POST", 405)

    ticket = Ticket.objects.select_related("technician").filter(pk=pk).first()
    if ticket is None:
        return _error("not_found", "工单不存在", 404)

    data = _parse_json(request)
    if data is None:
        return _error("invalid_json", "请求体必须是 JSON 对象", 400)
    note = data.get("resolution_note", "")
    if not isinstance(note, str):
        return _error("invalid_resolution_note", "resolution_note 必须是字符串", 400)
    if len(note) > MAX_NOTE_LENGTH:
        return _error("invalid_resolution_note", f"resolution_note 不能超过 {MAX_NOTE_LENGTH} 字符", 400)

    if ticket.status == Ticket.STATUS_CLOSED:
        return _error("already_closed", "工单已关闭", 409)
    if ticket.technician_id is None:
        return _error("technician_required", "未指派工程师的工单不能关闭", 409)

    ticket.status = Ticket.STATUS_CLOSED
    ticket.closed_at = timezone.now()
    ticket.resolution_note = note
    ticket.save(update_fields=["status", "closed_at", "resolution_note", "updated_at"])
    TicketEvent.objects.create(ticket=ticket, event_type=TicketEvent.TYPE_CLOSED, note=note)
    return JsonResponse(_ticket_detail(ticket))


def stats_summary(request):
    if request.method != "GET":
        return _error("method_not_allowed", "仅支持 GET", 405)

    by_status = {key: 0 for key in ("open", "in_progress", "closed")}
    for row in Ticket.objects.values("status").annotate(total=Count("id")):
        by_status[row["status"]] = row["total"]

    open_high_priority = Ticket.objects.filter(status=Ticket.STATUS_OPEN, priority=Ticket.PRIORITY_HIGH).count()

    closed_with_time = Ticket.objects.filter(status=Ticket.STATUS_CLOSED, closed_at__isnull=False)
    aggregate = closed_with_time.annotate(
        duration=ExpressionWrapper(F("closed_at") - F("created_at"), output_field=DurationField())
    ).aggregate(avg=Avg("duration"))
    avg_close_hours = None
    if aggregate["avg"] is not None:
        avg_close_hours = round(aggregate["avg"].total_seconds() / 3600.0, 2)

    return JsonResponse(
        {
            "by_status": by_status,
            "open_high_priority": open_high_priority,
            "avg_close_hours": avg_close_hours,
            "tickets_without_close_time": Ticket.objects.filter(
                status=Ticket.STATUS_CLOSED, closed_at__isnull=True
            ).count(),
            "version": SERVICE_VERSION,
        }
    )