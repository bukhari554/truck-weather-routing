from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health),
    path("geocode/", views.geocode_search),
    path("plan/", views.plan),
    path("heatmap/", views.heatmap),
]
