from django.urls import path

from . import views

app_name = "patients"

urlpatterns = [
    path("ward/", views.WardDashboardView.as_view(), name="ward_dashboard"),
    path("lookup/", views.PatientWristbandLookupView.as_view(), name="wristband_lookup"),
    path("onboard/", views.PatientOnboardView.as_view(), name="onboard"),
    path("<int:pk>/", views.PatientDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.PatientUpdateView.as_view(), name="edit"),
    path("<int:patient_id>/records/add/", views.PatientRecordCreateView.as_view(), name="record_add"),
    path("records/<int:pk>/edit/", views.PatientRecordUpdateView.as_view(), name="record_edit"),
    path("<int:patient_id>/consent/withdraw/", views.ConsentWithdrawView.as_view(), name="consent_withdraw"),
    path("<int:patient_id>/transfer/", views.PatientTransferView.as_view(), name="transfer"),
]
