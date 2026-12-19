from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from doctors.models import Doctor
from mappings.models import PatientDoctorMapping
from patients.models import Patient

User = get_user_model()
PASSWORD = "Example@12345"


class MappingAPITests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            email="mappinguser_a@example.com", name="Mapping User A", password=PASSWORD
        )
        self.user_b = User.objects.create_user(
            email="mappinguser_b@example.com", name="Mapping User B", password=PASSWORD
        )

        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

        self.patient_a = Patient.objects.create(
            owner=self.user_a, name="Patient A", age=30,
            gender=Patient.Gender.FEMALE, phone="+1-202-555-0501",
        )
        self.patient_a2 = Patient.objects.create(
            owner=self.user_a, name="Patient A2", age=35,
            gender=Patient.Gender.MALE, phone="+1-202-555-0502",
        )
        self.patient_b = Patient.objects.create(
            owner=self.user_b, name="Patient B", age=40,
            gender=Patient.Gender.MALE, phone="+1-202-555-0503",
        )

        self.doctor_a = Doctor.objects.create(
            created_by=self.user_a, name="Dr. A", specialization="Cardiology",
            qualification="MBBS", experience_years=10, phone="+1-202-555-0601",
        )
        self.doctor_b = Doctor.objects.create(
            created_by=self.user_b, name="Dr. B", specialization="Neurology",
            qualification="MBBS", experience_years=12, phone="+1-202-555-0602",
        )

    @staticmethod
    def list_url():
        return reverse("mappings:mapping-list-create")

    @staticmethod
    def detail_url(pk):
        return reverse("mappings:mapping-detail", args=[pk])

    # 1. Successful mapping creation
    def test_successful_mapping_creation(self):
        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_a.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["doctor_name"], "Dr. A")
        self.assertTrue(
            PatientDoctorMapping.objects.filter(patient=self.patient_a, doctor=self.doctor_a).exists()
        )

    # 2. Unauthenticated mapping creation
    def test_unauthenticated_mapping_creation(self):
        count_before = PatientDoctorMapping.objects.count()
        response = self.client.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_a.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(PatientDoctorMapping.objects.count(), count_before)

    # 3. Unauthenticated mapping listing
    def test_unauthenticated_mapping_listing(self):
        response = self.client.get(self.list_url())

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # 4. Missing patient field
    def test_missing_patient_field(self):
        response = self.client_a.post(self.list_url(), {"doctor": self.doctor_a.id}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("patient", response.data["errors"])

    # 5. Missing doctor field
    def test_missing_doctor_field(self):
        response = self.client_a.post(self.list_url(), {"patient": self.patient_a.id}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("doctor", response.data["errors"])

    # 6. Nonexistent patient ID
    def test_nonexistent_patient_id(self):
        response = self.client_a.post(
            self.list_url(), {"patient": 999999, "doctor": self.doctor_a.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("patient", response.data["errors"])

    # 7. Nonexistent doctor ID
    def test_nonexistent_doctor_id(self):
        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": 999999}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("doctor", response.data["errors"])

    # 8. Attempt to assign a doctor to another user's patient
    def test_cannot_assign_doctor_to_another_users_patient(self):
        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_b.id, "doctor": self.doctor_a.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("patient", response.data["errors"])
        self.assertFalse(
            PatientDoctorMapping.objects.filter(patient=self.patient_b, doctor=self.doctor_a).exists()
        )

    # 9. Assign another user's doctor to an owned patient successfully
    def test_assign_another_users_doctor_to_owned_patient(self):
        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_b.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            PatientDoctorMapping.objects.filter(patient=self.patient_a, doctor=self.doctor_b).exists()
        )

    # 10. Reject duplicate patient-doctor mapping
    def test_reject_duplicate_mapping(self):
        PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_a.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            PatientDoctorMapping.objects.filter(patient=self.patient_a, doctor=self.doctor_a).count(), 1
        )

    # 11. Verify database-level uniqueness enforcement
    def test_database_level_uniqueness_enforcement(self):
        PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        self.assertEqual(
            PatientDoctorMapping.objects.filter(patient=self.patient_a, doctor=self.doctor_a).count(), 1
        )

    # 12. Assign multiple doctors to one patient
    def test_assign_multiple_doctors_to_one_patient(self):
        self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_a.id}, format="json"
        )
        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_b.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            PatientDoctorMapping.objects.filter(patient=self.patient_a).count(), 2
        )

    # 13. Assign one doctor to multiple patients
    def test_assign_one_doctor_to_multiple_patients(self):
        self.client_a.post(
            self.list_url(), {"patient": self.patient_a.id, "doctor": self.doctor_a.id}, format="json"
        )
        response = self.client_a.post(
            self.list_url(), {"patient": self.patient_a2.id, "doctor": self.doctor_a.id}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            PatientDoctorMapping.objects.filter(doctor=self.doctor_a).count(), 2
        )

    # 14 & 15. List own mappings, exclude other users' mappings
    def test_listing_excludes_other_users_mappings(self):
        mapping_a = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)
        PatientDoctorMapping.objects.create(patient=self.patient_b, doctor=self.doctor_b)

        response = self.client_a.get(self.list_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(ids, [mapping_a.id])

    # 16. Retrieve doctors assigned to an owned patient
    def test_retrieve_doctors_for_owned_patient(self):
        PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        response = self.client_a.get(self.detail_url(self.patient_a.id))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        doctor_ids = [item["doctor"] for item in response.data["results"]]
        self.assertEqual(doctor_ids, [self.doctor_a.id])

    # 17. Retrieve an owned patient with no mappings
    def test_retrieve_owned_patient_with_no_mappings(self):
        response = self.client_a.get(self.detail_url(self.patient_a2.id))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"], [])
        self.assertEqual(response.data["count"], 0)

    # 18. Reject retrieval of another user's patient mappings
    def test_reject_retrieval_of_another_users_patient(self):
        response = self.client_a.get(self.detail_url(self.patient_b.id))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 19. Retrieve mappings for a nonexistent patient
    def test_retrieve_mappings_for_nonexistent_patient(self):
        response = self.client_a.get(self.detail_url(999999))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 20. Successfully delete an owned mapping
    def test_delete_owned_mapping(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        response = self.client_a.delete(self.detail_url(mapping.id))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(PatientDoctorMapping.objects.filter(pk=mapping.id).exists())

    # 21. Reject deletion of another user's mapping
    def test_reject_deletion_of_another_users_mapping(self):
        mapping_b = PatientDoctorMapping.objects.create(patient=self.patient_b, doctor=self.doctor_b)

        response = self.client_a.delete(self.detail_url(mapping_b.id))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(PatientDoctorMapping.objects.filter(pk=mapping_b.id).exists())

    # 22. Delete a nonexistent mapping
    def test_delete_nonexistent_mapping(self):
        response = self.client_a.delete(self.detail_url(999999))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 23. Verify mapping deletion preserves the patient and doctor
    def test_deleting_mapping_preserves_patient_and_doctor(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        self.client_a.delete(self.detail_url(mapping.id))

        self.assertTrue(Patient.objects.filter(pk=self.patient_a.id).exists())
        self.assertTrue(Doctor.objects.filter(pk=self.doctor_a.id).exists())

    # 24. Verify patient deletion removes associated mappings
    def test_deleting_patient_removes_mapping(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        self.patient_a.delete()

        self.assertFalse(PatientDoctorMapping.objects.filter(pk=mapping.id).exists())
        self.assertTrue(Doctor.objects.filter(pk=self.doctor_a.id).exists())

    # 25. Verify doctor deletion removes associated mappings
    def test_deleting_doctor_removes_mapping(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        self.doctor_a.delete()

        self.assertFalse(PatientDoctorMapping.objects.filter(pk=mapping.id).exists())
        self.assertTrue(Patient.objects.filter(pk=self.patient_a.id).exists())

    # 26. Verify GET interprets the detail ID as a patient ID
    def test_get_detail_interprets_id_as_patient_id(self):
        patient_x = Patient.objects.create(
            id=90001, owner=self.user_a, name="Patient X", age=30,
            gender=Patient.Gender.MALE, phone="+1-202-555-0701",
        )
        patient_y = Patient.objects.create(
            owner=self.user_a, name="Patient Y", age=31,
            gender=Patient.Gender.FEMALE, phone="+1-202-555-0702",
        )
        doctor_for_x = Doctor.objects.create(
            created_by=self.user_a, name="Dr For X", specialization="Cardiology",
            qualification="MBBS", experience_years=5, phone="+1-202-555-0703",
        )
        doctor_for_y = Doctor.objects.create(
            created_by=self.user_a, name="Dr For Y", specialization="Neurology",
            qualification="MBBS", experience_years=6, phone="+1-202-555-0704",
        )

        # This mapping's PK (90001) deliberately collides with patient_x's
        # PK, but the mapping itself actually belongs to patient_y.
        PatientDoctorMapping.objects.create(id=90001, patient=patient_y, doctor=doctor_for_y)
        # patient_x's own, separate mapping (a different PK).
        PatientDoctorMapping.objects.create(patient=patient_x, doctor=doctor_for_x)

        response = self.client_a.get(self.detail_url(90001))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        doctor_ids = [item["doctor"] for item in response.data["results"]]
        self.assertIn(doctor_for_x.id, doctor_ids)
        self.assertNotIn(doctor_for_y.id, doctor_ids)

    # 27. Verify DELETE interprets the detail ID as a mapping ID
    def test_delete_detail_interprets_id_as_mapping_id(self):
        patient_other = Patient.objects.create(
            owner=self.user_a, name="Patient Other", age=25,
            gender=Patient.Gender.MALE, phone="+1-202-555-0705",
        )
        doctor_other = Doctor.objects.create(
            created_by=self.user_a, name="Dr Other", specialization="Pediatrics",
            qualification="MBBS", experience_years=3, phone="+1-202-555-0706",
        )
        mapping_to_delete = PatientDoctorMapping.objects.create(
            patient=patient_other, doctor=doctor_other
        )
        # A different, unrelated patient whose PK deliberately equals the
        # mapping's PK, to prove DELETE treats the URL id as a MAPPING id.
        colliding_patient = Patient.objects.create(
            id=mapping_to_delete.id, owner=self.user_a, name="Colliding Patient",
            age=40, gender=Patient.Gender.FEMALE, phone="+1-202-555-0707",
        )

        response = self.client_a.delete(self.detail_url(mapping_to_delete.id))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(PatientDoctorMapping.objects.filter(pk=mapping_to_delete.id).exists())
        self.assertTrue(Patient.objects.filter(pk=colliding_patient.id).exists())

    # 28. Verify unauthenticated detail GET and DELETE requests return 401
    def test_unauthenticated_detail_requests_return_401(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        get_response = self.client.get(self.detail_url(self.patient_a.id))
        delete_response = self.client.delete(self.detail_url(mapping.id))

        self.assertEqual(get_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(delete_response.status_code, status.HTTP_401_UNAUTHORIZED)

    # 29. Verify doctor creators cannot access mappings for other users' patients
    def test_doctor_creator_cannot_access_mappings_for_others_patients(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_b)

        list_response = self.client_b.get(self.list_url())
        ids = [item["id"] for item in list_response.data["results"]]
        self.assertNotIn(mapping.id, ids)

        detail_response = self.client_b.get(self.detail_url(self.patient_a.id))
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

        delete_response = self.client_b.delete(self.detail_url(mapping.id))
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(PatientDoctorMapping.objects.filter(pk=mapping.id).exists())

    # 30. Verify unsupported PUT and PATCH requests return 405
    def test_unsupported_methods_return_405(self):
        mapping = PatientDoctorMapping.objects.create(patient=self.patient_a, doctor=self.doctor_a)

        put_list = self.client_a.put(self.list_url(), {}, format="json")
        patch_list = self.client_a.patch(self.list_url(), {}, format="json")
        put_detail = self.client_a.put(self.detail_url(mapping.id), {}, format="json")
        patch_detail = self.client_a.patch(self.detail_url(mapping.id), {}, format="json")

        self.assertEqual(put_list.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(patch_list.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(put_detail.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(patch_detail.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    # 31. Non-integer patient/doctor IDs are rejected as validation errors
    def test_non_integer_ids_rejected(self):
        count_before = PatientDoctorMapping.objects.count()
        response = self.client_a.post(
            self.list_url(), {"patient": "abc", "doctor": "xyz"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("patient", response.data["errors"])
        self.assertIn("doctor", response.data["errors"])
        self.assertEqual(PatientDoctorMapping.objects.count(), count_before)

