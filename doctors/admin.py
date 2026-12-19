from django.contrib import admin

from doctors.models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "specialization",
        "qualification",
        "experience_years",
        "hospital_name",
        "created_by",
        "created_at",
    ]
    list_filter = ["specialization", "created_at"]
    search_fields = ["name", "specialization", "hospital_name"]
    readonly_fields = ["created_at", "updated_at"]
    autocomplete_fields = ["created_by"]
