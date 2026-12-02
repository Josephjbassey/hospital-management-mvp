from django import forms

from .models import MaterialRequest, SupportRequest

INPUT_CLASS = (
    "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
    "focus:border-teal-500 focus:ring-teal-500 bg-white"
)


class MaterialRequestForm(forms.ModelForm):
    class Meta:
        model = MaterialRequest
        fields = ["ward", "items", "quantity", "urgency", "routed_to_role"]
        widgets = {
            "ward": forms.Select(attrs={"class": INPUT_CLASS}),
            "items": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 3, "placeholder": "e.g. Sterile gloves, IV cannulas"}),
            "quantity": forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "e.g. 2 boxes"}),
            "urgency": forms.Select(attrs={"class": INPUT_CLASS}),
            "routed_to_role": forms.Select(attrs={"class": INPUT_CLASS}),
        }


class SupportRequestForm(forms.ModelForm):
    class Meta:
        model = SupportRequest
        fields = ["ward", "category", "description", "urgency", "routed_to_role"]
        widgets = {
            "ward": forms.Select(attrs={"class": INPUT_CLASS}),
            "category": forms.Select(attrs={"class": INPUT_CLASS}),
            "description": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 3, "placeholder": "Operational details only — do not include patient clinical records."}),
            "urgency": forms.Select(attrs={"class": INPUT_CLASS}),
            "routed_to_role": forms.Select(attrs={"class": INPUT_CLASS}),
        }
