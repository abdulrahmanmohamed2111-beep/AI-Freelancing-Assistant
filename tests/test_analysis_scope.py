import json
import unittest
from assistant_core.schemas import validate_analysis,capability_requirements


class ScopeTests(unittest.TestCase):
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
