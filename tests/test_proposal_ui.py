import copy,unittest,os,tempfile
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from test_proposal_agent import fixture,COPY
from assistant_core.profile import Profile

SCRIPT='''
import streamlit as st
from proposal_ui import render_proposal
from test_proposal_agent import fixture
if 'saved' not in st.session_state:
 c,b,a,e=fixture()
 st.session_state.saved={'workspace':'demo','run_id':'synthetic-run','profile_revision':2,
  'estimate_revision':1,'result':{'analysis':a,'matching':{'score':0,'requirements':[]},'estimation':e}}
render_proposal(st.session_state.saved)
'''

class ProposalUITests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        environment=patch.dict(os.environ,{'FREELANCE_DATA_DIR':folder.name})
        environment.start();self.addCleanup(environment.stop)
        profile=patch('proposal_ui.load_profile',return_value=(Profile(),2))
        self.profile=profile.start();self.addCleanup(profile.stop)
        reviewer=patch('proposal_ui.review_bundle',side_effect=ValueError('Synthetic reviewer unavailable.'))
        reviewer.start();self.addCleanup(reviewer.stop)

    def test_priced_estimate_suggests_milestones_and_rebalances_after_quote_change(self):
        c,b,a,e=fixture()
        first=e['plan']['tasks'][0]
        first.update(title='Build API',description='Implement the agreed API.',deliverables=['Working API'])
        second=copy.deepcopy(first);second.update(title='Verify delivery',hours_min=30,hours_max=60,deliverables=['Verified handover'])
        e['plan']['tasks'].append(second);e['inputs']['project_hourly_rate_usd']=10
        sources={'analysis':a,'estimation':e,'matching':{'requirements':[]},'retrieval':[]}
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)), \
             patch('proposal_ui.model_settings',return_value=None), \
             patch('proposal_ui.generate_copy',return_value=COPY) as generate, \
             patch('proposal_ui.save_proposal',return_value=1):
            app=AppTest.from_string(SCRIPT).run()
            self.assertFalse(app.exception)
            self.assertFalse(any(x.label=='Pricing' for x in app.selectbox))
            self.assertTrue(any(x.value=='Payment milestones' for x in app.subheader))
            self.assertEqual(next(x for x in app.number_input if x.label=='Project quote (USD)').value,720)
            next(x for x in app.text_input if x.label=='Freelancer name').set_value('Example Freelancer').run()
            next(x for x in app.number_input if x.label=='Project quote (USD)').set_value(1000.0).run()
            next(x for x in app.checkbox if 'ready to offer' in x.label).check()
            next(x for x in app.button if x.label=='Generate proposal draft').click().run()
            self.assertFalse(app.exception);generate.assert_called_once()
            pricing=generate.call_args.args[1].pricing
            self.assertEqual(pricing.method,'milestones')
            self.assertEqual(str(pricing.total_usd),'1000.0')
            self.assertEqual([m.title for m in pricing.milestones],['Build API','Verify delivery'])
            self.assertEqual([str(m.amount_usd) for m in pricing.milestones],['250.0','750.0'])
            self.assertEqual([m.task_indices for m in pricing.milestones],[[0],[1]])

    def test_unpriced_project_shows_stage_names_without_a_pricing_mode_selector(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'requirements':[]},'retrieval':[]}
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)):
            app=AppTest.from_string(SCRIPT).run()
            self.assertFalse(app.exception)
            self.assertFalse(any(x.label=='Pricing' for x in app.selectbox))
            tables=[t.value for t in app.dataframe if 'Milestone' in t.value.columns]
            self.assertEqual(len(tables),1)
            self.assertEqual(tables[0]['Milestone'].tolist(),[e['plan']['tasks'][0]['title']])
            self.assertTrue(tables[0]['Amount (USD)'].isna().all())

    def test_reviewer_feedback_is_saved_and_does_not_leak_into_client_copy(self):
        from test_reviewer import report_for
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'score':0,'requirements':[]},'retrieval':[]}
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)), \
             patch('proposal_ui.model_settings',return_value=None), \
             patch('proposal_ui.generate_copy',return_value=COPY), \
             patch('proposal_ui.review_bundle',side_effect=lambda settings,bundle:report_for(bundle)), \
             patch('proposal_ui.save_proposal',return_value=1),patch('proposal_ui.save_review',return_value=1) as save:
            app=AppTest.from_string(SCRIPT).run()
            next(x for x in app.text_input if x.label=='Freelancer name').set_value('Example Freelancer')
            next(x for x in app.checkbox if 'ready to offer' in x.label).check()
            next(x for x in app.button if x.label=='Generate proposal draft').click().run()
            self.assertFalse(app.exception);save.assert_called_once()
            self.assertIn('review',app.session_state.saved['result'])
            self.assertNotIn('Check the scope and terms before sharing.',app.session_state.saved['result']['proposal']['draft']['technical_text'])
            self.assertEqual(app.session_state.saved['result']['proposal']['approval_status'],'draft')

    def test_saved_payment_schedule_is_not_replaced_by_a_new_suggestion(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'requirements':[]},'retrieval':[]}
        b['context']['pricing'].update(method='milestones',milestones=[
            {'title':'Accepted draft','amount_usd':'100.00','task_indices':[0]},
            {'title':'Final handover','amount_usd':'300.00','task_indices':[0]}])
        b['draft']['financial_details']=copy.deepcopy(b['context']['pricing'])
        script=SCRIPT.replace('render_proposal(st.session_state.saved)',
            "st.session_state.saved['result']['proposal']=st.session_state.initial_proposal\nrender_proposal(st.session_state.saved)")
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)), \
             patch('proposal_ui.model_settings',return_value=None), \
             patch('proposal_ui.generate_copy',return_value=COPY) as generate,patch('proposal_ui.save_proposal',return_value=2):
            app=AppTest.from_string(script);app.session_state.initial_proposal=b
            app.run();self.assertFalse(app.exception)
            next(x for x in app.checkbox if 'ready to offer' in x.label).check()
            next(x for x in app.button if x.label=='Generate proposal draft').click().run()
            self.assertFalse(app.exception)
            pricing=generate.call_args.args[1].pricing
            self.assertEqual([m.title for m in pricing.milestones],['Accepted draft','Final handover'])
            self.assertEqual([float(m.amount_usd) for m in pricing.milestones],[100,300])

    def test_profile_name_is_suggested_and_saved_draft_name_takes_precedence(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'requirements':[]},'retrieval':[]}
        self.profile.return_value=(Profile(display_name='Profile Name'),2)
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)):
            app=AppTest.from_string(SCRIPT).run()
            self.assertFalse(app.exception)
            self.assertEqual(next(x for x in app.text_input if x.label=='Freelancer name').value,'Profile Name')
            script=SCRIPT.replace('render_proposal(st.session_state.saved)',
                "st.session_state.saved['result']['proposal']=fixture()[1]\nrender_proposal(st.session_state.saved)")
            app=AppTest.from_string(script).run()
            self.assertEqual(next(x for x in app.text_input if x.label=='Freelancer name').value,'Example Freelancer')

    def test_blank_or_whitespace_name_shows_clear_message_without_generation_or_save(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'requirements':[]},'retrieval':[]}
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)), \
             patch('proposal_ui.generate_copy') as generate,patch('proposal_ui.save_proposal') as save:
            app=AppTest.from_string(SCRIPT).run()
            next(x for x in app.text_input if x.label=='Freelancer name').set_value('   ')
            next(x for x in app.checkbox if 'ready to offer' in x.label).check()
            next(x for x in app.button if x.label=='Generate proposal draft').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any('Enter your name' in str(x.value) for x in app.error))
            self.assertFalse(any('pydantic' in str(x.value).lower() for x in app.error))
            generate.assert_not_called();save.assert_not_called()

    def test_price_and_payment_edits_save_without_another_model_call(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'requirements':[]},'retrieval':[]}
        script=SCRIPT.replace('render_proposal(st.session_state.saved)',
            "if 'proposal' not in st.session_state.saved['result']:\n st.session_state.saved['result']['proposal']=fixture()[1]\n st.session_state.saved['proposal_revision']=1\nrender_proposal(st.session_state.saved)")
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)), \
             patch('proposal_ui.generate_copy') as generate,patch('proposal_ui.save_proposal',return_value=2) as save:
            app=AppTest.from_string(script).run()
            next(x for x in app.number_input if x.label=='Reviewed project quote (USD)').set_value(700.0)
            next(x for x in app.text_area if x.label=='Reviewed payment terms').set_value('Payment after accepted delivery.')
            next(x for x in app.button if x.label=='Save reviewed proposal').click().run()
            self.assertFalse(app.exception);generate.assert_not_called()
            written=save.call_args.args[2]
            self.assertEqual(written['context']['pricing']['total_usd'],'700.0')
            self.assertEqual(written['draft']['financial_details'],written['context']['pricing'])
            self.assertEqual(written['details']['payment_terms'],'Payment after accepted delivery.')

    def test_low_match_can_generate_and_export_after_explicit_review(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'score':0,'requirements':[]},'retrieval':[]}
        with patch('proposal_ui.proposal_sources',return_value=(c.references.model_dump(),sources)), \
             patch('proposal_ui.model_settings',return_value=None), \
             patch('proposal_ui.generate_copy',return_value=COPY) as generate, \
             patch('proposal_ui.save_proposal',side_effect=[1,2]) as save, \
             patch('proposal_ui.fresh_proposal',side_effect=lambda *args: {**b,'approval_status':'approved'}):
            app=AppTest.from_string(SCRIPT).run()
            self.assertFalse(app.exception)
            next(x for x in app.text_input if x.label=='Freelancer name').set_value('Example Freelancer')
            next(x for x in app.checkbox if 'ready to offer' in x.label).check()
            next(x for x in app.button if x.label=='Generate proposal draft').click().run()
            self.assertFalse(app.exception);generate.assert_called_once();save.assert_called_once()
            self.assertEqual(app.session_state.saved['result']['proposal']['context']['pricing']['method'],'unpriced')
            next(x for x in app.checkbox if 'approve this copy' in x.label).check()
            next(x for x in app.button if x.label=='Save reviewed proposal').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state.saved['result']['proposal']['approval_status'],'approved')
            self.assertEqual(save.call_count,2)

    def test_new_estimate_blocks_old_draft_before_export(self):
        c,b,a,e=fixture();sources={'analysis':a,'estimation':e,'matching':{'requirements':[]}}
        script=SCRIPT.replace('render_proposal(st.session_state.saved)',
            "st.session_state.saved['result']['proposal']=fixture()[1]\nst.session_state.saved['estimate_revision']=2\nrender_proposal(st.session_state.saved)")
        refs=c.references.model_dump();refs['estimation_revision']=2
        with patch('proposal_ui.proposal_sources',return_value=(refs,sources)),patch('proposal_ui.fresh_proposal') as fresh:
            app=AppTest.from_string(script).run()
            self.assertFalse(app.exception)
            self.assertTrue(any('earlier estimate' in str(x.value) for x in app.warning))
            fresh.assert_not_called()
