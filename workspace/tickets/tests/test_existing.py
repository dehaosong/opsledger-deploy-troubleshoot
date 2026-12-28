"""既有单元测试（v1.3 起就在 CI 里跑，保证既有接口行为不被破坏）。"""
import json

from django.test import TestCase
from django.urls import reverse

from tickets.models import Technician, Ticket


class TicketApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tech = Technician.objects.create(name="测试工程师", team="hardware")

    def _post(self, url, payload):
        return self.client.post(url, data=json.dumps(payload), content_type="application/json")

    def test_seed_data_is_present(self):
        self.assertGreaterEqual(Ticket.objects.count(), 8)
        self.assertGreaterEqual(Technician.objects.count(), 4)

    def test_list_tickets_and_filter(self):
        resp = self.client.get("/api/tickets/", {"status": "open"})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["count"], Ticket.objects.filter(status="open").count())
        self.assertTrue(all(t["status"] == "open" for t in body["results"]))

    def test_create_then_close_ticket(self):
        resp = self._post(
            "/api/tickets/",
            {
                "title": "单测：新的报修",
                "requester": "单测-张三",
                "priority": "high",
                "technician_id": self.tech.id,
            },
        )
        self.assertEqual(resp.status_code, 201)
        ticket_id = resp.json()["id"]

        detail = self.client.get(f"/api/tickets/{ticket_id}/").json()
        self.assertEqual(detail["status"], "open")
        self.assertEqual(detail["technician"], self.tech.name)

        closed = self._post(f"/api/tickets/{ticket_id}/close/", {"resolution_note": "已更换配件"})
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(closed.json()["status"], "closed")
        self.assertIsNotNone(closed.json()["closed_at"])
        self.assertEqual(closed.json()["resolution_note"], "已更换配件")

    def test_stats_summary_shape(self):
        body = self.client.get("/api/stats/summary/").json()
        self.assertEqual(set(body["by_status"]), {"open", "in_progress", "closed"})
        self.assertEqual(sum(body["by_status"].values()), Ticket.objects.count())
        self.assertIn("avg_close_hours", body)
        self.assertEqual(body["tickets_without_close_time"], 0)
        self.assertIsNotNone(body["avg_close_hours"])