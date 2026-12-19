from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from common.models import TimeStampedModel


class Patient(TimeStampedModel):
    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patients",
    )
    name = models.CharField(max_length=255)
    age = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(150)]
    )
    gender = models.CharField(max_length=1, choices=Gender.choices)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True, default="")
    address = models.TextField(blank=True, default="")
    medical_history = models.TextField(blank=True, default="")

    class Meta:
        db_table = "patients_patient"
        # "-id" breaks ties between rows with an identical created_at
        # timestamp, so pagination ordering is fully deterministic.
        ordering = ["-created_at", "-id"]
        indexes = [
            # Speeds up the per-owner, newest-first queries the API always runs.
            # The FK on "owner" already gets its own index, so this is additive,
            # not redundant, for the (owner, created_at) query pattern.
            models.Index(fields=["owner", "-created_at"], name="patient_owner_created_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(age__gte=0) & models.Q(age__lte=150),
                name="patient_age_range_0_150",
            ),
        ]

    def __str__(self):
        return f"{self.name} (#{self.pk})"
