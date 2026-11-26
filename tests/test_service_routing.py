import unittest
from unittest.mock import patch
import httpx

from assistant_core.providers import (Settings,ProviderError,ModelOutputError,RateLimitError,
    ServiceUnavailableError,automatic_settings,generate,_primary_cooldowns)


class ServiceRoutingTests(unittest.TestCase):
    def setUp(self):
        _primary_cooldowns.clear()
        self.local=Settings('ollama','http://127.0.0.1:11434','local-test')
        self.primary=Settings('compatible_api','https://api.example.com/v1','api-test','secret',self.local)

    @patch('assistant_core.providers._generate_once',return_value='api output')
    def test_primary_success_never_calls_local(self,call):
        self.assertEqual(generate(self.primary,'job'),'api output')
        call.assert_called_once()
        self.assertIs(call.call_args.args[0],self.primary)

    @patch('assistant_core.providers._generate_once')
    def test_quota_fallback_cooldown_and_primary_recovery(self,call):
        clock=[100.0]
        call.side_effect=[RateLimitError('tokens_per_day',600),'local one','local two','api recovered']
        with patch('assistant_core.providers.time.monotonic',side_effect=lambda:clock[0]):
            self.assertEqual(generate(self.primary,'job'),'local one')
            self.assertEqual(generate(self.primary,'next stage'),'local two')
            clock[0]=701
            self.assertEqual(generate(self.primary,'later request'),'api recovered')
        self.assertEqual([c.args[0].provider for c in call.call_args_list],
                         ['compatible_api','ollama','ollama','compatible_api'])
        self.assertFalse(_primary_cooldowns)

    @patch('assistant_core.providers._generate_once')
    def test_timeout_or_generation_failure_has_one_local_fallback(self,call):
        for failure in [ProviderError('timeout'),ModelOutputError('JSON rejected')]:
            _primary_cooldowns.clear(); call.reset_mock()
            call.side_effect=[failure,'local result']
            self.assertEqual(generate(self.primary,'job'),'local result')
            self.assertEqual(call.call_count,2)

    @patch('assistant_core.providers._generate_once')
    def test_both_failures_are_redacted_and_never_trigger_a_third_route(self,call):
        call.side_effect=[ProviderError('remote secret'),ProviderError('local private details')]
        with self.assertRaises(ServiceUnavailableError) as caught:
            generate(self.primary,'private CV')
        self.assertEqual(call.call_count,2)
        self.assertIn('few minutes',str(caught.exception))
        for word in ['secret','private','compatible_api','ollama']:
            self.assertNotIn(word,str(caught.exception))

    @patch('assistant_core.providers.httpx.post')
    def test_remote_key_is_not_sent_to_local_fallback(self,post):
        post.side_effect=[httpx.Response(401,request=httpx.Request('POST','https://api.example.com')),
                          httpx.Response(200,request=httpx.Request('POST','http://127.0.0.1:11434'),
                                         json={'message':{'content':'{}'}})]
        self.assertEqual(generate(self.primary,'job'),'{}')
        self.assertIn('Authorization',post.call_args_list[0].kwargs['headers'])
        self.assertNotIn('Authorization',post.call_args_list[1].kwargs['headers'])

    def test_legacy_local_shell_does_not_replace_primary_api_configuration(self):
        env={'LLM_PROVIDER':'ollama','LLM_BASE_URL':'http://127.0.0.1:11434','LLM_MODEL':'local-test'}
        secrets={'LLM_PROVIDER':'compatible_api','LLM_BASE_URL':'https://api.groq.com/openai/v1',
                 'LLM_MODEL':'api-test','LLM_API_KEY':'secret'}
        config=automatic_settings(env,secrets)
        self.assertEqual(config.provider,'compatible_api')
        self.assertEqual(config.model,'api-test')
        self.assertEqual(config.fallback.provider,'ollama')
        self.assertEqual(config.fallback.model,'local-test')
        self.assertEqual(config.fallback.api_key,'')

    def test_owner_overrides_are_supported_without_ui_state(self):
        config=automatic_settings({'API_MODEL':'owner-api','OLLAMA_MODEL':'owner-local','API_KEY':'owner-key'}, {})
        self.assertEqual(config.model,'owner-api')
        self.assertEqual(config.fallback.model,'owner-local')
        self.assertEqual(config.api_key,'owner-key')

    @patch('assistant_core.providers.httpx.post')
    def test_missing_primary_credentials_can_still_use_local(self,post):
        post.return_value=httpx.Response(200,request=httpx.Request('POST','http://127.0.0.1:11434'),
                                        json={'message':{'content':'local'}})
        config=automatic_settings({}, {})
        self.assertEqual(generate(config,'job'),'local')
        post.assert_called_once()
        self.assertIn('/api/chat',post.call_args.args[0])
