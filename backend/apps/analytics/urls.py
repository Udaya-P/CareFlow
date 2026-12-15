from django.urls import path

from apps.analytics import views

urlpatterns = [
    path("analytics/admin/", views.AdminAnalyticsView.as_view(), name="analytics-admin"),
    path(
        "analytics/doctor/", views.DoctorAnalyticsView.as_view(), name="analytics-doctor"
    ),
]
