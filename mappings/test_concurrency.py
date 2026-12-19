import threading

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from doctors.models import Doctor
from mappings.models import PatientDoctorMapping
from patients.models import Patient

User = get_user_model()
PASSWORD = "Example@12345"


class ConcurrentMappingCreationTests(TransactionTestCase):
    """
    TransactionTestCase (not the default TestCase) is required here: the
    default TestCase wraps each test in one outer transaction that never
    really commits, so two threads sharing it would not see genuinely
    concurrent, independently-committed state. TransactionTestCase commits
    for real and truncates tables between tests, so two threads with their
    own DB connections can race against the actual database.

    This exercises the DB-level UniqueConstraint as the final guard against
    a duplicate row, not just the serializer's pre-check, which has an
    inherent race window between its SELECT and the later INSERT.
    """

    def test_concurrent_duplicate_assignment_results_in_single_row(self):
        user = User.objects.create_user(
            email="concurrent.mapping@example.com",
            name="Concurrent User",
            password=PASSWORD,
        )
        patient = Patient.objects.create(
            owner=user, name="Concurrent Patient", age=40,
            gender=Patient.Gender.MALE, phone="+1-202-555-0800",
        )
        doctor = Doctor.objects.create(
            created_by=user, name="Dr. Concurrent", specialization="General",
            qualification="MBBS", experience_years=5, phone="+1-202-555-0801",
        )

        url = reverse("mappings:mapping-list-create")
        payload = {"patient": patient.id, "doctor": doctor.id}

        results = {}
        barrier = threading.Barrier(2)

        def worker(key):
            client = APIClient()
            client.force_authenticate(user=user)
            try:
                barrier.wait(timeout=10)
                response = client.post(url, payload, format="json")
                results[key] = response.status_code
            finally:
                connections.close_all()

        t1 = threading.Thread(target=worker, args=("t1",))
        t2 = threading.Thread(target=worker, args=("t2",))
        t1.start()
        t2.start()
        t1.join(timeout=30)
        t2.join(timeout=30)

        self.assertEqual(len(results), 2, f"both threads must report a result, got: {results}")
        statuses = sorted(results.values())
        self.assertEqual(
            statuses, [201, 400], f"expected exactly one 201 and one 400, got: {results}"
        )
        self.assertEqual(
            PatientDoctorMapping.objects.filter(patient=patient, doctor=doctor).count(), 1
        )
