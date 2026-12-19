from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
)
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from common.openapi import (
    UNAUTHORIZED,
    UNSUPPORTED_MEDIA_TYPE,
    _error,
    not_found,
    validation_error,
)
from patients.models import Patient
from patients.serializers import PatientSerializer

PATIENTS_TAG = "Patients"

PATIENT_ID_PARAM = OpenApiParameter(
    "id",
    OpenApiTypes.INT,
    OpenApiParameter.PATH,
    description="ID of a patient owned by the authenticated user.",
)

PATIENT_NOT_FOUND = not_found(
    "Patient",
    "No patient with this ID exists, or it belongs to another user (both return 404 "
    "so that other users' patient IDs are never revealed).",
)

PATIENT_VALIDATION_ERROR = validation_error(
    "Invalid input (e.g. missing required fields, age outside 0-150, invalid gender, "
    "phone or email, blank name).",
    _error(
        400,
        "Invalid phone number",
        "Enter a valid phone number containing 7 to 15 digits, optionally with a "
        "leading '+', spaces, hyphens, dots or parentheses.",
        {
            "phone": [
                "Enter a valid phone number containing 7 to 15 digits, optionally with a "
                "leading '+', spaces, hyphens, dots or parentheses."
            ]
        },
    ),
    _error(400, "Invalid age", "Age must be between 0 and 150.", {"age": ["Age must be between 0 and 150."]}),
)

PATIENT_REQUEST_EXAMPLE = OpenApiExample(
    "Patient request",
    value={
        "name": "Alex Sample",
        "age": 34,
        "gender": "F",
        "phone": "+1-555-010-2030",
        "email": "alex.sample@example.com",
        "address": "42 Example Street, Sample City",
        "medical_history": "Seasonal allergies.",
    },
    request_only=True,
)

PATIENT_RESPONSE_VALUE = {
    "id": 12,
    "owner": {
        "id": 1,
        "name": "Jane Example",
        "email": "jane.example@example.com",
        "is_active": True,
        "is_staff": False,
        "date_joined": "2026-01-15T09:30:00Z",
    },
    "name": "Alex Sample",
    "age": 34,
    "gender": "F",
    "phone": "+1-555-010-2030",
    "email": "alex.sample@example.com",
    "address": "42 Example Street, Sample City",
    "medical_history": "Seasonal allergies.",
    "created_at": "2026-02-01T10:00:00Z",
    "updated_at": "2026-02-01T10:00:00Z",
}


def _patient_example(status_code):
    return OpenApiExample(
        "Patient", value=PATIENT_RESPONSE_VALUE, response_only=True, status_codes=[str(status_code)]
    )


OWNERSHIP_NOTE = (
    "Patients are private to the user who created them. `owner` is always set by the "
    "backend from the JWT and any `owner` value sent by the client is ignored."
)


@extend_schema_view(
    list=extend_schema(
        tags=[PATIENTS_TAG],
        operation_id="patients_list",
        summary="List your patients",
        description="Returns a paginated list of only the authenticated user's patients. " + OWNERSHIP_NOTE,
        responses={200: PatientSerializer(many=True), 401: UNAUTHORIZED},
    ),
    create=extend_schema(
        tags=[PATIENTS_TAG],
        operation_id="patients_create",
        summary="Create a patient",
        description="Creates a patient owned by the authenticated user. " + OWNERSHIP_NOTE,
        responses={
            201: OpenApiResponse(PatientSerializer, description="Patient created."),
            400: PATIENT_VALIDATION_ERROR,
            401: UNAUTHORIZED,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[PATIENT_REQUEST_EXAMPLE, _patient_example(201)],
    ),
    retrieve=extend_schema(
        tags=[PATIENTS_TAG],
        operation_id="patients_retrieve",
        summary="Retrieve one of your patients",
        description="Another user's patient returns 404. " + OWNERSHIP_NOTE,
        parameters=[PATIENT_ID_PARAM],
        responses={200: PatientSerializer, 401: UNAUTHORIZED, 404: PATIENT_NOT_FOUND},
        examples=[_patient_example(200)],
    ),
    update=extend_schema(
        tags=[PATIENTS_TAG],
        operation_id="patients_update",
        summary="Replace one of your patients",
        description="Full update; all required fields must be sent. Another user's patient returns 404. "
        + OWNERSHIP_NOTE,
        parameters=[PATIENT_ID_PARAM],
        responses={
            200: PatientSerializer,
            400: PATIENT_VALIDATION_ERROR,
            401: UNAUTHORIZED,
            404: PATIENT_NOT_FOUND,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[PATIENT_REQUEST_EXAMPLE, _patient_example(200)],
    ),
    partial_update=extend_schema(
        tags=[PATIENTS_TAG],
        operation_id="patients_partial_update",
        summary="Partially update one of your patients",
        description="Only the fields sent are changed. Another user's patient returns 404. " + OWNERSHIP_NOTE,
        parameters=[PATIENT_ID_PARAM],
        responses={
            200: PatientSerializer,
            400: PATIENT_VALIDATION_ERROR,
            401: UNAUTHORIZED,
            404: PATIENT_NOT_FOUND,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[
            OpenApiExample("Partial update", value={"phone": "+1-555-010-9999"}, request_only=True),
            _patient_example(200),
        ],
    ),
    destroy=extend_schema(
        tags=[PATIENTS_TAG],
        operation_id="patients_destroy",
        summary="Delete one of your patients",
        description=(
            "Deletes the patient. All of its patient-doctor mappings are deleted with it "
            "(cascade); the doctors themselves are not affected. Another user's patient returns 404."
        ),
        parameters=[PATIENT_ID_PARAM],
        responses={
            204: OpenApiResponse(description="Patient deleted. No response body."),
            401: UNAUTHORIZED,
            404: PATIENT_NOT_FOUND,
        },
    ),
)


class PatientViewSet(viewsets.ModelViewSet):
    """
    CRUD for patients, scoped to the authenticated owner.

    get_queryset() is filtered to request.user, which is the actual
    authorization boundary: an object belonging to another user is simply
    absent from the queryset, so retrieve/update/destroy raise Http404 for
    it via DRF's own get_object(), without relying on serializer checks or
    the client to behave.
    """

    serializer_class = PatientSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            # Schema generation only (no real user); never reached by API requests.
            return Patient.objects.none()
        return Patient.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
