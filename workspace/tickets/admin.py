from django.contrib import admin

from .models import Technician, Ticket, TicketEvent


@admin.register(Technician)
class TechnicianAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "team", "active")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "status", "priority", "requester", "technician", "closed_at")
    list_filter = ("status", "priority")


@admin.register(TicketEvent)
class TicketEventAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "event_type", "created_at")