from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from common.models import TimeStampedModel


class Doctor(TimeStampedModel):
    # CASCADE: deleting a user deletes every doctor record they created,
    # mirroring Patient.owner's behavior for consistency across the app.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doctors",
    )
    name = models.CharField(max_length=255)
    specialization = models.CharField(max_length=255)
    qualification = models.CharField(max_length=255)
    experience_years = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(80)]
    )
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True, default="")
    hospital_name = models.CharField(max_length=255, blank=True, default="")
    address = models.TextField(blank=True, default="")

    class Meta:
        db_table = "doctors_doctor"
        # "-id" breaks ties between rows with an identical created_at
        # timestamp, so pagination ordering is fully deterministic.
        ordering = ["-created_at", "-id"]
        indexes = [
            # The doctor list is global (not owner-scoped) and always
            # ordered newest-first, so this index speeds up that sort.
            models.Index(fields=["-created_at"], name="doctor_created_at_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(experience_years__gte=0)
                & models.Q(experience_years__lte=80),
                name="doctor_experience_range_0_80",
            ),
        ]

    def __str__(self):
        return f"Dr. {self.name} (#{self.pk})"
