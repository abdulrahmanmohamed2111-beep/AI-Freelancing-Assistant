"""Workflow navigation must retain results and never regenerate on view changes."""
import copy
import json
import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest
from assistant_core.profile import Profile
from assistant_core.access import Principal
from assistant_core.providers import ProviderError
from assistant_core.sample import SAMPLE_ANALYSIS, SAMPLE_JOB
from assistant_core.estimation import EstimateInputs, calculate
from test_estimation import plan
from assistant_core.schemas import capability_requirements

APP=str(Path(__file__).resolve().parents[1]/'app.py')


class OpportunityNavigationTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('auth_ui.require_login',return_value=Principal('test-owner','tester','personal')))
        folder=self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.dict(os.environ,{'FREELANCE_DATA_DIR':folder}))
        self.stack.enter_context(patch('cv_page.model_settings',return_value=None))
        self.gen=self.stack.enter_context(patch('assistant_core.providers.generate',return_value=json.dumps(SAMPLE_ANALYSIS)))
        def suggestions(settings,analysis,job):
            return {'version':'test','status':'ready','requirements':[
                {'requirement_index':i,'level':'important','basis':'inferred',
                 'reason':'Material to the requested delivery.','evidence_quote':r['evidence_quote'],
                 'mandatory_quote':''} for i,r in enumerate(capability_requirements(analysis))]}
        self.prioritize=self.stack.enter_context(patch('assistant_core.priorities.suggest_priorities',side_effect=suggestions))
        for name in ['assistant_core.profile.load_profile','rag_ui.load_profile','estimate_ui.load_profile']:
            self.stack.enter_context(patch(name,return_value=(Profile(availability_hours_per_week=10),1)))
        self.retrieve=self.stack.enter_context(patch('assistant_core.rag.retrieve',return_value=[]))
        self.match=self.stack.enter_context(patch('assistant_core.matching.match_requirements',
            return_value={'score':0,'rubric':'Test rubric','requirements':[]}))
        self.persist=self.stack.enter_context(patch('assistant_core.runs.persist_match',return_value='test-run'))

    def click(self,app,label):
        next(b for b in app.button if b.label==label).click().run()
        self.assertFalse(app.exception)
        return app

    def analyzed(self):
        app=AppTest.from_file(APP).run()
        app.text_area[0].set_value(SAMPLE_JOB)
        return self.click(app,'Analyze job')

    def test_each_stage_is_isolated_and_navigation_reuses_results(self):
        app=self.analyzed()
        self.match.assert_not_called()
        self.assertFalse(any(m.label=='Evidence coverage' for m in app.metric))
        self.assertEqual(len(app.text_area),0)
        self.assertTrue(next(b for b in app.button if b.label=='Matching').disabled)
        self.assertTrue(next(b for b in app.button if b.label=='Estimation').disabled)
        self.click(app,'Check my fit')
        self.assertTrue(any(m.label=='Evidence coverage' for m in app.metric))
        self.assertFalse(any(m.label=='Budget stated' for m in app.metric))
        self.assertFalse(any(b.label=='Generate time & cost estimate' for b in app.button))
        self.click(app,'Estimate this project')
        self.assertFalse(any(m.label=='Evidence coverage' for m in app.metric))
        self.assertTrue(any(b.label=='Generate time & cost estimate' for b in app.button))
        self.assertTrue(next(b for b in app.button if b.label=='Create proposal').disabled)
        for label in ['Analysis','View my fit','Estimation','Back to matching','Back to analysis']:
            self.click(app,label)
        self.assertEqual(self.gen.call_count,1)
        self.assertEqual(self.retrieve.call_count,1)
        self.assertEqual(self.match.call_count,1)
        self.assertEqual(self.persist.call_count,1)

    def test_analysis_weights_are_applied_automatically_without_user_controls(self):
        app=self.analyzed()
        self.assertFalse(any(c.key and c.key.startswith('match_priority_') for c in app.selectbox))
        self.assertFalse(any(e.label=='Review matching priorities' for e in app.expander))
        self.assertEqual(self.gen.call_count,1)
        self.match.assert_not_called()
        self.click(app,'Check my fit')
        self.assertTrue(all(w==2 for w in self.match.call_args.kwargs['priorities'].values()))
        self.assertEqual(self.prioritize.call_count,1)
        decision=app.session_state['analysis_result']['result']['matching']['priority_review']['decisions'][0]
        self.assertFalse(decision['user_changed'])
        self.assertEqual(decision['selection_mode'],'automatic')

    def test_unavailable_assessment_preserves_analysis_without_manual_weight_controls(self):
        self.prioritize.side_effect=None
        self.prioritize.return_value={'version':'test','status':'unavailable','requirements':[]}
        app=self.analyzed()
        self.assertFalse(any(c.key and c.key.startswith('match_priority_') for c in app.selectbox))
        self.assertTrue(any('temporarily incomplete' in str(c.value) for c in app.info))
        self.click(app,'Check my fit')
        self.assertTrue(all(v==1 for v in self.match.call_args.kwargs['priorities'].values()))

    def test_complexity_is_visible_and_independent_of_matching(self):
        self.prioritize.side_effect=None
        self.prioritize.return_value={'version':'test','status':'ready','requirements':[],
            'complexity':{'level':'simple','reason':'Narrow local API scope.',
                          'factors':[{'explanation':'Small scope.','evidence_quote':'REST API'}],
                          'unknowns':['Authentication scope']}}
        app=self.analyzed()
        self.assertTrue(any(x.value=='Project complexity · Simple' for x in app.subheader))
        self.match.assert_not_called()

    def test_retry_scope_preserves_analysis_and_does_not_repeat_job_analysis(self):
        self.prioritize.side_effect=None
        self.prioritize.return_value={'version':'test','status':'unavailable','requirements':[]}
        app=self.analyzed()
        before=copy.deepcopy(app.session_state['analysis_result']['result']['analysis'])
        self.prioritize.return_value={'version':'test','status':'ready','requirements':[],
            'complexity':{'level':'simple','reason':'Small scope.',
                          'factors':[{'explanation':'API work.','evidence_quote':'REST API'}],'unknowns':[]}}
        self.click(app,'Retry scope assessment')
        after=app.session_state['analysis_result']['result']['analysis']
        self.assertEqual(after['requirements'],before['requirements'])
        self.assertEqual(after['summary'],before['summary'])
        self.assertEqual(self.gen.call_count,1)
        self.match.assert_not_called()
        self.persist.assert_not_called()
        self.assertTrue(any(x.value=='Project complexity · Simple' for x in app.subheader))
        self.assertFalse(any(b.label=='Retry scope assessment' for b in app.button))

    def test_failed_matching_or_save_preserves_analysis_and_can_retry(self):
        for failure in ['model','save']:
            with self.subTest(failure=failure):
                app=self.analyzed()
                accepted=copy.deepcopy(app.session_state['analysis_result']['result']['analysis'])
                self.match.side_effect=ProviderError('Temporary failure') if failure=='model' else None
                self.persist.side_effect=OSError('Save failed') if failure=='save' else None
                self.click(app,'Check my fit')
                self.assertTrue(app.error)
                self.assertEqual(app.session_state['analysis_result']['result']['analysis'],accepted)
                self.assertNotIn('matching',app.session_state['analysis_result']['result'])
                self.match.side_effect=None
                self.persist.side_effect=None
                self.click(app,'Check my fit')
                self.assertIn('matching',app.session_state['analysis_result']['result'])

    def test_edit_cancel_failure_and_new_analysis_handle_old_results_safely(self):
        app=self.analyzed()
        self.click(app,'Check my fit')
        before=copy.deepcopy(app.session_state['analysis_result'])
        self.click(app,'Edit job description')
        self.assertEqual(app.text_area[0].value,SAMPLE_JOB)
        app.text_area[0].set_value('Different job description long enough to analyze.')
        self.gen.side_effect=ProviderError('Try later')
        self.click(app,'Analyze job')
        self.assertTrue(app.error)
        self.assertEqual(app.session_state['analysis_result'],before)
        self.click(app,'Back to analysis')
        self.assertEqual(app.title[0].value,SAMPLE_ANALYSIS['title'])
        self.click(app,'Edit job description')
        self.gen.side_effect=None
        self.click(app,'Analyze job')
        self.assertNotIn('matching',app.session_state['analysis_result']['result'])
        self.assertNotIn('run_id',app.session_state['analysis_result'])
        self.assertTrue(next(b for b in app.button if b.label=='Estimation').disabled)

    def test_estimate_survives_navigation_without_new_model_or_save_calls(self):
        inputs=EstimateInputs(weekly_hours=10,contingency_percent=20)
        estimate={'contract_version':'delivery-estimate-v2','plan':plan().model_dump(),
                  'inputs':inputs.model_dump(),'calculation':calculate(plan(),inputs)}
        graph=MagicMock()
        graph.invoke.return_value={'estimation':estimate}
        with patch('estimate_ui.build_estimation_graph',return_value=graph), \
             patch('estimate_ui.save_estimation',return_value=1) as save:
            app=self.analyzed()
            self.click(app,'Check my fit')
            self.click(app,'Estimate this project')
            self.click(app,'Generate time & cost estimate')
            self.assertTrue(any(m.label=='Effort including contingency' for m in app.metric))
            for label in ['Analysis','Matching','Estimation']:
                self.click(app,label)
            self.assertEqual(app.session_state['analysis_result']['estimate_revision'],1)
            self.assertEqual(app.session_state['analysis_result']['result']['estimation'],estimate)
            self.assertEqual(graph.invoke.call_count,1)
            self.assertEqual(save.call_count,1)

    def test_profile_round_trip_keeps_the_current_stage(self):
        app=self.analyzed()
        self.click(app,'Check my fit')
        app.selectbox(key='workspace_page').set_value('My profile').run()
        self.assertFalse(app.exception)
        app.selectbox(key='workspace_page').set_value('Opportunity workspace').run()
        self.assertFalse(app.exception)
        self.assertTrue(any(m.label=='Evidence coverage' for m in app.metric))
        self.assertEqual(self.gen.call_count,1)
        self.assertEqual(self.match.call_count,1)
