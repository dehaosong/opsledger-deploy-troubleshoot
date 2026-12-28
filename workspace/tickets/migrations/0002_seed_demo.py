"""演示数据：3 名工程师 + 8 张工单（其中 2 张为已关闭的历史工单）。

固定业务时刻（相对执行迁移时的 now 前移 5 天），让统计类接口有稳定的数据可用。
"""
from datetime import timedelta

from django.db import migrations
from django.utils import timezone

TECHNICIANS = [
    ("陈建国", "hardware"),
    ("刘敏", "network"),
    ("赵天成", "facility"),
]

# (title, description, status, priority, requester, technician_name, created_offset_hours, closed_after_hours)
TICKETS = [
    ("会议室投影仪无信号", "3 号会议室投影仪接入 HDMI 后提示无信号，已更换线材无效。", "open", "high", "行政部-周敏", None, 2, None),
    ("3 楼打印机卡纸", "3 楼公共打印机进纸后卡纸，面板提示 E-04。", "in_progress", "normal", "财务部-李娜", "陈建国", 5, None),
    ("机房空调告警", "B 座机房精密空调高温告警，回风温度 31℃。", "open", "high", "运维值班-孙浩", None, 24, None),
    ("门禁读卡器失灵", "东门 2 号门禁读卡器刷卡无反应。", "closed", "normal", "安保部-吴强", "刘敏", 27, 6),
    ("VPN 无法拨入", "研发部多人反馈 VPN 拨号超时，无法获取内网地址。", "in_progress", "high", "研发部-郑凯", "刘敏", 30, None),
    ("前台电话杂音", "前台座机通话有持续电流声，已影响接听。", "closed", "low", "行政部-周敏", "陈建国", 48, 2),
    ("仓库扫码枪断连", "2 号仓扫码枪连不上 Wi-Fi，扫码后无回传。", "open", "normal", "仓储部-何静", "赵天成", 52, None),
    ("食堂刷卡机黑屏", "食堂 1 号刷卡机通电后黑屏，无法显示余额。", "in_progress", "low", "后勤部-马超", "赵天成", 72, None),
]


def seed_demo(apps, schema_editor):
    Technician = apps.get_model("tickets", "Technician")
    Ticket = apps.get_model("tickets", "Ticket")
    TicketEvent = apps.get_model("tickets", "TicketEvent")

    techs = {}
    for name, team in TECHNICIANS:
        techs[name] = Technician.objects.create(name=name, team=team, active=True)

    base = timezone.now().replace(microsecond=0) - timedelta(days=5)
    for title, desc, status, priority, requester, tech_name, created_h, closed_after_h in TICKETS:
        ticket = Ticket.objects.create(
            title=title,
            description=desc,
            status=status,
            priority=priority,
            requester=requester,
            technician=techs.get(tech_name),
        )
        created_at = base + timedelta(hours=created_h)
        updated_at = created_at + timedelta(hours=closed_after_h or 0)
        Ticket.objects.filter(pk=ticket.pk).update(created_at=created_at, updated_at=updated_at)

        TicketEvent.objects.create(ticket=ticket, event_type="created", note=f"创建工单（优先级 {priority}）")
        if tech_name:
            TicketEvent.objects.create(ticket=ticket, event_type="assigned", note=f"指派给 {tech_name}")
        if status == "closed":
            TicketEvent.objects.create(ticket=ticket, event_type="closed", note="现场处理完成")


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_demo, migrations.RunPython.noop),
    ]