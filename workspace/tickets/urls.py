from django.urls import path

from . import views

urlpatterns = [
    path("tickets/", views.ticket_collection, name="ticket-collection"),
    path("tickets/<int:pk>/", views.ticket_detail, name="ticket-detail"),
    path("tickets/<int:pk>/close/", views.ticket_close, name="ticket-close"),
    path("stats/summary/", views.stats_summary, name="stats-summary"),
]