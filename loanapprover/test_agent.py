import json
from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .agent import ApplicationGuide, OllamaClient, AgentUnavailable
from .models import LoanApplication, ApplicationGuideRun
from .tests import SAMPLE


def tool(*names):
    return {'role': 'assistant', 'content': '', 'tool_calls': [
        {'function': {'name': name, 'arguments': {}}} for name in names]}


def answer(summary='Here is the model-written explanation.'):
    return {'role': 'assistant', 'content': json.dumps({
        'summary': summary, 'checklist': ['Check your saved details.', 'Ask the lender for its requirements.']})}


@override_settings(LOAN_HELPER_MODEL='local-fixture')
class ApplicationGuideTests(TestCase):
    def setUp(self):
        with patch('loanapprover.views.predict', return_value=(True, .5, 'fixture')):
            self.client.post('/', SAMPLE)
        self.application = LoanApplication.objects.get()

    def run_review(self):
        return self.client.post(reverse('helper'), {'application': self.application.pk, 'goal': 'review'})

    def test_model_selects_tools_and_writes_the_final_result(self):
        with patch.object(OllamaClient, 'chat', side_effect=[
                tool('read_profile'), tool('read_estimate', 'inspect_details'), answer('A unique model response.')]):
            report = ApplicationGuide(self.application, 'review').run()
        self.assertEqual(report['summary'], 'A unique model response.')
        self.assertEqual(report['generation'], 'model_written')
        self.assertEqual([s['tool'] for s in report['trace']], ['read_profile', 'read_estimate', 'inspect_details'])
        self.assertTrue(report['details']['valid'])
        self.assertEqual(report['estimate']['outcome'], 'Approval predicted')

    def test_model_can_choose_another_order_and_extra_tools(self):
        with patch.object(OllamaClient, 'chat', side_effect=[
                tool('read_guidance', 'inspect_details'), tool('read_estimate'), answer()]):
            report = ApplicationGuide(self.application, 'review').run()
        self.assertEqual([x['tool'] for x in report['trace']], ['read_guidance', 'inspect_details', 'read_estimate'])

    def test_successful_report_is_saved_and_refresh_does_not_rerun_model(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('inspect_details', 'read_estimate'), answer()]) as model:
            response = self.run_review()
            run = ApplicationGuideRun.objects.get()
            self.assertRedirects(response, reverse('helper_run', args=[run.pk]))
            self.client.get(response.url)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(run.report['summary'], 'Here is the model-written explanation.')
        self.assertEqual(ApplicationGuideRun.objects.count(), 1)
        self.application.refresh_from_db()
        self.assertEqual(self.application.inputs['income'], 5849)
        self.assertTrue(self.application.predicted_approval)

    def test_unavailable_model_returns_error_without_fake_report(self):
        with patch.object(OllamaClient, 'chat', side_effect=OSError('offline')):
            response = self.run_review()
        self.assertContains(response, 'The AI assistant could not complete this request')
        self.assertFalse(ApplicationGuideRun.objects.exists())

    def test_model_cannot_call_unknown_repeated_or_parameterized_tools(self):
        parameterized = tool('read_estimate')
        parameterized['tool_calls'][0]['function']['arguments'] = {'application_id': 99}
        for responses in ([tool('delete_all_applications')], [tool('read_estimate'), tool('read_estimate')],
                          [parameterized] * ApplicationGuide.MAX_TURNS, [tool('read_estimate', 'read_estimate')]):
            with self.subTest(responses=responses):
                with patch.object(OllamaClient, 'chat', side_effect=responses):
                    with self.assertRaises(AgentUnavailable):
                        ApplicationGuide(self.application, 'explain').run()
        self.assertEqual(LoanApplication.objects.count(), 1)

    def test_model_cannot_finish_without_relevant_evidence(self):
        with patch.object(OllamaClient, 'chat', return_value=answer()) as model:
            with self.assertRaises(AgentUnavailable):
                ApplicationGuide(self.application, 'review').run()
        self.assertEqual(model.call_count, ApplicationGuide.MAX_TURNS)

    def test_plain_text_gets_structured_by_the_same_model(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('read_estimate'),
                {'content': 'An explanation in prose.'}, answer('Structured by the model.')]) as model:
            report = ApplicationGuide(self.application, 'explain').run()
        self.assertEqual(report['summary'], 'Structured by the model.')
        self.assertTrue(model.call_args.kwargs['structured'])

    def test_invalid_final_schema_is_rejected(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('read_estimate'),
                {'content': '{"summary": "Missing checklist"}'}, {'content': '{"summary": "Still missing"}'}]):
            with self.assertRaises(AgentUnavailable):
                ApplicationGuide(self.application, 'explain').run()

    def test_invalid_details_and_negative_outcome_are_facts_from_tools(self):
        self.application.inputs['income'] = -1
        self.application.predicted_approval = False
        self.assertFalse(ApplicationGuide(self.application, 'review').inspect_details()['valid'])
        self.assertEqual(ApplicationGuide(self.application, 'explain').read_estimate()['outcome'], 'Non-approval predicted')
        self.assertEqual(set(ApplicationGuide(self.application, 'review').read_profile()),
                         {'monthly_applicant_income_units', 'monthly_coapplicant_income_units', 'combined_monthly_income_units',
                          'loan_amount_in_thousands', 'full_loan_amount_in_currency_units', 'repayment_term_months', 'currency'})

    def test_other_browser_cannot_use_application_or_open_report(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('inspect_details', 'read_estimate'), answer()]):
            self.run_review()
        run = ApplicationGuideRun.objects.get()
        outsider = Client()
        with patch.object(OllamaClient, 'chat') as model:
            response = outsider.post(reverse('helper'), {'application': self.application.pk, 'goal': 'review'})
            self.assertEqual(response.status_code, 200)
            model.assert_not_called()
        self.assertEqual(outsider.get(reverse('helper_run', args=[run.pk])).status_code, 404)
        self.assertEqual(ApplicationGuideRun.objects.count(), 1)

    def test_empty_state_unknown_goal_and_csrf(self):
        self.assertContains(Client().get(reverse('helper')), 'Create an application')
        response = self.client.post(reverse('helper'), {'application': self.application.pk, 'goal': 'approve_loan'})
        self.assertTrue(response.context['form'].errors)
        self.assertFalse(ApplicationGuideRun.objects.exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse('helper'), {}).status_code, 403)

    def test_saved_generated_report_survives_returning_browser(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('inspect_details', 'read_estimate'), answer()]):
            self.run_review()
        run = ApplicationGuideRun.objects.get()
        returning = Client()
        returning.cookies = self.client.cookies.copy()
        self.assertContains(returning.get(reverse('helper_run', args=[run.pk])), 'AI-generated response')

    def test_ollama_protocol_and_structured_output(self):
        with patch('loanapprover.agent.request.build_opener') as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps({'message': answer()}).encode()
            client = OllamaClient()
            client.chat([{'role': 'user', 'content': 'Explain my estimate'}], ['read_estimate'])
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url, 'http://127.0.0.1:11434/api/chat')
            body = json.loads(req.data)
            self.assertFalse(body['think'])
            self.assertEqual(body['tools'][0]['function']['name'], 'read_estimate')
            self.assertNotIn(SAMPLE['email'], req.data.decode())
            client.chat([], [], structured=True)
            self.assertIn('format', json.loads(opener.return_value.open.call_args.args[0].data))

    @override_settings(LOAN_HELPER_MODEL='qwen3:cloud')
    def test_cloud_model_is_not_allowed(self):
        with patch('loanapprover.agent.request.build_opener') as opener:
            with self.assertRaises(AgentUnavailable):
                OllamaClient()
        opener.assert_not_called()

    def test_total_agent_deadline(self):
        with patch.object(ApplicationGuide, 'remaining_seconds', return_value=-1):
            with patch.object(OllamaClient, 'chat') as model:
                with self.assertRaises(AgentUnavailable):
                    ApplicationGuide(self.application, 'review').run()
                model.assert_not_called()

    def test_unsupported_lender_claim_or_percentage_quote_is_rejected(self):
        for summary in ('The lender has made a decision.', 'Your rate is 5%.', 'Your income is $5849.', 'The amount is 120 dollars.'):
            engine = ApplicationGuide(self.application, 'explain')
            with self.subTest(summary=summary):
                with self.assertRaises(AgentUnavailable):
                    engine._final_report(answer(summary)['content'], 'fixture')

    def test_numeric_question_requires_profile_evidence(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('read_estimate'), answer(), tool('read_profile'), answer()]) as model:
            report = ApplicationGuide(self.application, 'explain', 'What is my monthly income?').run()
        self.assertIn('read_profile', [step['tool'] for step in report['trace']])
        self.assertEqual(model.call_count, 4)
        profile = ApplicationGuide(self.application, 'review').read_profile()
        self.assertEqual(profile['combined_monthly_income_units'], 5849)
        self.assertEqual(profile['full_loan_amount_in_currency_units'], 120000)


    def test_langgraph_records_nodes_and_reuses_compilation_without_shared_state(self):
        from .agent_graph import application_graph
        with patch.object(OllamaClient, 'chat', side_effect=[tool('read_estimate'), answer('First report.'),
                tool('read_estimate'), answer('Second report.')]):
            first = ApplicationGuide(self.application, 'explain').run()
            second = ApplicationGuide(self.application, 'explain').run()
        self.assertEqual(first['orchestrator'], 'langgraph')
        self.assertEqual(first['graph_steps'], ['model', 'tools', 'model', 'validate'])
        self.assertEqual(first['model_calls'], 2)
        self.assertEqual(first['tool_calls'], 1)
        self.assertEqual(first['summary'], 'First report.')
        self.assertEqual(second['summary'], 'Second report.')
        self.assertEqual(len(second['trace']), 1)
        self.assertIs(application_graph(), application_graph())


    def test_graph_rejects_parameters_before_model_corrects_them(self):
        bad = tool('read_estimate')
        bad['tool_calls'][0]['function']['arguments'] = {'application_id': 999}
        with patch.object(OllamaClient, 'chat', side_effect=[bad, tool('read_estimate'), answer()]):
            report = ApplicationGuide(self.application, 'explain').run()
        self.assertEqual(report['tool_calls'], 1)
        self.assertIn('rejected_arguments', report['graph_steps'])
        self.assertEqual(report['estimate']['outcome'], 'Approval predicted')


    def test_clear_negation_is_not_treated_as_a_lender_approval(self):
        engine = ApplicationGuide(self.application, 'explain')
        report = engine._final_report(answer('No lender has approved this application. This is an educational estimate.')['content'], 'fixture')
        self.assertIn('No lender has approved', report['summary'])


    def test_unstructured_currency_error_gets_specific_model_repair_feedback(self):
        with patch.object(OllamaClient, 'chat', side_effect=[tool('read_profile'),
                {'content': 'Your combined income is $5849.'}, answer('Your combined income is 5849 currency units.')]) as model:
            report = ApplicationGuide(self.application, 'review', 'What is my monthly income?').run()
        messages = model.call_args.args[0]
        self.assertIn('Currency is unspecified', messages[-1]['content'])
        self.assertIn('currency units', report['summary'])


    def test_exact_income_fact_is_required_and_model_can_repair_typo(self):
        self.application.inputs.update(income=5000.25, co_income=1500.50)
        with patch.object(OllamaClient, 'chat', side_effect=[tool('read_profile'),
                answer('Your combined income is 650-75 currency units.'),
                answer('Your combined monthly income is 6,500.75 currency units.')]) as model:
            report = ApplicationGuide(self.application, 'review', 'What is my combined monthly income?').run()
        self.assertEqual(model.call_count, 3)
        self.assertIn('6500.75', model.call_args.args[0][-1]['content'])
        self.assertIn('6,500.75', report['summary'])


    def test_invalid_amount_guidance_keeps_the_thousand_unit_scale(self):
        self.application.inputs['loan_amount'] = 0
        result = ApplicationGuide(self.application, 'review').inspect_details()
        self.assertFalse(result['valid'])
        issue = next(item for item in result['issues'] if 'loan amount' in item['field'].lower())
        self.assertIn('thousand', ' '.join(issue['messages']))
        self.assertNotIn('0.01 units', ' '.join(issue['messages']))
