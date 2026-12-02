from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("", views.FacilityAuditLogView.as_view(), name="facility_log"),
    path("patient/<int:patient_id>/", views.PatientAuditTrailView.as_view(), name="patient_trail"),
]
