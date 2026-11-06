from django.db import models


class LoanApplication(models.Model):
    browser_owner = models.UUIDField(null=True, blank=True, db_index=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    applicant_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    mobile = models.CharField(max_length=30, blank=True)
    coapplicant_name = models.CharField(max_length=120, blank=True)
    inputs = models.JSONField()
    predicted_approval = models.BooleanField()
    interest_estimate = models.FloatField()
    model_version = models.CharField(max_length=40)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Application {self.pk}: {self.applicant_name}'


class ApplicationGuideRun(models.Model):
    browser_owner = models.UUIDField(db_index=True, editable=False)
    application = models.ForeignKey(LoanApplication, on_delete=models.CASCADE, related_name='guide_runs')
    created_at = models.DateTimeField(auto_now_add=True)
    goal = models.CharField(max_length=20)
    mode = models.CharField(max_length=24)
    report = models.JSONField()

    class Meta:
        ordering = ['-created_at', '-pk']
