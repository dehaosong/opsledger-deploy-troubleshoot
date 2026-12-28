from django.db import models


class Technician(models.Model):
    name = models.CharField(max_length=80)
    team = models.CharField(max_length=40, default="general")
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.team})"


class Ticket(models.Model):
    STATUS_OPEN = "open"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_OPEN, "open"),
        (STATUS_IN_PROGRESS, "in_progress"),
        (STATUS_CLOSED, "closed"),
    ]

    PRIORITY_LOW = "low"
    PRIORITY_NORMAL = "normal"
    PRIORITY_HIGH = "high"
    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "low"),
        (PRIORITY_NORMAL, "normal"),
        (PRIORITY_HIGH, "high"),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL)
    requester = models.CharField(max_length=120)
    technician = models.ForeignKey(
        Technician, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"#{self.pk} {self.title} [{self.status}]"


class TicketEvent(models.Model):
    TYPE_CREATED = "created"
    TYPE_ASSIGNED = "assigned"
    TYPE_CLOSED = "closed"
    TYPE_CHOICES = [
        (TYPE_CREATED, "created"),
        (TYPE_ASSIGNED, "assigned"),
        (TYPE_CLOSED, "closed"),
    ]

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"#{self.ticket_id} {self.event_type}"