import copy,json,unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from assistant_core.access import Principal
from assistant_core.resume import checkpoint_payload
from assistant_core.sample import SAMPLE_ANALYSIS,SAMPLE_JOB
from browser_session import read_token
from test_proposal_agent import fixture

A=Principal('a'*32,'alice','user:'+'a'*32)
TOKEN='s'*43
APP=str(Path(__file__).resolve().parents[1]/'app.py')

class CheckpointTests(unittest.TestCase):
    def test_run_checkpoint_contains_only_location_not_private_forms_or_results(self):
        state={'workspace_page':'Opportunity workspace','opportunity_stage':'Proposal',
            'auth_token':'SECRET','login_password':'PASSWORD','cv_private_draft':'PRIVATE_CV',
            'analysis_result':{'workspace':A.workspace_id,'origin':'live_service','run_id':'owner-run',
                'result':{'retrieval':['PRIVATE_PROFILE_DATA']}}}
        payload=checkpoint_payload(state,A.workspace_id)
        self.assertEqual(payload,{'page':'Opportunity workspace','stage':'Proposal','run_id':'owner-run'})
        self.assertNotIn('SECRET',json.dumps(payload));self.assertNotIn('PRIVATE',json.dumps(payload))

    def test_pre_matching_analysis_and_job_draft_can_resume_without_model_calls(self):
        state={'opportunity_stage':'Analysis','job_description':SAMPLE_JOB,
            'analysis_result':{'workspace':A.workspace_id,'origin':'live_service','job':SAMPLE_JOB,
                'result':{'analysis':SAMPLE_ANALYSIS,'raw_response':'PRIVATE_RAW'}}}
        payload=checkpoint_payload(state,A.workspace_id)
        self.assertEqual(payload['analysis_draft']['analysis'],SAMPLE_ANALYSIS)
        self.assertNotIn('PRIVATE_RAW',json.dumps(payload))
        self.assertNotIn('analysis_draft',checkpoint_payload(state,'user:'+'b'*32))

    def test_browser_cookie_is_opaque_and_rejects_invalid_values(self):
        for value,expected in [(TOKEN,TOKEN),('bad; injected=value',None),('<script>',None),('',None)]:
            with patch('browser_session.st.context',SimpleNamespace(cookies={'freelance_session_v1':value})):
                self.assertEqual(read_token(),expected)

class RefreshUITests(unittest.TestCase):
    def test_fresh_websocket_restores_cookie_login_and_saved_proposal_page(self):
        c,b,a,e=fixture();refs=c.references.model_dump();refs['workspace_id']=A.workspace_id
        b['context']['references']=refs;b['draft']['references']=copy.deepcopy(refs)
        saved={'workspace':A.workspace_id,'origin':'live_service','run_id':'synthetic-run','profile_revision':2,
            'estimate_revision':1,'proposal_revision':1,'job':'Synthetic job','seconds':None,
            'result':{'analysis':a,'matching':{'score':0,'requirements':[]},'retrieval':[],'estimation':e,'proposal':b,'error':''}}
        checkpoint={'page':'Opportunity workspace','stage':'Proposal','run_id':'synthetic-run','proposal_view':'Review & export'}
        with patch('auth_ui.auth.accounts_ready',return_value=True), \
             patch('auth_ui.read_token',return_value=TOKEN), \
             patch('auth_ui.sync_cookie',return_value={'saved':True}), \
             patch('auth_ui.auth.session_principal',return_value=A) as resolve, \
             patch('resume_ui.load_checkpoint',return_value=checkpoint), \
             patch('resume_ui.save_checkpoint'),patch('resume_ui.load_run',return_value=saved) as load, \
             patch('proposal_ui.proposal_sources',return_value=(refs,{'analysis':a,'estimation':e,'matching':saved['result']['matching'],'retrieval':[]})), \
             patch('assistant_core.providers.generate') as generate:
            app=AppTest.from_file(APP).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['auth_token'],TOKEN)
            self.assertEqual(app.session_state['opportunity_stage'],'Proposal')
            self.assertTrue(any(x.value=='Prepare your client proposal' for x in app.subheader))
            self.assertEqual(app.session_state['proposal_view'],'Review & export')
            resolve.assert_called_with(TOKEN);load.assert_called_once_with(A.workspace_id,'synthetic-run')
            generate.assert_not_called()

    def test_expired_cookie_never_restores_private_results_and_is_cleared(self):
        with patch('auth_ui.auth.accounts_ready',return_value=True),patch('auth_ui.read_token',return_value=TOKEN), \
             patch('auth_ui.sync_cookie',return_value={}) as sync,patch('auth_ui.auth.session_principal',return_value=None), \
             patch('resume_ui.load_checkpoint') as load:
            app=AppTest.from_file(APP).run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.label=='Sign in' for b in app.button))
            self.assertTrue(any(c.kwargs.get('clear') for c in sync.call_args_list))
            load.assert_not_called()

    def test_profile_page_and_completed_analysis_resume_before_rendering(self):
        checkpoint={'page':'My profile','stage':'Analysis','analysis_draft':{'job':SAMPLE_JOB,'analysis':SAMPLE_ANALYSIS}}
        with patch('auth_ui.auth.accounts_ready',return_value=True),patch('auth_ui.read_token',return_value=TOKEN), \
             patch('auth_ui.sync_cookie',return_value={}),patch('auth_ui.auth.session_principal',return_value=A), \
             patch('resume_ui.load_checkpoint',return_value=checkpoint),patch('resume_ui.save_checkpoint'), \
             patch('profile_page.render_profile') as profile,patch('assistant_core.providers.generate') as generate:
            app=AppTest.from_file(APP).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox(key='workspace_page').value,'My profile')
            self.assertEqual(app.session_state['analysis_result']['result']['analysis'],SAMPLE_ANALYSIS)
            profile.assert_called_once_with(A.workspace_id);generate.assert_not_called()

    def test_profile_selection_is_checkpointed_before_page_stop(self):
        with patch('auth_ui.auth.accounts_ready',return_value=True),patch('auth_ui.read_token',return_value=TOKEN), \
             patch('auth_ui.sync_cookie',return_value={}),patch('auth_ui.auth.session_principal',return_value=A), \
             patch('resume_ui.load_checkpoint',return_value={}),patch('resume_ui.save_checkpoint') as save, \
             patch('profile_page.render_profile'):
            app=AppTest.from_file(APP).run()
            app.selectbox(key='workspace_page').set_value('My profile').run()
            self.assertFalse(app.exception)
            self.assertEqual(save.call_args.args[2]['page'],'My profile')
