from rest_framework import serializers

from accounts.serializers import UserSerializer
from common.validators import phone_validator
from patients.models import Patient


class PatientSerializer(serializers.ModelSerializer):
    """
    Owner is read-only and always set server-side from request.user — clients
    can never assign or change it, in the create or update payload.
    """

    owner = UserSerializer(read_only=True)
    phone = serializers.CharField(validators=[phone_validator])

    class Meta:
        model = Patient
        fields = [
            "id",
            "owner",
            "name",
            "age",
            "gender",
            "phone",
            "email",
            "address",
            "medical_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def validate_age(self, value):
        if value < 0 or value > 150:
            raise serializers.ValidationError("Age must be between 0 and 150.")
        return value
