from django.contrib import admin
from .models import LoanApplication

@admin.register(LoanApplication)
class LoanApplicationAdmin(admin.ModelAdmin):
    list_display = ('id', 'applicant_name', 'created_at', 'predicted_approval', 'model_version')
    list_filter = ('predicted_approval',)
    search_fields = ('applicant_name', 'email')
    readonly_fields = ('created_at',)
