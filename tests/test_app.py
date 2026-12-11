import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from assistant_core.providers import Settings, ProviderError, RateLimitError, _primary_cooldowns
from assistant_core.sample import SAMPLE_ANALYSIS,SAMPLE_JOB
from assistant_core.access import Principal

APP=str(Path(__file__).resolve().parents[1]/'app.py')


class AppTests(unittest.TestCase):
    def setUp(self):
        _primary_cooldowns.clear()
        login=patch('auth_ui.require_login',return_value=Principal('test-owner','tester','personal'))
        login.start()
        self.addCleanup(login.stop)
        priorities=patch('assistant_core.priorities.suggest_priorities',return_value={
            'version':'test','status':'unavailable','requirements':[]})
        priorities.start()
        self.addCleanup(priorities.stop)

    def settings(self):
        return Settings('compatible_api','https://example.com/v1','api-test','remote-test-secret',
                        Settings('ollama','http://127.0.0.1:11434','local-test'))

    def test_real_analysis_is_default_and_model_controls_are_absent(self):
        app=AppTest.from_file(APP).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.text_area[0].label,'Job description')
        self.assertEqual(app.text_area[0].value,'')
        self.assertEqual(len(app.radio),0)
        self.assertNotIn('Model connection',[x.label for x in app.selectbox])
        self.assertFalse(any('Active model:' in str(c.value) for c in app.caption))
        with patch('assistant_core.providers.generate') as gen:
            next(b for b in app.button if b.label=='Analyze job').click().run()
            self.assertTrue(app.error)
            gen.assert_not_called()

    def test_analysis_and_matching_share_the_automatic_service_configuration(self):
        from assistant_core.profile import Profile
        import profile_page,rag_ui,estimate_ui
        config=self.settings()
        with patch('cv_page.model_settings',return_value=config), \
             patch('assistant_core.providers.generate',return_value=json.dumps(SAMPLE_ANALYSIS)) as gen, \
             patch('assistant_core.profile.load_profile',return_value=(Profile(),1)), \
             patch('rag_ui.load_profile',return_value=(Profile(),1)), \
             patch('estimate_ui.load_profile',return_value=(Profile(),1)), \
             patch('assistant_core.rag.retrieve',return_value=[]), \
             patch('assistant_core.matching.match_requirements',return_value={'score':0,'rubric':'Test','requirements':[]}) as match, \
             patch('assistant_core.runs.persist_match',return_value='test-run-id'):
            app=AppTest.from_file(APP).run()
            app.text_area[0].set_value(SAMPLE_JOB)
            next(b for b in app.button if b.label=='Analyze job').click().run()
            match.assert_not_called()
            next(b for b in app.button if b.label=='Check my fit').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(m.label=='Evidence coverage' for m in app.metric))
            self.assertIs(gen.call_args.args[0],config)
            self.assertIs(match.call_args.args[0],config)

    def test_api_failure_falls_back_without_showing_provider_details(self):
        with patch('cv_page.model_settings',return_value=self.settings()), \
             patch('assistant_core.providers._generate_once',side_effect=[RateLimitError('tokens_per_day',600),json.dumps(SAMPLE_ANALYSIS)]) as call:
            app=AppTest.from_file(APP).run()
            app.text_area[0].set_value(SAMPLE_JOB)
            next(b for b in app.button if b.label=='Analyze job').click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertEqual(call.call_count,2)
            self.assertEqual(call.call_args_list[0].args[0].provider,'compatible_api')
            self.assertEqual(call.call_args_list[1].args[0].provider,'ollama')
            self.assertEqual(app.metric[0].value,'$500')

    def test_both_services_failing_shows_only_a_generic_message(self):
        with patch('cv_page.model_settings',return_value=self.settings()), \
             patch('assistant_core.providers._generate_once',side_effect=[ProviderError('Groq private remote-test-secret'),ProviderError('Ollama localhost failure')]) as call:
            app=AppTest.from_file(APP).run()
            app.text_area[0].set_value(SAMPLE_JOB)
            next(b for b in app.button if b.label=='Analyze job').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(call.call_count,2)
            text=' '.join(str(e.value) for e in app.error)
            self.assertIn('Please try again in a few minutes',text)
            for value in ['Groq','Ollama','localhost','remote-test-secret']:
                self.assertNotIn(value,text)
            self.assertEqual(len(app.metric),0)

    def test_profile_editor_uses_personal_data_and_does_not_expose_demo_choices(self):
        from assistant_core.profile import demo_profile,load_profile,save_profile
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'FREELANCE_DATA_DIR':folder}):
            save_profile('demo',demo_profile(),0)
            app=AppTest.from_file(APP).run()
            next(b for b in app.button if b.label=='My profile').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.radio),0)
            self.assertFalse(app.tabs)
            self.assertFalse(any(t.label=='Display name' for t in app.text_input))
            next(b for b in app.button if b.label=='Update profile').click().run()
            self.assertEqual(app.metric[1].value,'0')
            next(t for t in app.text_input if t.label=='Display name').set_value('Real user')
            next(b for b in app.button if b.label=='Save profile').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(load_profile('personal')[0].display_name,'Real user')
            self.assertEqual(load_profile('demo')[0].display_name,demo_profile().display_name)
            next(b for b in app.button if b.label=='Back to profile').click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.tabs)
            self.assertTrue(any(x.value=='Real user' for x in app.markdown))
