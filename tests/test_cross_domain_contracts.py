import copy
import json
import unittest
from unittest.mock import patch

from assistant_core.citations import catalog, generation_request, resolve
from assistant_core.matching import MatchDraft, TransferReview, validate_match, match_requirements
from assistant_core.sample import SAMPLE_ANALYSIS, SAMPLE_JOB
from assistant_core.schemas import JobAnalysis, validate_analysis, capability_requirements
from assistant_core.analysis_sources import prepare as prepare_analysis, resolve as resolve_analysis
from assistant_core.providers import ModelOutputError
from assistant_core.workflow import build_graph


class ScopeContractTests(unittest.TestCase):
    def test_invalid_generated_source_reference_has_one_bounded_repair(self):
        generate=unittest.mock.Mock(side_effect=[ModelOutputError('Invalid source index'),json.dumps(SAMPLE_ANALYSIS)])
        result=build_graph(generate).invoke({'job_text':SAMPLE_JOB})
        self.assertFalse(result['error'])
        self.assertEqual(result['attempts'],2)

    def test_job_references_resolve_original_mixed_clauses_and_reject_unknown_indices(self):
        job='Write an English report; publishing is not required.'
        payload, schema, sources=prepare_analysis(job,JobAnalysis.model_json_schema())
        self.assertNotIn('priority_review',schema['properties'])
        self.assertNotIn('PriorityResult',schema['$defs'])
        self.assertNotIn('evidence_quote',schema['$defs']['Requirement']['properties'])
        raw={'requirements':[{'source_index':0,'assessment_role':'work'}],'deliverables':[{'source_index':1}]}
        result=json.loads(resolve_analysis(json.dumps(raw),sources))
        self.assertEqual(result['requirements'][0]['evidence_quote'],'Write an English report;')
        self.assertEqual(result['deliverables'][0]['evidence_quote'],'publishing is not required.')
        for index in [True,-1,100,'0']:
            with self.subTest(index=index),self.assertRaises(ValueError):
                resolve_analysis(json.dumps({'requirements':[{'source_index':index,'assessment_role':'work'}]}),sources)

    def test_new_analysis_cannot_default_an_omitted_category_but_legacy_can_be_read(self):
        raw = copy.deepcopy(SAMPLE_ANALYSIS)
        raw['requirements'][0].pop('category')
        JobAnalysis.model_validate(raw)
        with self.assertRaises(ValueError):
            validate_analysis(json.dumps(raw), SAMPLE_JOB)

    def test_exclusion_lists_are_not_experience_requirements(self):
        for text in ['Backend implementation is excluded.',
                     'Fine-tuning and paid APIs are out of scope.',
                     'Publishing, SEO audits and image work are not required.']:
            raw = copy.deepcopy(SAMPLE_ANALYSIS)
            raw.update(requirements=[dict(description=text, evidence_quote=text,
                                         kind='explicit', category='constraint' if ',' in text else 'capability')], deliverables=[])
            result = validate_analysis(json.dumps(raw), text).model_dump()
            self.assertEqual(capability_requirements(result), [])
            self.assertTrue(all(r['category'] == 'constraint' for r in result['requirements']))

    def test_omitted_negative_clause_is_preserved_without_swallowing_positive_clause(self):
        job = 'Deployment is not required; use existing templates.'
        raw = copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[dict(description='Use existing templates',
            evidence_quote='use existing templates.', kind='explicit', category='capability')], deliverables=[])
        result = validate_analysis(json.dumps(raw), job).model_dump()
        self.assertEqual(len(capability_requirements(result)), 1)
        constraints = [r for r in result['requirements'] if r['category'] == 'constraint']
        self.assertEqual(constraints[0]['evidence_quote'], 'Deployment is not required;')

    def test_conditional_negative_is_not_silently_removed(self):
        text = 'Do not publish until the client approves, but prepare a preview.'
        raw = copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[dict(description=text, evidence_quote=text,
            kind='explicit', category='capability')], deliverables=[])
        self.assertEqual(len(capability_requirements(validate_analysis(json.dumps(raw), text).model_dump())), 1)

    def test_negative_acceptance_criteria_remain_capabilities(self):
        for text in ['Do not accept duplicate record IDs.', 'No broken links are allowed.',
                     'Do not submit forms with invalid email addresses.',
                     'Write tests, deployment is excluded.']:
            raw=copy.deepcopy(SAMPLE_ANALYSIS)
            raw.update(requirements=[dict(description=text,evidence_quote=text,
                kind='explicit',category='capability')],deliverables=[])
            self.assertEqual(len(capability_requirements(validate_analysis(json.dumps(raw),text).model_dump())),1)


class SelectedCitationTests(unittest.TestCase):
    def setUp(self):
        self.retrieval = [dict(requirement_index=0, requirement='Flask', candidates=[
            dict(chunk_id='a', content='Never used Flask in production. Completed a Flask course.', metadata={'title':'CV'})]),
            dict(requirement_index=1, requirement='Excel', candidates=[
            dict(chunk_id='b', content='Built Excel pivot tables.', metadata={'title':'CV'})])]

    def test_selection_returns_exact_original_text_including_negation(self):
        request, schema, sources = generation_request(json.dumps({'source_chunks': self.retrieval[0]['candidates']}), MatchDraft.model_json_schema(), self.retrieval)
        chunk = json.loads(request)['source_chunks'][0]
        self.assertTrue(chunk['excerpts'][0]['text'].startswith('Never'))
        evidence = json.loads(resolve(json.dumps({'requirements':[{'evidence':[{'excerpt_id': chunk['excerpts'][0]['excerpt_id']}]}]}), sources))['requirements'][0]['evidence'][0]
        self.assertIn(evidence['quote'], self.retrieval[0]['candidates'][0]['content'])
        self.assertEqual(evidence['chunk_id'], 'a')
        self.assertEqual(schema['$defs']['Evidence']['required'], ['excerpt_id'])

    def test_transfer_catalog_is_shared_without_dropping_requirement_allow_lists(self):
        chunk=self.retrieval[0]['candidates'][0]
        payload={'unverified_requirements':[{'requirement_index':i,
            'allowed_chunk_ids':['a'],'source_chunks':[chunk]} for i in range(12)]}
        request,_,_=generation_request(json.dumps(payload),MatchDraft.model_json_schema(),self.retrieval)
        data=json.loads(request)
        self.assertEqual(len(data['source_chunks']),1)
        self.assertEqual(data['source_chunks'][0]['excerpts'][0]['text'],chunk['content'])
        self.assertTrue(all(item['allowed_chunk_ids']==['a'] and 'source_chunks' not in item for item in data['unverified_requirements']))

    def test_positive_claims_require_citations_in_generation_schema(self):
        _,schema,_=generation_request('{}',MatchDraft.model_json_schema(),self.retrieval)
        variants={b['properties']['status']['enum'][0]:b['properties'] for b in schema['$defs']['RequirementMatch']['anyOf']}
        self.assertEqual(variants['supported']['evidence']['minItems'],1)
        self.assertEqual(variants['supported']['gaps']['maxItems'],0)
        self.assertEqual(variants['partial']['covered_parts']['minItems'],1)
        self.assertEqual(variants['transferable']['transferable_parts']['minItems'],1)
        self.assertEqual(variants['missing']['evidence']['maxItems'],0)
        _,schema,_=generation_request('{}',TransferReview.model_json_schema(),self.retrieval)
        variants={b['properties']['relation']['enum'][0]:b['properties'] for b in schema['$defs']['TransferDecision']['anyOf']}
        self.assertEqual(variants['related']['evidence']['minItems'],1)
        self.assertNotIn('none',variants['related']['basis']['enum'])
        self.assertEqual(variants['none']['capabilities']['maxItems'],0)

    def test_unknown_and_cross_requirement_excerpts_are_rejected(self):
        sources = catalog(self.retrieval)
        with self.assertRaises(ValueError):
            resolve(json.dumps({'requirements':[{'evidence':[{'excerpt_id':'invented'}]}]}), sources)
        wrong = next(key for key, entry in sources.items() if entry['chunk_id']=='b')
        raw = {'requirements':[dict(requirement_index=0, status='supported', explanation='Flask',
            covered_parts=['Flask'], transferable_parts=[], gaps=[], evidence=[{'excerpt_id':wrong}])]}
        with self.assertRaisesRegex(ValueError, 'unavailable source'):
            validate_match(resolve(json.dumps(raw), sources), self.retrieval[:1])

    @patch('assistant_core.matching.generate')
    def test_both_assessment_stages_select_excerpts_and_store_canonical_evidence(self, generate):
        response = {'requirements':[dict(requirement_index=0, status='partial', explanation='Course only',
            covered_parts=['Flask training'], transferable_parts=[], gaps=['Production unverified'],
            evidence=[{'excerpt_id':'a:0'}])]}
        generate.side_effect = [json.dumps(response)]*2
        result = match_requirements(None, {}, self.retrieval[:1])
        self.assertEqual(result['requirements'][0]['evidence'][0]['chunk_id'], 'a')
        for call in generate.call_args_list:
            self.assertIn('excerpt_id', call.kwargs['output_schema']['$defs']['Evidence']['properties'])


if __name__ == '__main__':
    unittest.main()
