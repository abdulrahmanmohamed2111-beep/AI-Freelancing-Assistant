import json
import unittest
from assistant_core.schemas import validate_analysis,capability_requirements


class ScopeTests(unittest.TestCase):
    def test_known_opening_requirement_is_recovered_when_model_omits_it(self):
        job=('Build a small REST API using Python and FastAPI. '
             'Create endpoints to add and list products. Use SQLite for storage. '
             'Include automated tests and setup documentation. Deployment is not included.')
        raw={'title':'API','summary':job,'requirements':[
            {'description':'Use SQLite for storage','kind':'explicit','category':'capability','evidence_quote':'Use SQLite for storage.'},
            {'description':'Deployment is not included','kind':'explicit','category':'constraint','evidence_quote':'Deployment is not included.'}],
            'tasks':[],'missing_information':[],'budget':None,'deadline':None}
        result=validate_analysis(json.dumps(raw),job).model_dump()
        reqs=capability_requirements(result)
        self.assertEqual(len(reqs),7)
        self.assertEqual(reqs[0]['unit_key'],'language.python')
        self.assertEqual(reqs[1]['unit_key'],'framework.fastapi')
        self.assertEqual(reqs[0]['evidence_quote'],'Build a small REST API using Python and FastAPI.')
        self.assertEqual(len(result['requirements']),8)

    def test_audit_does_not_promote_negations_alternatives_or_prefixed_optional_scope(self):
        for job in ['Do not use Python.','Use Python or Java.','Optional: Use SQLite for storage.']:
            raw={'title':'Job','summary':job,'requirements':[],'tasks':[],
                 'missing_information':[],'budget':None,'deadline':None}
            caps=capability_requirements(validate_analysis(json.dumps(raw),job).model_dump())
            self.assertEqual(len(caps),1 if job=='Use Python or Java.' else 0)
            if caps:self.assertEqual(caps[0]['description'],job)

    def analyze(self,quote,kind='explicit'):
        raw={'title':'API work','summary':'Project scope','requirements':[
            {'description':quote,'kind':kind,'category':'capability','evidence_quote':quote}],
            'tasks':[],'missing_information':[],'budget':None,'deadline':None}
        return validate_analysis(json.dumps(raw),quote).model_dump()

    def test_observed_scope_misclassification_is_normalized_from_original_quote(self):
        result=self.analyze('Deployment is not included.','inferred')
        req=result['requirements'][0]
        self.assertEqual((req['kind'],req['category']),('explicit','constraint'))
        self.assertEqual(req['evidence_quote'],'Deployment is not included.')
        self.assertEqual(capability_requirements(result),[])

    def test_other_clear_scope_exclusions_do_not_become_required_skills(self):
        for quote in ['Mobile apps are excluded.','Hosting is out of scope.','Prior certification is not required.']:
            with self.subTest(quote=quote):
                self.assertEqual(capability_requirements(self.analyze(quote)),[])

    def test_positive_or_mixed_instructions_are_not_silently_dropped(self):
        for quote in ['Deployment is required.',
                      'Deployment is not included, but API testing is required.',
                      'Deployment is not included in phase one but is required in phase two.']:
            with self.subTest(quote=quote):
                self.assertEqual(len(capability_requirements(self.analyze(quote))),1)
