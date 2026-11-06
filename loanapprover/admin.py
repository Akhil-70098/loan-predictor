from django.contrib import admin
from .models import LoanApplication, ApplicationGuideRun

@admin.register(LoanApplication)
class LoanApplicationAdmin(admin.ModelAdmin):
    list_display = ('id', 'applicant_name', 'created_at', 'predicted_approval', 'model_version')
    list_filter = ('predicted_approval',)
    search_fields = ('applicant_name', 'email')
    readonly_fields = ('created_at',)


@admin.register(ApplicationGuideRun)
class ApplicationGuideRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'application', 'goal', 'mode', 'created_at')
    readonly_fields = ('browser_owner', 'created_at', 'report')
