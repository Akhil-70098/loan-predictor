import logging
import uuid
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from .forms import ApplicationForm
from .models import LoanApplication
from .ml import predict

logger = logging.getLogger(__name__)

def index(request):
    form = ApplicationForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data.copy()
        try:
            approved, interest, version = predict(data)
        except (OSError, ValueError, KeyError, ImportError):
            logger.exception('Model unavailable; run train_models.py')
            form.add_error(None, 'Estimates are temporarily unavailable. Please contact the person running this app.')
        else:
            contacts = {key: data.pop(key) for key in ('applicant_name', 'email', 'mobile', 'coapplicant_name')}
            application = LoanApplication.objects.create(**contacts, inputs=data, browser_owner=_browser_owner(request),
                predicted_approval=approved, interest_estimate=interest, model_version=version)
            request.session['application_id'] = application.pk
            return redirect('result')
    return render(request, 'index.html', {'form': form})

def _browser_owner(request):
    owner = request.session.get('application_owner')
    if not owner:
        owner = str(uuid.uuid4())
        request.session['application_owner'] = owner
        request.session.set_expiry(60 * 60 * 24 * 365)
    return owner


def _owned_applications(request):
    owner = _browser_owner(request)
    # Preserve access to the latest record saved before browser ownership was added.
    legacy_id = request.session.get('application_id')
    if legacy_id:
        LoanApplication.objects.filter(pk=legacy_id, browser_owner__isnull=True).update(browser_owner=owner)
    return LoanApplication.objects.filter(browser_owner=owner)


def _render_result(request, application):
    form = ApplicationForm()
    details = []
    values = {**application.inputs, 'applicant_name': application.applicant_name,
              'email': application.email, 'mobile': application.mobile,
              'coapplicant_name': application.coapplicant_name}
    for name, field in form.fields.items():
        value = values.get(name)
        if value is None or value == '':
            continue
        if hasattr(field, 'choices'):
            value = dict(field.choices).get(value, value)
        details.append((form[name].label.replace(' (optional)', ''), value))
    return render(request, 'result.html', {
        'application': application, 'details': details,
        'combined_income': application.inputs['income'] + application.inputs['co_income']})


def result(request):
    application = _owned_applications(request).filter(pk=request.session.get('application_id')).first()
    if application is None:
        return redirect('index')
    return _render_result(request, application)


def history(request):
    applications = _owned_applications(request).order_by('-created_at', '-pk')
    page = Paginator(applications, 10).get_page(request.GET.get('page'))
    return render(request, 'history.html', {'page': page})


def application_detail(request, pk):
    application = get_object_or_404(_owned_applications(request), pk=pk)
    return _render_result(request, application)
