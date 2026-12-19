from rest_framework import serializers

from common.validators import phone_validator
from doctors.models import Doctor


class DoctorSerializer(serializers.ModelSerializer):
    """
    created_by is read-only and exposed only as its ID — never the
    creator's email, staff status or other account details — and is always
    set server-side from request.user, both on create and update.
    """

    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    phone = serializers.CharField(validators=[phone_validator])

    class Meta:
        model = Doctor
        fields = [
            "id",
            "created_by",
            "name",
            "specialization",
            "qualification",
            "experience_years",
            "phone",
            "email",
            "hospital_name",
            "address",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate_specialization(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Specialization cannot be blank.")
        return value

    def validate_qualification(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Qualification cannot be blank.")
        return value

    def validate_experience_years(self, value):
        if value < 0 or value > 80:
            raise serializers.ValidationError("Experience must be between 0 and 80 years.")
        return value
