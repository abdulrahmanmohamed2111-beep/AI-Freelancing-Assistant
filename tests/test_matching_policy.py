import copy
import json
import unittest
from unittest.mock import patch

from assistant_core.schemas import validate_analysis,capability_requirements
from assistant_core.requirement_units import UNITS_VERSION
from assistant_core.matching import validate_match,score_match,match_requirements

SENTENCES=['Build a small REST API using Python and FastAPI.',
           'Create endpoints to add and list products.','Use SQLite for storage.',
           'Include automated tests and setup documentation.','Deployment is not included.']
JOB=' '.join(SENTENCES)


def analyzed(grouped):
    req=[]
    for sentence,labels in zip(SENTENCES,grouped):
        for label in labels:
            req.append({'description':label,'kind':'explicit',
                        'category':'constraint' if sentence==SENTENCES[-1] else 'capability',
                        'evidence_quote':sentence})
    raw={'title':'API project','summary':'Synthetic job','requirements':req,'tasks':[],
         'missing_information':[],'budget':None,'deadline':None}
    return validate_analysis(json.dumps(raw),JOB).model_dump()


class AtomicUnitTests(unittest.TestCase):
    def test_grouped_split_and_duplicate_wordings_have_the_same_seven_capabilities(self):
        variants=[[[SENTENCES[0]],[SENTENCES[1]],[SENTENCES[2]],['Automated tests','Setup documentation'],[SENTENCES[4]]],
                  [['Use Python','Use FastAPI'],['Add products','List products'],['SQLite'],['Tests and setup documentation'],[SENTENCES[4]]],
                  [['Build REST API','Use Python','Use FastAPI','Use Python'],['Add products','List products'],['SQLite'],['Tests','Documentation'],[SENTENCES[4]]]]
        results=[analyzed(v) for v in variants]
        units=[capability_requirements(result) for result in results]
        self.assertEqual([len(x) for x in units],[7,7,7])
        for other in units[1:]:
            self.assertEqual(other,units[0])
        self.assertEqual(results[0]['normalization_version'],UNITS_VERSION)
        self.assertEqual(results[0]['requirements'][-1]['category'],'constraint')

    def test_qualified_alternative_and_non_english_requirements_are_preserved(self):
        for text in ['Use Python or Java.','Five years of Python experience is required.',
                     'Create endpoints to add and list products with custom permissions.',
                     'اكتب تقرير مبيعات باللغة العربية.']:
            raw={'title':'Job','summary':'Scope','requirements':[{'description':text,'kind':'explicit','category':'capability','evidence_quote':text}],
                 'tasks':[],'missing_information':[],'budget':None,'deadline':None}
            result=validate_analysis(json.dumps(raw),text)
            self.assertEqual(len(result.requirements),1)
            self.assertEqual(result.requirements[0].description,text)


class WeightedEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.retrieval=[{'requirement_index':0,'requirement':'Use SQLite','candidates':[
            {'chunk_id':'sql','content':'Wrote SQL queries and designed relational tables.','metadata':{'title':'Synthetic CV'}}]}]
        self.transfer={'requirements':[{'requirement_index':0,'status':'transferable',
            'explanation':'SQL table/query work is related; SQLite use is not shown.',
            'covered_parts':[],'transferable_parts':['SQL queries and relational tables'],
            'gaps':['SQLite-specific usage is not evidenced.'],
            'evidence':[{'chunk_id':'sql','quote':'Wrote SQL queries and designed relational tables.'}]}]}

    def test_transferable_evidence_is_not_direct_proof(self):
        checked=validate_match(json.dumps(self.transfer),self.retrieval)
        result=score_match(checked)
        self.assertEqual(result['score'],0)
        self.assertEqual(result['related_coverage_score'],50)
        self.assertEqual(result['requirements'][0]['status'],'transferable')

    def test_transfer_requires_traceable_quotes_specific_parts_and_gaps(self):
        for change in [{'evidence':[]},{'transferable_parts':[]},{'gaps':[]},
                       {'covered_parts':['SQLite']},
                       {'evidence':[{'chunk_id':'sql','quote':'Built a SQLite database.'}]}]:
            bad=copy.deepcopy(self.transfer)
            bad['requirements'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate_match(json.dumps(bad),self.retrieval)

    def test_priorities_affect_only_explicit_weights_and_essential_gaps_are_visible(self):
        assessment={'requirements':[{'requirement_index':0,'status':'supported'},
                                     {'requirement_index':1,'status':'transferable'},
                                     {'requirement_index':2,'status':'missing'}]}
        result=score_match(assessment,{0:2,1:1,2:3})
        self.assertEqual(result['score'],33)
        self.assertEqual(result['related_coverage_score'],42)
        self.assertEqual(result['essential_unverified'],[2])
        self.assertEqual(assessment['requirements'],result['requirements'])

    @patch('assistant_core.matching.generate')
    def test_invalid_priorities_are_rejected_before_any_model_call(self,generate):
        for priorities in [{},{0:True},{0:0},{0:4},{'0':1},[1]]:
            with self.subTest(priorities=priorities),self.assertRaises(ValueError):
                match_requirements(None,{},self.retrieval,priorities=priorities)
        generate.assert_not_called()

    @patch('assistant_core.matching.generate')
    def test_model_review_receives_no_scoring_weights_and_transfer_survives_validation(self,generate):
        generate.side_effect=[json.dumps(self.transfer)]*2
        result=match_requirements(None,{},self.retrieval,priorities={0:3})
        self.assertEqual(result['score'],0)
        self.assertEqual(result['related_coverage_score'],50)
        self.assertEqual(result['essential_unverified'],[0])
        for call in generate.call_args_list:
            request=json.loads(call.args[1])
            self.assertNotIn('priorities',request)
            self.assertNotIn('weights',request)

    @patch('assistant_core.matching.generate')
    def test_focused_transfer_review_rescues_related_evidence_without_changing_direct_score(self,generate):
        missing=copy.deepcopy(self.transfer)
        missing['requirements'][0].update(status='missing',transferable_parts=[],evidence=[])
        decision={'decisions':[{'requirement_index':0,'relation':'related','basis':'project',
            'explanation':'SQL work is related, not proof of SQLite delivery.',
            'capabilities':['Relational SQL work'],'gaps':['SQLite delivery unverified'],
            'evidence':self.transfer['requirements'][0]['evidence']}]}
        generate.side_effect=list(map(json.dumps,[missing,missing,decision]))
        result=match_requirements(None,{'normalization_version':UNITS_VERSION},self.retrieval)
        self.assertEqual(result['score'],0)
        self.assertEqual(result['related_coverage_score'],50)
        self.assertEqual(result['requirements'][0]['status'],'transferable')
        self.assertEqual(result['transfer_review']['related_bases'],[{'requirement_index':0,'basis':'project'}])
        self.assertEqual(generate.call_count,3)

    @patch('assistant_core.matching.generate')
    def test_focused_review_cannot_introduce_fabricated_quotes(self,generate):
        missing=copy.deepcopy(self.transfer)
        missing['requirements'][0].update(status='missing',transferable_parts=[],evidence=[])
        bad={'decisions':[{'requirement_index':0,'relation':'related','basis':'project',
            'explanation':'Unverified claim','capabilities':['SQLite'],
            'gaps':['Not verified'],'evidence':[{'chunk_id':'sql','quote':'Built SQLite storage.'}]}]}
        generate.side_effect=list(map(json.dumps,[missing,missing,bad,bad]))
        with self.assertRaisesRegex(ValueError,'No fit score was accepted'):
            match_requirements(None,{'normalization_version':UNITS_VERSION},self.retrieval)

    @patch('assistant_core.matching.generate')
    def test_transfer_correction_receives_failed_output_and_scoped_sources_without_restarting(self,generate):
        missing=copy.deepcopy(self.transfer)
        missing['requirements'][0].update(status='missing',transferable_parts=[],evidence=[])
        good={'decisions':[{'requirement_index':0,'relation':'related','basis':'project',
            'explanation':'Related SQL work; SQLite is unverified.',
            'capabilities':['SQL queries'],'gaps':['SQLite usage not demonstrated'],
            'evidence':self.transfer['requirements'][0]['evidence']}]}
        bad=copy.deepcopy(good)
        bad['decisions'][0]['evidence'][0]['chunk_id']='other-requirement-only'
        generate.side_effect=list(map(json.dumps,[missing,missing,bad,good]))
        result=match_requirements(None,{'normalization_version':UNITS_VERSION},self.retrieval)
        self.assertEqual(result['related_coverage_score'],50)
        self.assertEqual([c.kwargs['output_schema']['title'] for c in generate.call_args_list],
                         ['MatchDraft','GroundedAssessment','TransferReview','TransferReview'])
        correction=generate.call_args_list[-1]
        feedback=json.loads(correction.args[2])
        self.assertEqual(json.loads(feedback['previous_output']),bad)
        self.assertIn('Requirement 0',feedback['validation_error'])
        payload=json.loads(correction.args[1])
        request=payload['unverified_requirements'][0]
        self.assertEqual(request['allowed_chunk_ids'],['sql'])
        self.assertEqual(payload['source_chunks'][0]['chunk_id'],'sql')

    @patch('assistant_core.matching.generate')
    def test_repeated_foreign_citations_still_reject_the_score(self,generate):
        missing=copy.deepcopy(self.transfer)
        missing['requirements'][0].update(status='missing',transferable_parts=[],evidence=[])
        bad={'decisions':[{'requirement_index':0,'relation':'related','basis':'project',
            'explanation':'Unverified','capabilities':['SQL'],'gaps':['SQLite unverified'],
            'evidence':[{'chunk_id':'foreign','quote':'Wrote SQL queries.'}]}]}
        generate.side_effect=list(map(json.dumps,[missing,missing,bad,bad]))
        with self.assertRaisesRegex(ValueError,'No fit score was accepted'):
            match_requirements(None,{'normalization_version':UNITS_VERSION},self.retrieval)
