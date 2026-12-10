import json
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from assistant_core.profile import Profile
from assistant_core.matching import RUBRIC_VERSION,score_match


class MatchingUITests(unittest.TestCase):
    def test_delivery_conditions_are_separate_and_stable_work_indices_show_correct_labels(self):
        saved=self.saved()
        saved['result']['analysis']['requirements']=[
            {'description':text,'kind':'explicit','category':'capability','assessment_role':role}
            for text,role in [('Build the page','work'),('Source files','handover'),
                              ('Write a preview guide','work'),('Editable Word format','delivery_term')]]
        raw={'requirements':[{'requirement_index':i,'status':'missing','explanation':'Not documented.',
            'gaps':['Not documented.'],'covered_parts':[],'transferable_parts':[],'evidence':[]}
            for i in [0,2]],'grounding_review':{'rubric_version':RUBRIC_VERSION}}
        saved['result']['matching']=score_match(raw,{0:1,2:1})
        app=self.render(saved)
        self.assertFalse(app.exception)
        self.assertEqual(list(app.table[0].value['Requirement']),['Build the page','Write a preview guide'])
        self.assertTrue(any(x.label=='Delivery conditions · included in planning' for x in app.expander))
        self.assertFalse(any(x.label=='NOT DOCUMENTED · Source files' for x in app.expander))

    def test_weighted_view_separates_transfer_from_direct_evidence(self):
        saved=self.saved()
        raw=saved['result']['matching']
        raw['requirements'][0].update(status='transferable',covered_parts=[],
                                     transferable_parts=['API delivery background'])
        saved['result']['matching']=score_match(raw,{0:3})
        app=self.render(saved)
        self.assertFalse(app.exception)
        self.assertEqual({m.label:m.value for m in app.metric},
                         {'Direct evidence coverage':'0%','Including transferable evidence':'50%'})
        self.assertTrue(app.warning)
        self.assertEqual(app.table[0].value.iloc[0]['Evidence'],'Transferable')
        self.assertFalse(app.dataframe)
        self.assertTrue(any('Related evidence' in str(x.value) for x in app.markdown))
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

    def test_client_gate_warning_is_independent_of_selected_weight(self):
        saved=self.saved()
        match=score_match(saved['result']['matching'],{0:1})
        match['mandatory_unverified']=[0]
        match['priority_review']={'decisions':[{'requirement_index':0,'weight':1,'user_changed':True,
            'suggestion':{'level':'essential','basis':'client_stated','reason':'Client states a gate.',
                          'mandatory_quote':'Automated tests are mandatory.'}}]}
        saved['result']['matching']=match
        app=self.render(saved)
        self.assertFalse(app.exception)
        self.assertTrue(any('explicit client gate is not fully evidenced' in x.value for x in app.warning))
        self.assertFalse(any('you marked essential' in x.value for x in app.warning))
        self.assertFalse(any('changed by you' in x.value for x in app.caption))
        self.assertNotIn('Priority',app.table[0].value.columns)
