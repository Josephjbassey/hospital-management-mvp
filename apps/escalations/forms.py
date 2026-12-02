from django import forms

from apps.accounts.models import User
from apps.patients.models import Patient
from apps.wards.mixins import get_current_ward_ids
from apps.wards.models import Ward

from .models import Escalation

INPUT_CLASS = (
    "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
    "focus:border-teal-500 focus:ring-teal-500 bg-white"
)


class EscalationCreateForm(forms.ModelForm):
    class Meta:
        model = Escalation
        fields = [
            "ward",
            "patient",
            "target_type",
            "target_role",
            "target_user",
            "urgency",
            "reason",
        ]
        widgets = {
            "ward": forms.Select(attrs={"class": INPUT_CLASS}),
            "patient": forms.Select(attrs={"class": INPUT_CLASS}),
            "target_type": forms.Select(attrs={"class": INPUT_CLASS}),
            "target_role": forms.Select(attrs={"class": INPUT_CLASS}),
            "target_user": forms.Select(attrs={"class": INPUT_CLASS}),
            "urgency": forms.Select(attrs={"class": INPUT_CLASS}),
            "reason": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].required = False
        self.fields["target_user"].required = False
        self.fields["target_user"].queryset = User.objects.filter(
            is_active=True, role__in=User.CLINICAL_ROLES
        )
        if user is not None:
            ward_ids = get_current_ward_ids(user)
            self.fields["ward"].queryset = Ward.objects.filter(pk__in=ward_ids)
            self.fields["patient"].queryset = Patient.objects.filter(
                current_ward_id__in=ward_ids, is_archived=False
            )
