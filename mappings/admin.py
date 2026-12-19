from django.contrib import admin

from mappings.models import PatientDoctorMapping


@admin.register(PatientDoctorMapping)
class PatientDoctorMappingAdmin(admin.ModelAdmin):
    list_display = ["id", "patient", "doctor", "created_at"]
    list_filter = ["created_at", "doctor__specialization"]
    search_fields = ["patient__name", "doctor__name"]
    readonly_fields = ["created_at", "updated_at"]
    autocomplete_fields = ["patient", "doctor"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("patient", "doctor")
