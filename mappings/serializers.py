from django.db import IntegrityError, transaction
from rest_framework import serializers

from doctors.models import Doctor
from mappings.models import PatientDoctorMapping
from patients.models import Patient


class PatientDoctorMappingSerializer(serializers.ModelSerializer):
    """
    "patient" is restricted, per request, to patients owned by the caller
    (the queryset is swapped in __init__ using the request in context). A
    nonexistent patient ID and another user's patient ID therefore both
    surface as the same "does_not_exist" error below — neither case leaks
    whether a given ID belongs to someone else.

    "doctor" accepts any existing doctor: assignment is never restricted
    by who created the doctor record.
    """

    patient = serializers.PrimaryKeyRelatedField(
        queryset=Patient.objects.none(),
        error_messages={"does_not_exist": "No patient found with this ID."},
    )
    doctor = serializers.PrimaryKeyRelatedField(
        queryset=Doctor.objects.all(),
        error_messages={"does_not_exist": "No doctor found with this ID."},
    )
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    doctor_name = serializers.CharField(source="doctor.name", read_only=True)
    doctor_specialization = serializers.CharField(
        source="doctor.specialization", read_only=True
    )

    class Meta:
        model = PatientDoctorMapping
        fields = [
            "id",
            "patient",
            "patient_name",
            "doctor",
            "doctor_name",
            "doctor_specialization",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        view = self.context.get("view")
        # swagger_fake_view is only set by drf-spectacular during schema
        # generation (no real user); real API requests always take this branch.
        if request is not None and not getattr(view, "swagger_fake_view", False):
            self.fields["patient"].queryset = Patient.objects.filter(owner=request.user)

    def get_validators(self):
        # ModelSerializer auto-generates a UniqueTogetherValidator from the
        # model's (patient, doctor) UniqueConstraint, which would run before
        # validate() below and report its own generic message. Duplicate
        # detection is handled explicitly in validate()/create() instead, so
        # skip the auto-generated one to keep a single, clear message.
        return []

    def validate(self, attrs):
        patient = attrs.get("patient")
        doctor = attrs.get("doctor")
        if patient is not None and doctor is not None:
            if PatientDoctorMapping.objects.filter(patient=patient, doctor=doctor).exists():
                raise serializers.ValidationError(
                    "This doctor is already assigned to this patient."
                )
        return attrs

    def create(self, validated_data):
        # The validate() check above handles the common case, but two
        # near-simultaneous requests can both pass it before either commits.
        # The database UniqueConstraint is the real guarantee; this catches
        # only that specific constraint violation (by name) and converts it
        # into a normal validation error, leaving any other IntegrityError
        # to propagate as a genuine server error.
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as exc:
            cause = exc.__cause__
            constraint_name = getattr(getattr(cause, "diag", None), "constraint_name", None)
            if constraint_name == "unique_patient_doctor_mapping":
                raise serializers.ValidationError(
                    "This doctor is already assigned to this patient."
                ) from exc
            raise
