import copy
import json
import unittest
from unittest.mock import patch
from assistant_core.matching import match_requirements, validate_match
from assistant_core.providers import Settings


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.settings=Settings('compatible_api','https://example.com','test','secret')
        self.retrieval=[{'requirement_index':0,'requirement':'Parse HTML',
                         'candidates':[{'chunk_id':'a','content':'Deployed prediction service using FastAPI.',
                                        'metadata':{'title':'CV'}}]}]
        self.unsupported={'requirements':[{'requirement_index':0,'status':'partial',
            'explanation':'Shows HTML extraction.','covered_parts':['Parse HTML'],
            'gaps':['HTML categorization unproven.'],
            'evidence':[{'chunk_id':'a','quote':'Deployed prediction service using FastAPI.'}]}]}
        self.missing={'requirements':[{'requirement_index':0,'status':'missing',
            'explanation':'API deployment does not establish HTML parsing.',
            'covered_parts':[],'gaps':['HTML parsing not evidenced.'],'evidence':[]}]}

    @patch('assistant_core.matching.generate')
    def test_review_corrects_real_quote_with_false_claim_before_scoring(self,generate):
        generate.side_effect=list(map(json.dumps,[self.unsupported,self.missing]))
        result=match_requirements(self.settings,{},self.retrieval)
        self.assertEqual(result['score'],0)
        self.assertEqual(result['grounding_review']['requirements'][0],
                         {'requirement_index':0,'draft_status':'partial','reviewed_status':'missing'})

    @patch('assistant_core.matching.generate')
    def test_review_cannot_introduce_untraceable_quotes(self,generate):
        fabricated=copy.deepcopy(self.unsupported)
        fabricated['requirements'][0]['evidence'][0]['quote']='Built an HTML parser'
        generate.side_effect=list(map(json.dumps,[self.unsupported,fabricated,fabricated]))
        with self.assertRaisesRegex(ValueError,'No fit score was accepted'):
            match_requirements(self.settings,{},self.retrieval)
        self.assertEqual(generate.call_count,3)

    @patch('assistant_core.matching.generate')
    def test_incomplete_review_never_returns_a_score(self,generate):
        generate.side_effect=list(map(json.dumps,[self.missing,{'requirements':[]},{'requirements':[]}]))
        with self.assertRaises(ValueError):
            match_requirements(self.settings,{},self.retrieval)

    @patch('assistant_core.matching.generate')
    def test_missing_is_reviewed_with_all_allowed_source_context(self,generate):
        generate.side_effect=[json.dumps(self.missing)]*2
        result=match_requirements(self.settings,{},self.retrieval)
        self.assertEqual(result['score'],0)
        payload=json.loads(generate.call_args_list[1].args[1])
        self.assertTrue(payload['source_chunks'])
        self.assertEqual(payload['assessments'][0]['assessment']['evidence'],[])

    def test_partial_without_demonstrated_parts_is_rejected(self):
        raw=copy.deepcopy(self.unsupported)
        raw['requirements'][0]['covered_parts']=[]
        with self.assertRaises(ValueError):
            validate_match(json.dumps(raw),self.retrieval)

    def test_supported_with_gaps_and_missing_with_coverage_rejected(self):
        for status in ['supported','missing']:
            raw=copy.deepcopy(self.unsupported)
            raw['requirements'][0]['status']=status
            with self.subTest(status=status), self.assertRaises(ValueError):
                validate_match(json.dumps(raw),self.retrieval)

    @patch('assistant_core.matching.generate')
    def test_review_can_confirm_a_specific_partial_component(self,generate):
        self.retrieval[0]['requirement']='Deploy an API and write automated tests'
        raw=copy.deepcopy(self.unsupported)
        raw['requirements'][0].update(explanation='API deployment is evidenced; tests are not.',
            covered_parts=['Deploy an API'],gaps=['No automated tests are demonstrated.'])
        generate.side_effect=[json.dumps(raw)]*2
        self.assertEqual(match_requirements(self.settings,{},self.retrieval)['score'],50)

    @patch('assistant_core.matching.generate')
    def test_review_sees_negation_in_full_source(self,generate):
        self.retrieval[0]['candidates'][0]['content']='Never deployed prediction service using FastAPI.'
        raw=copy.deepcopy(self.unsupported)
        raw['requirements'][0]['evidence'][0]['quote']='deployed prediction service using FastAPI.'
        generate.side_effect=list(map(json.dumps,[raw,self.missing]))
        match_requirements(self.settings,{},self.retrieval)
        payload=json.loads(generate.call_args_list[1].args[1])
        self.assertTrue(payload['source_chunks'][0]['excerpts'][0]['text'].startswith('Never'))

    @patch('assistant_core.matching.generate')
    def test_review_recovers_overlooked_direct_evidence_with_valid_citation(self,generate):
        self.retrieval[0]['requirement']='Deploy a FastAPI service'
        positive=copy.deepcopy(self.unsupported)
        positive['requirements'][0].update(status='supported',explanation='Deployed a FastAPI service.',
                                           covered_parts=['FastAPI deployment'],gaps=[])
        generate.side_effect=list(map(json.dumps,[self.missing,positive]))
        result=match_requirements(self.settings,{},self.retrieval)
        self.assertEqual(result['score'],100)
        self.assertEqual(result['grounding_review']['requirements'][0]['draft_status'],'missing')

    @patch('assistant_core.matching.generate')
    def test_original_job_quote_reaches_both_matching_passes_without_constraints(self,generate):
        analysis={'requirements':[
            {'kind':'explicit','category':'constraint','description':'Deadline','evidence_quote':'two weeks'},
            {'kind':'explicit','category':'capability','description':'Parse HTML','evidence_quote':'HTML parsing required.'}]}
        generate.side_effect=[json.dumps(self.missing)]*2
        result=match_requirements(self.settings,analysis,self.retrieval)
        first=json.loads(generate.call_args_list[0].args[1])['requirements'][0]
        second=json.loads(generate.call_args_list[1].args[1])['assessments'][0]
        self.assertEqual(first['source_requirement_quote'],'HTML parsing required.')
        self.assertEqual(second['source_requirement_quote'],'HTML parsing required.')
        self.assertEqual(result['grounding_review']['rubric_version'],'matching-2026-12-10.4')
        self.assertEqual(len(result['grounding_review']['prompt_sha256']),64)

    def test_job_quote_cannot_be_used_as_freelancer_experience(self):
        raw=copy.deepcopy(self.unsupported)
        raw['requirements'][0]['evidence'][0]['quote']='Create endpoints to add and list products.'
        with self.assertRaisesRegex(ValueError,'never source_requirement_quote'):
            validate_match(json.dumps(raw), self.retrieval)
