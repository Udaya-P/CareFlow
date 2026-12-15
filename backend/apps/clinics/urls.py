from django.urls import path

from apps.clinics import views
from apps.doctors.views import DepartmentDoctorsView

urlpatterns = [
    path("clinics/", views.ClinicListView.as_view(), name="clinic-list"),
    path("clinics/<uuid:pk>/", views.ClinicDetailView.as_view(), name="clinic-detail"),
    path(
        "clinics/<uuid:pk>/departments/",
        views.ClinicDepartmentsView.as_view(),
        name="clinic-departments",
    ),
    path(
        "departments/<uuid:pk>/doctors/",
        DepartmentDoctorsView.as_view(),
        name="department-doctors",
    ),
]
