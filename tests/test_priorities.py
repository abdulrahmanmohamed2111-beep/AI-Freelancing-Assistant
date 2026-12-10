import copy
import json
import unittest
from unittest.mock import patch
from assistant_core.priorities import validate_priorities,suggest_priorities,attach_priority_decisions,source_catalog,source_ref,validate_scope_output
from assistant_core.matching import score_match
from assistant_core.providers import ProviderError

JOB='Build a REST API using FastAPI. SQLite experience is mandatory. Include setup documentation. Documentation is optional. AWS certification is mandatory.'
ANALYSIS={'requirements':[
    {'description':'Build a REST API using FastAPI','evidence_quote':'Build a REST API using FastAPI.','kind':'explicit'},
    {'description':'SQLite experience','evidence_quote':'SQLite experience is mandatory.','kind':'explicit'},
    {'description':'Setup documentation','evidence_quote':'Include setup documentation.','kind':'explicit'}]}


def draft():
    return {'complexity':{'level':'moderate','reason':'A database-backed API with a client gate.',
            'factors':[{'explanation':'Database storage is required.','evidence_quote':'SQLite experience is mandatory.'}],
            'unknowns':['Authentication requirements']},'requirements':[
        {'requirement_index':0,'level':'essential','basis':'inferred','reason':'The API is the central requested outcome.',
         'evidence_quote':'Build a REST API using FastAPI.','mandatory_quote':''},
        {'requirement_index':1,'level':'essential','basis':'client_stated','reason':'The client explicitly makes SQLite experience mandatory.',
         'evidence_quote':'SQLite experience is mandatory.','mandatory_quote':'SQLite experience is mandatory.'},
        {'requirement_index':2,'level':'standard','basis':'client_stated','reason':'The client marks documentation optional.',
         'evidence_quote':'Documentation is optional.','mandatory_quote':''}]}


def scope_draft():
    catalog=source_catalog(ANALYSIS,JOB)
    original=draft()
    converted=[]
    for x in original['requirements']:
        converted.append({'requirement_index':x['requirement_index'],'level':x['level'],'reason':x['reason'],
            'importance_source_ref':source_ref(x['evidence_quote']) if x['basis']=='client_stated' else None,
            'mandatory_source_ref':source_ref(x['mandatory_quote']) if x['mandatory_quote'] else None})
    return {'requirements':converted,'complexity':{
        'level':'moderate','reason':'Database API scope.',
        'factors':[{'requirement_ref':'req:1'}],
        'unknowns':['Authentication scope']}}


class PriorityTests(unittest.TestCase):
    def test_source_indices_attach_original_text_and_do_not_reject_inferred_importance(self):
        raw=scope_draft()
        catalog=source_catalog(ANALYSIS,JOB)
        raw['requirements'][0]['importance_source_ref']=source_ref(catalog[0])
        result=validate_scope_output(json.dumps(raw),ANALYSIS,JOB,catalog)
        self.assertEqual(result['requirements'][0]['basis'],'inferred')
        self.assertEqual(result['requirements'][0]['evidence_quote'],ANALYSIS['requirements'][0]['evidence_quote'])
        self.assertEqual(result['requirements'][1]['basis'],'client_stated')
        self.assertEqual(result['complexity']['factors'][0]['evidence_quote'],'SQLite experience is mandatory.')

    def test_invalid_reference_or_invented_quotation_is_never_accepted(self):
        catalog=source_catalog(ANALYSIS,JOB)
        for change in ['missing_source','invented_quote','duplicate_index']:
            raw=scope_draft()
            if change=='missing_source':raw['complexity']['factors'][0]['requirement_ref']='src:wrong-namespace'
            if change=='invented_quote':raw['complexity']['factors'][0]['evidence_quote']='Invented quote'
            if change=='duplicate_index':raw['requirements'][1]['requirement_index']=0
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate_scope_output(json.dumps(raw),ANALYSIS,JOB,catalog)

    def test_unrelated_client_priority_does_not_become_priority_for_another_requirement(self):
        catalog=source_catalog(ANALYSIS,JOB)
        raw=scope_draft()
        raw['requirements'][0]['importance_source_ref']=source_ref('AWS certification is mandatory.')
        result=validate_scope_output(json.dumps(raw),ANALYSIS,JOB,catalog)
        self.assertEqual(result['requirements'][0]['basis'],'inferred')

    @patch('assistant_core.providers.httpx.post')
    def test_scope_assessment_uses_supported_strict_api_schema(self,post):
        import httpx
        from assistant_core.providers import generate,Settings
        from assistant_core.priorities import ScopeAssessmentDraft
        post.return_value=httpx.Response(200,request=httpx.Request('POST','https://example.com'),
            json={'choices':[{'message':{'content':'{}'}}]})
        generate(Settings('compatible_api','https://api.groq.com/openai/v1','openai/gpt-oss-20b','test-key'),
                 'synthetic',output_schema=ScopeAssessmentDraft.model_json_schema())
        body=post.call_args.kwargs['json']
        self.assertEqual(body['response_format']['json_schema']['name'],'ScopeAssessmentDraft')

    def test_quote_decoration_is_removed_only_when_unchanged_interior_is_traceable(self):
        raw=draft()
        raw['requirements'][0]['evidence_quote']='"Build a REST API using FastAPI."'
        result=validate_priorities(json.dumps(raw),ANALYSIS,JOB)
        self.assertEqual(result['requirements'][0]['evidence_quote'],'Build a REST API using FastAPI.')
        raw['requirements'][0]['evidence_quote']='"Build a production API using FastAPI."'
        with self.assertRaises(ValueError):
            validate_priorities(json.dumps(raw),ANALYSIS,JOB)

    def test_quotes_indices_and_gate_scope_are_checked(self):
        good=draft()
        self.assertEqual(validate_priorities(json.dumps(good),ANALYSIS,JOB)['status'],'ready')
        for mutate in ['duplicate','fabricated','invented_basis','unrelated_gate','optional_gate']:
            bad=copy.deepcopy(good)
            if mutate=='duplicate':bad['requirements'][1]['requirement_index']=0
            if mutate=='fabricated':bad['requirements'][0]['evidence_quote']='The API is critical.'
            if mutate=='invented_basis':bad['requirements'][0]['basis']='client_stated'
            if mutate=='unrelated_gate':bad['requirements'][1]['mandatory_quote']='AWS certification is mandatory.'
            if mutate=='optional_gate':bad['requirements'][2]['mandatory_quote']='Documentation is optional.'
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):
                validate_priorities(json.dumps(bad),ANALYSIS,JOB)

    def test_negative_or_alternative_gate_is_never_accepted(self):
        for quote in ['SQLite is not mandatory.','Must have SQLite or PostgreSQL experience.']:
            bad=draft()
            bad['requirements'][1]['mandatory_quote']=quote
            with self.assertRaises(ValueError):
                validate_priorities(json.dumps(bad),ANALYSIS,JOB+' '+quote)

    @patch('assistant_core.providers.generate')
    def test_invalid_suggestion_is_corrected_once(self,generate):
        generate.side_effect=['{}',json.dumps(scope_draft())]
        result=suggest_priorities(None,ANALYSIS,JOB)
        self.assertEqual(result['status'],'ready')
        self.assertEqual(generate.call_count,2)
        self.assertEqual(json.loads(generate.call_args.args[2])['previous_output'],'{}')

    @patch('assistant_core.providers.generate')
    def test_failure_is_explicit_without_fabricated_suggestions(self,generate):
        for failure in [ProviderError('unavailable'),'{}']:
            generate.reset_mock()
            generate.side_effect=failure if isinstance(failure,Exception) else None
            generate.return_value=failure
            result=suggest_priorities(None,ANALYSIS,JOB)
            self.assertEqual(result['status'],'unavailable')
            self.assertEqual(result['requirements'],[])
            self.assertLessEqual(generate.call_count,2)

    def test_changed_weights_do_not_rewrite_evidence_and_gate_survives_lower_weight(self):
        analysis={**ANALYSIS,'priority_review':validate_priorities(json.dumps(draft()),ANALYSIS,JOB)}
        assessment={'requirements':[{'requirement_index':0,'status':'supported'},
                                    {'requirement_index':1,'status':'missing'},
                                    {'requirement_index':2,'status':'supported'}]}
        before=copy.deepcopy(assessment)
        default=score_match(assessment,{0:1,1:1,2:1})
        selected={0:3,1:1,2:1}
        result=attach_priority_decisions(score_match(assessment,selected),analysis,selected)
        self.assertNotEqual(result['score'],default['score'])
        self.assertEqual(result['requirements'],before['requirements'])
        self.assertEqual(result['mandatory_unverified'],[1])
        self.assertEqual(result['essential_unverified'],[])
        self.assertFalse(result['priority_review']['decisions'][1]['user_changed'])
        self.assertEqual(result['priority_review']['decisions'][1]['selection_mode'],'automatic')
        self.assertEqual(result['priority_review']['decisions'][1]['suggestion']['level'],'essential')
        self.assertEqual(assessment,before)

    def test_legacy_analysis_does_not_acquire_invented_suggestions_or_gates(self):
        result=attach_priority_decisions({'requirements':[{'requirement_index':0,'status':'missing'}]},ANALYSIS,{0:1})
        self.assertEqual(result['mandatory_unverified'],[])
        self.assertIsNone(result['priority_review']['decisions'][0]['suggestion'])

    def test_complexity_needs_traceable_factors_and_has_no_profile_inputs(self):
        bad=draft()
        bad['complexity']['factors'][0]['evidence_quote']='Deploy to a Kubernetes cluster.'
        with self.assertRaises(ValueError):
            validate_priorities(json.dumps(bad),ANALYSIS,JOB)
        good=validate_priorities(json.dumps(draft()),ANALYSIS,JOB)
        self.assertEqual(good['complexity']['level'],'moderate')
