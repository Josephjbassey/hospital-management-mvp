from django import forms

from .models import Equipment, InventoryItem, MaterialRequest, SupportRequest

INPUT_CLASS = (
    "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
    "focus:border-teal-500 focus:ring-teal-500 bg-white"
)


class MaterialRequestForm(forms.ModelForm):
    class Meta:
        model = MaterialRequest
        fields = ["ward", "inventory_item", "items", "quantity", "urgency", "routed_to_role"]
        widgets = {
            "ward": forms.Select(attrs={"class": INPUT_CLASS}),
            "inventory_item": forms.Select(attrs={"class": INPUT_CLASS}),
            "items": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2, "placeholder": "e.g. Sterile gloves, IV cannulas, or reagent kit"}),
            "quantity": forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "e.g. 2 boxes"}),
            "urgency": forms.Select(attrs={"class": INPUT_CLASS}),
            "routed_to_role": forms.Select(attrs={"class": INPUT_CLASS}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["inventory_item"].required = False
        self.fields["inventory_item"].queryset = InventoryItem.objects.all()


class SupportRequestForm(forms.ModelForm):
    class Meta:
        model = SupportRequest
        fields = ["ward", "category", "equipment", "downtime_status", "description", "urgency", "routed_to_role"]
        widgets = {
            "ward": forms.Select(attrs={"class": INPUT_CLASS}),
            "category": forms.Select(attrs={"class": INPUT_CLASS}),
            "equipment": forms.Select(attrs={"class": INPUT_CLASS}),
            "downtime_status": forms.Select(attrs={"class": INPUT_CLASS}),
            "description": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 3, "placeholder": "Operational or equipment fault details only — do not include patient clinical records."}),
            "urgency": forms.Select(attrs={"class": INPUT_CLASS}),
            "routed_to_role": forms.Select(attrs={"class": INPUT_CLASS}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["equipment"].required = False
        self.fields["equipment"].queryset = Equipment.objects.select_related("ward")
        self.fields["downtime_status"].required = False

    def clean_downtime_status(self):
        return self.cleaned_data.get("downtime_status") or SupportRequest.DowntimeStatus.OPERATIONAL
