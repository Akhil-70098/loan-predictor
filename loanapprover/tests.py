from unittest.mock import patch
from django.test import TestCase, Client
from django.urls import reverse
from .forms import ApplicationForm
from .models import LoanApplication
from .ml import predict, FEATURES, INTEREST_FEATURES

SAMPLE = {'applicant_name': 'Demo Applicant', 'email': 'demo@example.com',
          'mobile': '', 'coapplicant_name': '', 'gender': '1', 'marital': '1',
          'education': '0', 'selfemployment': '0', 'dependents': '0',
          'property_area': 'urban', 'income': '5849', 'co_income': '0',
          'loan_amount': '120', 'loan_term': '360', 'credit_history': '1'}

class ApplicationTests(TestCase):
    def test_form_and_direct_result(self):
        self.assertContains(self.client.get('/'), 'Build your loan profile')
        self.assertRedirects(self.client.get(reverse('result')), '/')

    def test_real_prediction_persists_and_refresh_does_not_duplicate(self):
        response = self.client.post('/', SAMPLE)
        self.assertRedirects(response, reverse('result'))
        application = LoanApplication.objects.get()
        self.assertEqual(application.inputs['loan_amount'], 120)
        self.assertEqual(application.inputs['education'], 0)
        self.assertEqual(application.email, SAMPLE['email'])
        self.assertTrue(application.model_version)
        self.assertGreaterEqual(application.interest_estimate, 0.5)
        self.assertContains(self.client.get('/result/'), 'Demo Applicant')
        self.client.get('/result/')
        self.assertEqual(LoanApplication.objects.count(), 1)
        self.assertRedirects(Client().get('/result/'), '/')

    def test_invalid_submissions_never_save(self):
        for changes in ({'income': '0', 'co_income': '0'}, {'income': '-1'},
                        {'income': 'NaN'}, {'loan_amount': '0'}, {'loan_term': '0'},
                        {'loan_term': '481'}, {'gender': 'none'}, {'email': 'invalid'},
                        {'income': 'bad'}, {'property_area': 'unknown'}):
            with self.subTest(changes=changes):
                response = self.client.post('/', {**SAMPLE, **changes})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
        self.assertEqual(LoanApplication.objects.count(), 0)

    def test_missing_models_produces_actionable_form_error(self):
        with patch('loanapprover.views.predict', side_effect=FileNotFoundError):
            response = self.client.post('/', SAMPLE)
        self.assertContains(response, 'Estimates are temporarily unavailable')
        self.assertFalse(LoanApplication.objects.exists())

    def test_csrf_is_required(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post('/', SAMPLE).status_code, 403)

    def test_features_and_interest_order(self):
        form = ApplicationForm(SAMPLE)
        self.assertTrue(form.is_valid())
        with patch('loanapprover.ml.load_bundle') as load:
            bundle = load.return_value
            bundle.__getitem__.return_value.predict.return_value = [1]
            predict(form.cleaned_data)
            frames = bundle.__getitem__.return_value.predict.call_args_list
            self.assertEqual(list(frames[0].args[0].columns), FEATURES)
            self.assertEqual(frames[0].args[0]['Education'][0], 0)
            self.assertEqual(list(frames[1].args[0].columns), INTEREST_FEATURES)
            self.assertEqual(frames[1].args[0].iloc[0].tolist(), [120, 5849])

    def test_non_approval_result_is_saved_and_labeled(self):
        with patch('loanapprover.views.predict', return_value=(False, 0.5, 'test-model')):
            response = self.client.post('/', {**SAMPLE, 'income': '5000.25', 'co_income': '10.50'})
        self.assertRedirects(response, '/result/')
        self.assertFalse(LoanApplication.objects.get().predicted_approval)
        response = self.client.get('/result/')
        self.assertContains(response, 'Non-approval predicted')
        self.assertContains(response, '5010.75')

    def test_another_browser_cannot_view_saved_result(self):
        self.client.post('/', SAMPLE)
        self.assertRedirects(Client().get('/result/'), '/')

    def test_history_reopens_older_records_and_survives_return_visit(self):
        self.client.post('/', SAMPLE)
        first = LoanApplication.objects.get()
        self.client.post('/', {**SAMPLE, 'applicant_name': 'Second Applicant'})
        self.assertEqual(LoanApplication.objects.count(), 2)
        response = self.client.get(reverse('history'))
        self.assertContains(response, 'Demo Applicant')
        self.assertContains(response, 'Second Applicant')
        returning_browser = Client()
        returning_browser.cookies = self.client.cookies.copy()
        detail_url = reverse('application_detail', args=[first.pk])
        response = returning_browser.get(detail_url)
        self.assertContains(response, 'Demo Applicant')
        self.assertContains(response, 'demo@example.com')
        self.assertContains(response, 'Your saved details')
        self.assertContains(response, 'Graduate')
        self.assertEqual(LoanApplication.objects.count(), 2)
        self.assertEqual(returning_browser.session.get_expiry_age(), 365 * 24 * 60 * 60)

    def test_history_and_detail_are_private_to_the_browser(self):
        self.client.post('/', SAMPLE)
        application = LoanApplication.objects.get()
        outsider = Client()
        self.assertNotContains(outsider.get(reverse('history')), 'Demo Applicant')
        self.assertEqual(outsider.get(reverse('application_detail', args=[application.pk])).status_code, 404)

    def test_history_pagination(self):
        self.client.post('/', SAMPLE)
        original = LoanApplication.objects.get()
        for i in range(11):
            LoanApplication.objects.create(browser_owner=original.browser_owner,
                applicant_name=f'History sample {i}', inputs=original.inputs,
                predicted_approval=True, interest_estimate=0.5, model_version='test')
        first_page = self.client.get(reverse('history'))
        self.assertEqual(len(first_page.context['page']), 10)
        second_page = self.client.get(reverse('history'), {'page': 2})
        self.assertEqual(len(second_page.context['page']), 2)

    def test_only_current_legacy_record_is_adopted(self):
        first = LoanApplication.objects.create(applicant_name='Legacy record', inputs={},
            predicted_approval=True, interest_estimate=0.5, model_version='old')
        other = LoanApplication.objects.create(applicant_name='Other legacy', inputs={},
            predicted_approval=False, interest_estimate=0.5, model_version='old')
        session = self.client.session
        session['application_id'] = first.pk
        session.save()
        self.assertContains(self.client.get(reverse('history')), 'Legacy record')
        first.refresh_from_db()
        other.refresh_from_db()
        self.assertIsNotNone(first.browser_owner)
        self.assertIsNone(other.browser_owner)

    def test_real_approval_and_non_approval_examples(self):
        scenarios = [
            ('positive_credit', {}, True),
            ('negative_credit', {'credit_history': '0'}, False),
        ]
        for name, changes, expected in scenarios:
            with self.subTest(scenario=name):
                self.client.post('/', {**SAMPLE, **changes})
                latest = LoanApplication.objects.first()
                self.assertEqual(latest.predicted_approval, expected)
                response = self.client.get(reverse('application_detail', args=[latest.pk]))
                self.assertContains(response, 'Approval predicted' if expected else 'Non-approval predicted')

    def test_valid_coapplicant_only_income_and_optional_contacts(self):
        self.client.post('/', {**SAMPLE, 'income': '0', 'co_income': '3000.50',
                              'email': '', 'mobile': '', 'coapplicant_name': ''})
        application = LoanApplication.objects.get()
        self.assertEqual(application.inputs['co_income'], 3000.5)
        self.assertContains(self.client.get('/result/'), '3000.50')

    def test_missing_fields_and_invalid_boundaries_do_not_save(self):
        changes = ({'applicant_name': ''}, {'loan_amount': '-1'}, {'co_income': '-1'},
                   {'mobile': 'abcdefg'}, {'income': 'Infinity'}, {'loan_term': '1.5'},
                   {'education': 'unknown'}, {'dependents': '4'})
        for change in changes:
            with self.subTest(change=change):
                response = self.client.post('/', {**SAMPLE, **change})
                self.assertTrue(response.context['form'].errors)
        self.assertFalse(LoanApplication.objects.exists())
