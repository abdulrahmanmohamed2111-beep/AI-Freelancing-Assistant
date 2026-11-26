import json
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from assistant_core.profile import Profile
from assistant_core.matching import RUBRIC_VERSION


class MatchingUITests(unittest.TestCase):
    def saved(self):
        return {'workspace':'personal','profile_revision':1,'run_id':'reviewed-test-run',
                'result':{'analysis':{'requirements':[{'description':'Deploy API and test it','kind':'explicit','category':'capability'}]},
                          'retrieval':[{'candidates':[{'chunk_id':'demo-source','content':'Built an API.',
                                                      'metadata':{'title':'Synthetic CV'}}]}],
                          'matching':{'score':50,'rubric':'Synthetic test rubric',
                                      'grounding_review':{'scope':'all_requirement_assessments','rubric_version':RUBRIC_VERSION},
                                      'requirements':[{'requirement_index':0,'status':'partial',
                                                       'explanation':'API delivery demonstrated; tests not evidenced.',
                                                       'covered_parts':['API delivery'],'gaps':['Automated tests not evidenced.'],
                                                       'evidence':[{'chunk_id':'demo-source','quote':'Built an API.'}]}]}}}

    def render(self,saved):
        script='import json\nfrom rag_ui import render_match\nrender_match(json.loads('+repr(json.dumps(saved))+'))'
        with patch('rag_ui.load_profile',return_value=(Profile(),1)):
            return AppTest.from_string(script).run()

    def test_reviewed_assessment_displays_supported_parts_gaps_and_quotes(self):
        app=self.render(self.saved())
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'50%')
        text=' '.join(str(x.value) for x in app.markdown)
        self.assertIn('Evidence supports: API delivery',text)
        self.assertIn('Gap: Automated tests not evidenced.',text)
        self.assertTrue(any(x.value=='Built an API.' for x in app.text))
        self.assertFalse(any('predates' in str(x.value) for x in app.info))

    def test_legacy_result_without_covered_parts_remains_reviewable_with_notice(self):
        saved=self.saved()
        del saved['result']['matching']['grounding_review']
        del saved['result']['matching']['requirements'][0]['covered_parts']
        app=self.render(saved)
        self.assertFalse(app.exception)
        self.assertTrue(any('predates' in str(x.value) for x in app.info))

    def test_saved_result_using_old_rules_gets_refresh_notice(self):
        saved=self.saved()
        saved['result']['matching']['grounding_review']['rubric_version']='old-rules'
        app=self.render(saved)
        self.assertFalse(app.exception)
        self.assertTrue(any('rules have changed' in str(x.value) for x in app.info))
