from django import forms
from django.shortcuts import render, redirect, get_object_or_404
from .agent import ApplicationGuide, AgentUnavailable, GOALS
from .models import ApplicationGuideRun
from .views import _owned_applications, _browser_owner


class GuideForm(forms.Form):
    application = forms.ModelChoiceField(queryset=None, label='Choose a saved application')
    goal = forms.ChoiceField(choices=list(GOALS.items()), label='What would you like help with?')

    question = forms.CharField(label='Your question (optional)', required=False, max_length=400,
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'What does this estimate mean, and what should I check next?'}))

    def __init__(self, applications, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['application'].queryset = applications
        self.fields['application'].label_from_instance = lambda app: f'#{app.pk} · {app.applicant_name}'


def helper(request, run_id=None):
    applications = _owned_applications(request)
    form = GuideForm(applications, request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        application = form.cleaned_data['application']
        try:
            report = ApplicationGuide(application, form.cleaned_data['goal'], form.cleaned_data['question']).run()
        except AgentUnavailable:
            form.add_error(None, 'The AI assistant could not complete this request. Please check that the local AI service is running and try again. No report was saved.')
        else:
            run = ApplicationGuideRun.objects.create(browser_owner=_browser_owner(request),
                application=application, goal=form.cleaned_data['goal'], mode=report['mode'], report=report)
            return redirect('helper_run', run_id=run.pk)
    run = None
    if run_id is not None:
        run = get_object_or_404(ApplicationGuideRun, pk=run_id,
            browser_owner=_browser_owner(request), application__in=applications)
        if request.method != 'POST':
            form = GuideForm(applications, initial={'application': run.application_id, 'goal': run.goal, 'question': run.report.get('question', '')})
    recent = ApplicationGuideRun.objects.filter(browser_owner=_browser_owner(request),
        application__in=applications).select_related('application')[:5]
    return render(request, 'helper.html', {
        'form': form, 'run': run, 'recent_runs': recent,
        'has_applications': applications.exists(), 'uses_local_ai': True,
    })
