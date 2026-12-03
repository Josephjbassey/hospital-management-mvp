from django.urls import path

from . import views

app_name = "requests"

urlpatterns = [
    path("my/", views.MyRequestsView.as_view(), name="my_requests"),
    path("inbox/", views.RoleInboxView.as_view(), name="inbox"),
    path("material/new/", views.MaterialRequestCreateView.as_view(), name="material_create"),
    path("support/new/", views.SupportRequestCreateView.as_view(), name="support_create"),
    path("material/<int:pk>/action/", views.MaterialRequestActionView.as_view(), name="material_action"),
    path("support/<int:pk>/action/", views.SupportRequestActionView.as_view(), name="support_action"),
    path("equipment/", views.EquipmentRegistryView.as_view(), name="equipment_list"),
    path("equipment/<str:asset_tag>/", views.EquipmentDetailView.as_view(), name="equipment_detail"),
]
