from django import forms

from apps.wards.mixins import get_current_ward_ids
from apps.wards.models import Ward

from .models import Consent, Patient, PatientRecord

INPUT_CLASS = (
    "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
    "focus:border-teal-500 focus:ring-teal-500 bg-white"
)


class PatientOnboardingForm(forms.ModelForm):
    """Multi-section patient admission form with mandatory affirmative consent."""

    # Initial vitals section
    vitals_bp = forms.CharField(
        max_length=32,
        required=False,
        label="Blood Pressure (e.g. 120/80 mmHg)",
        widget=forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "120/80"}),
    )
    vitals_temp = forms.CharField(
        max_length=16,
        required=False,
        label="Temperature (°C)",
        widget=forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "36.8"}),
    )
    vitals_pulse = forms.IntegerField(
        required=False,
        min_value=20,
        max_value=250,
        label="Pulse (bpm)",
        widget=forms.NumberInput(attrs={"class": INPUT_CLASS, "placeholder": "76"}),
    )
    vitals_spo2 = forms.IntegerField(
        required=False,
        min_value=40,
        max_value=100,
        label="SpO2 (%)",
        widget=forms.NumberInput(attrs={"class": INPUT_CLASS, "placeholder": "98"}),
    )

    # Mandatory affirmative consent (no pre-ticked box)
    consent_purpose = forms.CharField(
        initial=Consent.DEFAULT_PURPOSE,
        widget=forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2, "readonly": "readonly"}),
        label="Stated Purpose of Processing",
    )
    consent_version = forms.CharField(
        initial=Consent.CURRENT_VERSION,
        widget=forms.TextInput(attrs={"class": INPUT_CLASS, "readonly": "readonly"}),
        label="Consent Version",
    )
    consent_given = forms.BooleanField(
        required=True,
        label="I confirm that the patient (or authorized representative) has given affirmative informed consent.",
        error_messages={
            "required": "Affirmative informed consent must be recorded before onboarding can complete."
        },
        widget=forms.CheckboxInput(
            attrs={"class": "h-4 w-4 rounded border-slate-300 text-teal-600 focus:ring-teal-500"}
        ),
    )

    class Meta:
        model = Patient
        fields = [
            "first_name",
            "last_name",
            "date_of_birth",
            "sex",
            "phone",
            "address",
            "next_of_kin_name",
            "next_of_kin_phone",
            "blood_group",
            "genotype",
            "allergies",
            "medical_history",
            "presenting_complaint",
            "current_ward",
        ]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "last_name": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "date_of_birth": forms.DateInput(attrs={"class": INPUT_CLASS, "type": "date"}),
            "sex": forms.Select(attrs={"class": INPUT_CLASS}),
            "phone": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "address": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
            "next_of_kin_name": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "next_of_kin_phone": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "blood_group": forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "O+"}),
            "genotype": forms.TextInput(attrs={"class": INPUT_CLASS, "placeholder": "AA"}),
            "allergies": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
            "medical_history": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
            "presenting_complaint": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 3}),
            "current_ward": forms.Select(attrs={"class": INPUT_CLASS}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            ward_ids = get_current_ward_ids(user)
            self.fields["current_ward"].queryset = Ward.objects.filter(pk__in=ward_ids)


class PatientUpdateForm(forms.ModelForm):
    """Form for updating patient demographics, allergies, or status."""

    class Meta:
        model = Patient
        fields = [
            "phone",
            "address",
            "next_of_kin_name",
            "next_of_kin_phone",
            "blood_group",
            "genotype",
            "allergies",
            "medical_history",
            "status",
        ]
        widgets = {
            "phone": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "address": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
            "next_of_kin_name": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "next_of_kin_phone": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "blood_group": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "genotype": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "allergies": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
            "medical_history": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
            "status": forms.Select(attrs={"class": INPUT_CLASS}),
        }


class PatientRecordForm(forms.ModelForm):
    """Form for creating or editing a clinical record."""

    class Meta:
        model = PatientRecord
        fields = [
            "record_type",
            "title",
            "content",
            "vitals_bp",
            "vitals_temp",
            "vitals_pulse",
            "vitals_spo2",
        ]
        widgets = {
            "record_type": forms.Select(attrs={"class": INPUT_CLASS}),
            "title": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "content": forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 4}),
            "vitals_bp": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "vitals_temp": forms.TextInput(attrs={"class": INPUT_CLASS}),
            "vitals_pulse": forms.NumberInput(attrs={"class": INPUT_CLASS}),
            "vitals_spo2": forms.NumberInput(attrs={"class": INPUT_CLASS}),
        }


class ConsentWithdrawalForm(forms.Form):
    """Form to record a patient's withdrawal of consent."""

    withdrawal_reason = forms.CharField(
        required=False,
        label="Reason for withdrawal (optional)",
        widget=forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
    )


class PatientTransferForm(forms.Form):
    """Form to transfer a patient to another ward with audit reason."""

    target_ward = forms.ModelChoiceField(
        queryset=Ward.objects.all(),
        label="Destination Ward",
        widget=forms.Select(attrs={"class": INPUT_CLASS}),
    )
    transfer_note = forms.CharField(
        required=False,
        label="Transfer Note (optional)",
        widget=forms.Textarea(attrs={"class": INPUT_CLASS, "rows": 2}),
    )

    def __init__(self, *args, current_ward=None, **kwargs):
        super().__init__(*args, **kwargs)
        if current_ward is not None:
            self.fields["target_ward"].queryset = Ward.objects.exclude(pk=current_ward.pk)

