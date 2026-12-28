from django.contrib import admin
from django.urls import include, path

from tickets import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz", views.healthz),
    path("api/", include("tickets.urls")),
]