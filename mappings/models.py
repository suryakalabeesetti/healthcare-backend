from django.db import models

from common.models import TimeStampedModel
from doctors.models import Doctor
from patients.models import Patient


class PatientDoctorMapping(TimeStampedModel):
    """
    No separate "owner" field: ownership of a mapping is always derived via
    patient.owner, so authorization checks join through "patient__owner"
    rather than duplicating ownership data here.

    CASCADE on both sides: deleting a patient or a doctor removes the
    mapping rows that reference it, but never deletes the other side of
    the relationship — deleting a doctor never deletes a patient (or any
    other mapping of that patient to a different doctor), and vice versa.
    Only this join record disappears.
    """

    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name="doctor_mappings",
    )
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name="patient_mappings",
    )

    class Meta:
        db_table = "mappings_patientdoctormapping"
        # -id breaks ties for rows created in the same instant.
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "doctor"],
                name="unique_patient_doctor_mapping",
            ),
        ]

    def __str__(self):
        return f"Patient #{self.patient_id} - Dr. #{self.doctor_id}"
