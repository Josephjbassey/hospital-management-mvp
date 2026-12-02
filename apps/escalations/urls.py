from django.urls import path

from . import views

app_name = "escalations"

urlpatterns = [
    path("", views.EscalationInboxView.as_view(), name="inbox"),
    path("create/", views.EscalationCreateView.as_view(), name="create"),
    path("<int:pk>/action/", views.EscalationActionView.as_view(), name="action"),
    path("badge/", views.NotificationBadgeView.as_view(), name="notification_badge"),
]
