import copy
import json
import unittest
from unittest.mock import patch

import httpx

from assistant_core.providers import ProviderError, Settings, generate
from assistant_core.sample import SAMPLE_ANALYSIS, SAMPLE_JOB
from assistant_core.workflow import build_graph


class WorkflowTests(unittest.TestCase):
    def test_explicit_scope_exclusion_is_preserved_and_excluded_from_matching_capabilities(self):
        from assistant_core.schemas import capability_requirements
        job='Create endpoints to add and list products. Deployment is not included.'
        response={'title':'Product API','summary':'Add and list products; deployment excluded.',
            'requirements':[
                {'description':'Add products','kind':'explicit','category':'capability',
                 'evidence_quote':'Create endpoints to add and list products.'},
                {'description':'List products','kind':'explicit','category':'capability',
                 'evidence_quote':'Create endpoints to add and list products.'},
                {'description':'Deployment is excluded','kind':'explicit','category':'constraint',
                 'evidence_quote':'Deployment is not included.'}],
            'tasks':['Implement add-product endpoint','Implement list-products endpoint'],
            'missing_information':[],'budget':None,'deadline':None}
        result=build_graph(lambda *_:json.dumps(response)).invoke({'job_text':job})
        self.assertFalse(result['error'])
        capabilities=capability_requirements(result['analysis'])
        self.assertEqual([r['description'] for r in capabilities],['Create an endpoint to add products','Create an endpoint to list products'])
        self.assertEqual(result['analysis']['requirements'][2]['evidence_quote'],'Deployment is not included.')

    @patch("assistant_core.providers.httpx.post")
    def test_groq_analysis_uses_strict_schema_without_mutating_original(self,post):
        from assistant_core.schemas import JobAnalysis
        schema=JobAnalysis.model_json_schema()
        original=copy.deepcopy(schema)
        post.return_value=httpx.Response(200,request=httpx.Request('POST','https://api.groq.com'),
                                       json={'choices':[{'message':{'content':json.dumps(SAMPLE_ANALYSIS)}}]})
        generate(Settings('compatible_api','https://api.groq.com/openai/v1','openai/gpt-oss-20b','secret'),
                 SAMPLE_JOB,output_schema=schema)
        fmt=post.call_args.kwargs['json']['response_format']
        self.assertEqual(fmt['type'],'json_schema')
        self.assertTrue(fmt['json_schema']['strict'])
        requirement=fmt['json_schema']['schema']['$defs']['Requirement']
        self.assertIn('category',requirement['required'])
        self.assertFalse(requirement['additionalProperties'])
        self.assertEqual(schema,original)

    @patch("assistant_core.providers.httpx.post")
    def test_other_compatible_provider_keeps_json_object_mode(self,post):
        post.return_value=httpx.Response(200,request=httpx.Request('POST','https://example.com'),
                                       json={'choices':[{'message':{'content':'{}'}}]})
        generate(Settings('compatible_api','https://example.com/v1','openai/gpt-oss-20b','secret'),SAMPLE_JOB)
        self.assertEqual(post.call_args.kwargs['json']['response_format'],{'type':'json_object'})

    @patch("assistant_core.providers.httpx.post")
    def test_400_json_failure_classified_without_leaking_response(self, post):
        from assistant_core.providers import ModelOutputError
        post.return_value = httpx.Response(400, request=httpx.Request("POST", "https://example.com"),
            json={"error": {"code": "json_validate_failed", "message": "private CV text", "failed_generation": "private"}})
        with self.assertRaises(ModelOutputError) as caught:
            generate(Settings("compatible_api", "https://example.com/v1", "model", "secret"), SAMPLE_JOB)
        self.assertNotIn("private", str(caught.exception))

    def test_sample_succeeds(self):
        result = build_graph(lambda *_: json.dumps(SAMPLE_ANALYSIS)).invoke({"job_text": SAMPLE_JOB})
        self.assertEqual(result["analysis"]["budget"], "$500")
        self.assertEqual(result["attempts"], 1)

    def test_retries_invalid_json_once(self):
        answers = iter(["not json", json.dumps(SAMPLE_ANALYSIS)])
        result = build_graph(lambda *_: next(answers)).invoke({"job_text": SAMPLE_JOB})
        self.assertEqual(result["attempts"], 2)
        self.assertFalse(result["error"])

    def test_fabricated_quote_is_rejected_and_retry_is_bounded(self):
        bad = copy.deepcopy(SAMPLE_ANALYSIS)
        bad["requirements"][0]["evidence_quote"] = "Ten years of experience required"
        result = build_graph(lambda *_: json.dumps(bad)).invoke({"job_text": SAMPLE_JOB})
        self.assertEqual(result["attempts"], 2)
        self.assertTrue(result["error"])
        self.assertEqual(result["analysis"], {})

    def test_invalid_input_never_calls_model(self):
        def forbidden(*_):
            self.fail("Model must not run on invalid input")
        for job in ["", " " * 40, "x" * 20001]:
            with self.assertRaises(ValueError):
                build_graph(forbidden).invoke({"job_text": job})

    @patch("assistant_core.providers.httpx.post")
    def test_ollama_schema_and_response(self, post):
        post.return_value = httpx.Response(200, request=httpx.Request("POST", "http://localhost"),
                                         json={"message": {"content": json.dumps(SAMPLE_ANALYSIS)}})
        output = generate(Settings("ollama", "http://localhost:11434", "test-model", "remote-secret"), SAMPLE_JOB)
        self.assertEqual(json.loads(output), SAMPLE_ANALYSIS)
        self.assertIn("properties", post.call_args.kwargs["json"]["format"])
        schema=post.call_args.kwargs['json']['format']
        self.assertIn('category',schema['$defs']['GeneratedRequirement']['required'])
        self.assertFalse(schema['$defs']['GeneratedRequirement']['additionalProperties'])
        self.assertFalse(post.call_args.kwargs["json"]["think"])
        self.assertEqual(post.call_args.kwargs["json"]["options"]["num_ctx"],8192)
        self.assertEqual(post.call_args.kwargs["json"]["options"]["num_predict"],4096)
        self.assertNotIn("Authorization",post.call_args.kwargs["headers"])

    @patch("assistant_core.providers.httpx.post")
    def test_api_response(self, post):
        post.return_value = httpx.Response(200, request=httpx.Request("POST", "https://example.com"),
                                         json={"choices": [{"message": {"content": "{}"}}]})
        self.assertEqual(generate(Settings("compatible_api", "https://example.com/v1", "model", "secret"), SAMPLE_JOB), "{}")
        self.assertEqual(post.call_args.args[0], "https://example.com/v1/chat/completions")

    @patch('assistant_core.providers.httpx.post')
    def test_local_review_and_estimate_have_bounded_context_headroom(self, post):
        post.return_value=httpx.Response(200,request=httpx.Request('POST','http://localhost'),json={'message':{'content':'{}'}})
        for title, output_limit in [('GroundedAssessment',4096),('TransferReview',4096),('EstimatePlan',8192)]:
            generate(Settings('ollama','http://127.0.0.1:11434','local'), 'source',
                     output_schema={'title':title,'type':'object','properties':{}})
            options=post.call_args.kwargs['json']['options']
            self.assertEqual(options['num_ctx'],16384)
            self.assertEqual(options['num_predict'],output_limit)

    @patch('assistant_core.providers.httpx.post')
    def test_native_api_matching_keeps_schema_without_duplicating_it_in_prompt(self, post):
        from assistant_core.matching import MatchDraft
        post.return_value=httpx.Response(200,request=httpx.Request('POST','https://api.groq.com'),json={'choices':[{'message':{'content':'{}'}}]})
        generate(Settings('compatible_api','https://api.groq.com/openai/v1','openai/gpt-oss-20b','secret'),
            'source',output_schema=MatchDraft.model_json_schema(),system_prompt='Evidence rules')
        body=post.call_args.kwargs['json']
        self.assertEqual(body['response_format']['type'],'json_schema')
        self.assertEqual(body['messages'][0]['content'],'Evidence rules')

    @patch('assistant_core.providers.httpx.post')
    def test_groq_matching_union_has_one_discriminator_and_keeps_evidence_constraints(self,post):
        from assistant_core.matching import MatchDraft,GroundedAssessment,TransferReview
        from assistant_core.citations import generation_request
        post.return_value=httpx.Response(200,request=httpx.Request('POST','https://api.groq.com'),json={'choices':[{'message':{'content':'{}'}}]})
        retrieval=[{'requirement_index':2,'candidates':[{'chunk_id':'s','content':'Wrote SQL queries.'}]}]
        for model,name,discriminator in [(MatchDraft,'RequirementMatch','status'),
                (GroundedAssessment,'RequirementMatch','status'),(TransferReview,'TransferDecision','relation')]:
            _,schema,_=generation_request('{}',model.model_json_schema(),retrieval)
            original=json.loads(json.dumps(schema))
            generate(Settings('compatible_api','https://api.groq.com/openai/v1','openai/gpt-oss-20b','secret'),
                '{}',output_schema=schema,system_prompt='Evidence rules')
            sent=post.call_args.kwargs['json']['response_format']['json_schema']['schema']
            for branch in sent['$defs'][name]['anyOf']:
                props=branch['properties']
                self.assertEqual([k for k,v in props.items() if 'enum' in v],[discriminator])
                positive=props[discriminator]['enum'][0] not in {'missing','none'}
                self.assertEqual(props['evidence']['minItems' if positive else 'maxItems'],1 if positive else 0)
            self.assertEqual(schema,original)

    @patch("assistant_core.providers.httpx.post")
    def test_missing_key_never_sends_request(self, post):
        with self.assertRaisesRegex(ProviderError, "API key"):
            generate(Settings("compatible_api", "https://api.groq.com/openai/v1", "model"), SAMPLE_JOB)
        post.assert_not_called()

    @patch("assistant_core.providers.httpx.post")
    def test_quota_error_is_actionable_and_redacted(self, post):
        post.return_value = httpx.Response(429, request=httpx.Request("POST", "https://example.com"),
                                         text="sensitive provider response")
        with self.assertRaisesRegex(ProviderError, "usage limit") as caught:
            generate(Settings("compatible_api", "https://example.com/v1", "model", "secret"), SAMPLE_JOB)
        self.assertNotIn("sensitive", str(caught.exception))

    @patch("assistant_core.providers.httpx.post")
    def test_timeout_is_safe(self, post):
        post.side_effect = httpx.TimeoutException("sensitive detail")
        with self.assertRaisesRegex(ProviderError, "timed out"):
            generate(Settings("ollama", "http://localhost:11434", "test"), SAMPLE_JOB)


if __name__ == "__main__":
    unittest.main()
