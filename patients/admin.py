from django.contrib import admin

from patients.models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ["name", "age", "gender", "owner", "created_at"]
    list_filter = ["gender", "created_at"]
    search_fields = ["name"]
    readonly_fields = ["created_at", "updated_at"]
    autocomplete_fields = ["owner"]
