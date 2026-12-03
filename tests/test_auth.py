import copy
import json
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from assistant_core import auth,database,profile,rag,runs
from assistant_core.access import Principal,account_scope,require_workspace,active_workspace,AccessDenied
from assistant_core.sample import SAMPLE_ANALYSIS,SAMPLE_JOB

APP=str(Path(__file__).resolve().parents[1]/'app.py')
A=Principal('a'*32,'alice','user:'+'a'*32)
B=Principal('b'*32,'bob','user:'+'b'*32)


class PasswordTests(unittest.TestCase):
    def test_salted_password_hash_verification_and_limits(self):
        password='Synthetic test password 2026!'
        first=auth.hash_password(password)
        second=auth.hash_password(password)
        self.assertNotEqual(first,second)
        self.assertNotIn(password,first)
        self.assertTrue(auth.verify_password(password,first))
        self.assertFalse(auth.verify_password('wrong password',first))
        self.assertFalse(auth.verify_password(password,'malformed'))
        for value in ['short','x'*129]:
            with self.assertRaises(ValueError):
                auth.hash_password(value)

    def test_username_normalization_and_invalid_names(self):
        self.assertEqual(auth.normalized_username(' Alice_01 '),'alice_01')
        for value in ['ab','../alice','A B','admin@example.com']:
            with self.assertRaises(ValueError):
                auth.normalized_username(value)


class OwnershipTests(unittest.TestCase):
    def test_cross_account_operations_are_blocked_before_db_or_embeddings(self):
        with account_scope(A),patch.object(database,'connection') as connection,patch('assistant_core.embeddings.embed_query') as embed:
            require_workspace(A.workspace_id)
            operations=[lambda:profile.load_profile(B.workspace_id),
                        lambda:profile.save_profile(B.workspace_id,profile.Profile(),0),
                        lambda:database.load(B.workspace_id),
                        lambda:database.save(B.workspace_id,{},0),
                        lambda:rag.index_status(B.workspace_id),
                        lambda:rag.build_index(B.workspace_id),
                        lambda:rag.retrieve(B.workspace_id,{},1),
                        lambda:runs.persist_match(B.workspace_id,'',{},1),
                        lambda:runs.save_estimation(B.workspace_id,'run',{}),
                        lambda:runs.list_runs(B.workspace_id),
                        lambda:runs.load_run(B.workspace_id,'run')]
            for operation in operations:
                with self.subTest(operation=operation),self.assertRaises(AccessDenied):
                    operation()
            connection.assert_not_called()
            embed.assert_not_called()

    def test_scope_is_reset_after_exception_and_unauthenticated_user_id_is_denied(self):
        with self.assertRaises(RuntimeError):
            with account_scope(A):
                self.assertEqual(active_workspace(),A.workspace_id)
                raise RuntimeError('test')
        with self.assertRaises(AccessDenied):
            active_workspace()
        with self.assertRaises(AccessDenied):
            require_workspace(A.workspace_id)
        with account_scope(A):
            with self.assertRaises(AccessDenied):
                require_workspace('personal')


class AuthUITests(unittest.TestCase):
    def setUp(self):
        ready=patch('auth_ui.auth.accounts_ready',return_value=True)
        ready.start(); self.addCleanup(ready.stop)

    def test_no_job_or_profile_is_shown_before_sign_in(self):
        with patch('assistant_core.providers.generate') as generate:
            app=AppTest.from_file(APP).run()
        self.assertFalse(app.exception)
        self.assertTrue(any(b.label=='Sign in' for b in app.button))
        self.assertFalse(app.text_area)
        self.assertFalse(any(b.label=='Analyze job' for b in app.button))
        generate.assert_not_called()

    def test_history_uses_signed_in_workspace_and_reopens_without_model_calls(self):
        saved={'workspace':A.workspace_id,'origin':'live_service','job':SAMPLE_JOB,'seconds':None,
               'profile_revision':1,'run_id':'owner-run',
               'result':{'analysis':copy.deepcopy(SAMPLE_ANALYSIS),'attempts':1,'error':'',
                         'retrieval':[],'matching':{'score':0,'rubric':'Test','requirements':[]}}}
        history=[{'id':'owner-run','title':'Owner opportunity','created_at':datetime.now(timezone.utc),'status':'completed'}]
        with patch('auth_ui.auth.session_principal',return_value=A), \
             patch('assistant_core.runs.list_runs',return_value=history) as listing, \
             patch('assistant_core.runs.load_run',return_value=saved) as load, \
             patch('assistant_core.providers.generate') as generate:
            app=AppTest.from_file(APP)
            app.session_state['auth_token']='token-a'
            app.run()
            app.selectbox(key='workspace_page').set_value('Saved opportunities').run()
            self.assertFalse(app.exception)
            listing.assert_called_with(A.workspace_id)
            next(b for b in app.button if b.label=='Open workflow').click().run()
            self.assertFalse(app.exception)
            load.assert_called_once_with(A.workspace_id,'owner-run')
            self.assertEqual(app.session_state['analysis_result']['run_id'],'owner-run')
            self.assertEqual(app.selectbox(key='workspace_page').value,'Opportunity workspace')
            self.assertEqual(app.title[0].value,SAMPLE_ANALYSIS['title'])
            generate.assert_not_called()

    def test_login_clears_password_widgets_and_logout_revokes_the_session(self):
        with patch('auth_ui.auth.sign_in',return_value='test-session-token') as login, \
             patch('auth_ui.auth.session_principal',return_value=A), \
             patch('auth_ui.auth.sign_out') as logout:
            app=AppTest.from_file(APP).run()
            app.text_input(key='login_username').set_value('alice')
            app.text_input(key='login_password').set_value('Synthetic test password!')
            next(b for b in app.button if b.label=='Sign in').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.label=='Analyze job' for b in app.button))
            self.assertNotIn('login_password',app.session_state)
            self.assertEqual(app.session_state['_account_binding'],A.account_id)
            next(b for b in app.button if b.label=='Sign out').click().run()
            self.assertFalse(app.exception)
            logout.assert_called_once_with('test-session-token')
            self.assertNotIn('auth_token',app.session_state)
            self.assertFalse(app.text_area)

    def test_identity_switch_and_tampered_saved_workspace_never_show_other_results(self):
        with patch('auth_ui.auth.session_principal',return_value=A) as resolve:
            app=AppTest.from_file(APP)
            app.session_state['auth_token']='token-a'
            app.run()
            saved={'workspace':A.workspace_id,'origin':'live_service','job':SAMPLE_JOB,'seconds':1,
                   'result':{'analysis':copy.deepcopy(SAMPLE_ANALYSIS),'attempts':1,'error':''}}
            app.session_state['analysis_result']=saved
            app.run()
            self.assertEqual(app.title[0].value,SAMPLE_ANALYSIS['title'])
            resolve.return_value=B
            app.session_state['auth_token']='token-b'
            app.session_state['cv_private_draft']='OWNER_A_PRIVATE_MARKER'
            app.run()
            self.assertFalse(app.exception)
            self.assertNotIn('analysis_result',app.session_state)
            self.assertNotIn('cv_private_draft',app.session_state)
            self.assertEqual(app.text_area[0].value,'')
            # A stale/tampered result is also rejected with an unchanged identity.
            app.session_state['analysis_result']=saved
            app.run()
            self.assertNotIn('analysis_result',app.session_state)
            self.assertEqual(app.text_area[0].value,'')

    def test_expired_session_clears_private_state_and_requires_sign_in(self):
        with patch('auth_ui.auth.session_principal',return_value=None):
            app=AppTest.from_file(APP)
            app.session_state['auth_token']='expired-token'
            app.session_state['private_cv']='PRIVATE_MARKER'
            app.run()
            self.assertFalse(app.exception)
            self.assertNotIn('private_cv',app.session_state)
            self.assertNotIn('auth_token',app.session_state)
            self.assertFalse(app.text_area)
            self.assertTrue(any('session has ended' in x.value for x in app.info))

    def test_logout_clears_private_state_even_when_revocation_service_is_down(self):
        with patch('auth_ui.auth.session_principal',return_value=A), \
             patch('auth_ui.auth.sign_out',side_effect=OSError('unavailable')):
            app=AppTest.from_file(APP)
            app.session_state['auth_token']='token-a'
            app.run()
            app.session_state['private_cv']='PRIVATE_MARKER'
            next(b for b in app.button if b.label=='Sign out').click().run()
            self.assertFalse(app.exception)
            self.assertNotIn('private_cv',app.session_state)
            self.assertNotIn('auth_token',app.session_state)
            self.assertFalse(app.text_area)

    def test_registration_requires_confirmation_and_does_not_claim_legacy_data(self):
        with patch('auth_ui.auth.register',return_value=A) as register:
            app=AppTest.from_file(APP).run()
            next(t for t in app.text_input if t.label=='Choose a username').set_value('alice')
            next(t for t in app.text_input if t.label=='Choose a password').set_value('Synthetic password!')
            next(t for t in app.text_input if t.label=='Confirm password').set_value('different')
            next(b for b in app.button if b.label=='Create account').click().run()
            self.assertTrue(app.error)
            register.assert_not_called()
            next(t for t in app.text_input if t.label=='Choose a username').set_value('alice')
            for label in ['Choose a password','Confirm password']:
                next(t for t in app.text_input if t.label==label).set_value('Synthetic password!')
            next(b for b in app.button if b.label=='Create account').click().run()
            self.assertFalse(app.exception)
            register.assert_called_once_with('alice','Synthetic password!')
            self.assertNotIn('auth_token',app.session_state)
            self.assertTrue(any('Account created' in x.value for x in app.success))
