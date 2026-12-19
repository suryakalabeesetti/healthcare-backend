from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common.openapi import (
    UNAUTHORIZED,
    UNSUPPORTED_MEDIA_TYPE,
    _error,
    error_response,
    validation_error,
)
from mappings.models import PatientDoctorMapping
from mappings.serializers import PatientDoctorMappingSerializer
from patients.models import Patient

MAPPINGS_TAG = "Patient-Doctor Mappings"

MAPPING_RESPONSE_VALUE = {
    "id": 3,
    "patient": 12,
    "patient_name": "Alex Sample",
    "doctor": 5,
    "doctor_name": "Dr. Sam Placeholder",
    "doctor_specialization": "Cardiology",
    "created_at": "2026-02-02T08:15:00Z",
    "updated_at": "2026-02-02T08:15:00Z",
}

MAPPING_RULES = (
    "Mappings are visible only to the owner of the mapped patient. A doctor can be "
    "assigned to your own patients only, but any existing doctor (created by anyone) "
    "can be assigned. Each patient-doctor pair can be mapped once. Deleting a patient "
    "or a doctor deletes its mappings (cascade)."
)


@extend_schema_view(
    get=extend_schema(
        tags=[MAPPINGS_TAG],
        operation_id="mappings_list",
        summary="List your patient-doctor mappings",
        description="Returns a paginated list of mappings for patients owned by the authenticated user. "
        + MAPPING_RULES,
        responses={200: PatientDoctorMappingSerializer(many=True), 401: UNAUTHORIZED},
    ),
    post=extend_schema(
        tags=[MAPPINGS_TAG],
        operation_id="mappings_create",
        summary="Assign a doctor to one of your patients",
        description=(
            "`patient` must be the ID of a patient you own; a patient that does not exist "
            "and another user's patient both return the same 400 error. `doctor` may be any "
            "existing doctor. Assigning the same doctor to the same patient twice returns 400. "
            + MAPPING_RULES
        ),
        responses={
            201: OpenApiResponse(PatientDoctorMappingSerializer, description="Mapping created."),
            400: validation_error(
                "Missing or invalid IDs, patient not owned by you, or duplicate mapping.",
                _error(
                    400,
                    "Duplicate mapping",
                    "This doctor is already assigned to this patient.",
                    {"non_field_errors": ["This doctor is already assigned to this patient."]},
                ),
                _error(
                    400,
                    "Unknown or not-owned patient",
                    "No patient found with this ID.",
                    {"patient": ["No patient found with this ID."]},
                ),
                _error(
                    400,
                    "Unknown doctor",
                    "No doctor found with this ID.",
                    {"doctor": ["No doctor found with this ID."]},
                ),
            ),
            401: UNAUTHORIZED,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[
            OpenApiExample("Mapping request", value={"patient": 12, "doctor": 5}, request_only=True),
            OpenApiExample("Mapping", value=MAPPING_RESPONSE_VALUE, response_only=True, status_codes=["201"]),
        ],
    ),
)


class MappingListCreateView(generics.ListCreateAPIView):
    """
    GET  -> mappings whose patient is owned by request.user.
    POST -> create a mapping for a patient owned by request.user, against
            any existing doctor regardless of who created it.
    """

    serializer_class = PatientDoctorMappingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            # Schema generation only (no real user); never reached by API requests.
            return PatientDoctorMapping.objects.none()
        return PatientDoctorMapping.objects.filter(
            patient__owner=self.request.user
        ).select_related("patient", "doctor")


@extend_schema_view(
    get=extend_schema(
        tags=[MAPPINGS_TAG],
        operation_id="mappings_patient_doctors_list",
        summary="List the doctors assigned to one of your patients",
        description=(
            "**On GET, `{id}` is a PATIENT ID** (not a mapping ID). Returns a paginated "
            "list of that patient's mappings, each including the doctor's ID, name and "
            "specialization. A patient with no doctors returns an empty `results` list. "
            "A patient that does not exist or belongs to another user returns 404. "
            "PUT and PATCH are not supported on this URL (405)."
        ),
        parameters=[
            OpenApiParameter(
                "id",
                OpenApiTypes.INT,
                OpenApiParameter.PATH,
                description="PATIENT ID (on GET). The ID of a patient owned by the authenticated user.",
            )
        ],
        responses={
            200: PatientDoctorMappingSerializer(many=True),
            401: UNAUTHORIZED,
            404: error_response(
                "No patient with this ID exists, or it belongs to another user.",
                _error(404, "Patient not found", "No Patient matches the given query."),
            ),
        },
    ),
    delete=extend_schema(
        tags=[MAPPINGS_TAG],
        operation_id="mappings_destroy",
        summary="Remove a doctor from a patient (delete one mapping)",
        description=(
            "**On DELETE, `{id}` is a MAPPING ID** (the `id` field of a mapping), not a "
            "patient ID. Only the mapping is deleted; the patient and the doctor are kept. "
            "A mapping that does not exist or whose patient belongs to another user returns 404. "
            "PUT and PATCH are not supported on this URL (405)."
        ),
        parameters=[
            OpenApiParameter(
                "id",
                OpenApiTypes.INT,
                OpenApiParameter.PATH,
                description="MAPPING ID (on DELETE). The `id` of a mapping whose patient you own.",
            )
        ],
        responses={
            204: OpenApiResponse(description="Mapping deleted. No response body."),
            401: UNAUTHORIZED,
            404: error_response(
                "No mapping with this ID exists, or its patient belongs to another user.",
                _error(404, "Mapping not found", "No PatientDoctorMapping matches the given query."),
            ),
        },
    ),
)
class MappingDetailView(GenericAPIView):
    """
    A single route whose {id} means something different per HTTP method,
    exactly as the assignment specifies — two identical routes that differ
    only by method are not registered, since URL matching can't dispatch
    on the HTTP verb; this view does it explicitly instead:

      GET    {id} is a PATIENT id  -> list the doctors mapped to it.
      DELETE {id} is a MAPPING id  -> remove that one mapping.

    PUT/PATCH are intentionally not implemented; DRF returns 405 for them.
    """

    serializer_class = PatientDoctorMappingSerializer
    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "id"

    def get(self, request, *args, **kwargs):
        patient = get_object_or_404(
            Patient, pk=kwargs[self.lookup_url_kwarg], owner=request.user
        )
        queryset = PatientDoctorMapping.objects.filter(patient=patient).select_related(
            "patient", "doctor"
        )
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def delete(self, request, *args, **kwargs):
        mapping = get_object_or_404(
            PatientDoctorMapping.objects.select_related("patient"),
            pk=kwargs[self.lookup_url_kwarg],
            patient__owner=request.user,
        )
        mapping.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
