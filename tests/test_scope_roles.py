import copy
import json
import unittest
from unittest.mock import patch

from assistant_core.schemas import validate_analysis, capability_requirements, experience_requirements
from assistant_core.sample import SAMPLE_ANALYSIS
from assistant_core.analysis_sources import resolve
from assistant_core.matching import match_requirements
from assistant_core.matching import MatchDraft
from assistant_core.citations import generation_request
from assistant_core.priorities import automatic_priorities, source_catalog, validate_scope_output


def item(text,role):
    return dict(description=text,evidence_quote=text,kind='explicit',category='capability',assessment_role=role)


class RoleTests(unittest.TestCase):
    def test_missing_positive_clauses_and_each_missing_output_are_recovered(self):
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[],deliverables=[{'description':'Source files','assessment_role':'handover',
            'evidence_quote':'Deliver source files and a preview guide.'},{'description':'Preview guide','assessment_role':'work',
            'evidence_quote':'Deliver source files and a preview guide.'}])
        job='Create an event page using HTML and CSS. Include an agenda and speaker cards. Deliver source files and a preview guide.'
        result=validate_analysis(json.dumps(raw),job).model_dump()
        self.assertEqual(len(capability_requirements(result)),4)
        self.assertEqual(len(experience_requirements(result)),3)
        self.assertEqual(result['requirements'][0]['description'],'Create an event page using HTML and CSS.')

    def test_revision_is_separate_from_verification_and_formats_are_terms(self):
        clause='Verify the steps in the demo and include one revision.'
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[item(clause,'work'),item('Deliver an editable Word document.','work')])
        result=validate_analysis(json.dumps(raw),clause+' Deliver an editable Word document.').model_dump()
        self.assertEqual([r['assessment_role'] for r in result['requirements']],['work','delivery_term','delivery_term'])
        self.assertEqual(list(experience_requirements(result)),[0])

    def test_exported_workflow_is_handover_but_cleaned_data_is_work(self):
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[],deliverables=[{'description':'The exported workflow','assessment_role':'work',
            'evidence_quote':'Deliver the exported workflow and setup instructions.'},
            {'description':'Setup instructions','assessment_role':'work','evidence_quote':'Deliver the exported workflow and setup instructions.'}])
        result=validate_analysis(json.dumps(raw),'Deliver the exported workflow and setup instructions.').model_dump()
        self.assertEqual([r['assessment_role'] for r in result['requirements']],['handover','work'])
        self.assertEqual(result['deliverables'][0]['assessment_role'],'handover')

    def test_recovery_does_not_promote_optional_example_or_code_sections(self):
        for text in ['Optional:\nUse Docker.', 'Examples:\nBuild a payment service.',
                     'Out of scope:\nCreate a website.', '```python\nWrite an example.\n```',
                     '> Create a quoted example.',
                     'Optional: Use Python. Use SQLite for storage.',
                     'Examples:\nInclude automated tests and setup documentation.']:
            raw=copy.deepcopy(SAMPLE_ANALYSIS);raw.update(requirements=[],deliverables=[])
            self.assertEqual(capability_requirements(validate_analysis(json.dumps(raw),text).model_dump()),[],text)
        raw.update(requirements=[],deliverables=[])
        text='Optional:\nUse Docker.\nRequirements:\nWrite a user guide.'
        result=validate_analysis(json.dumps(raw),text).model_dump()
        self.assertEqual([r['description'] for r in capability_requirements(result)],['Write a user guide.'])

    def test_terms_are_not_experience_but_remain_in_estimation_scope_with_stable_indices(self):
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[item('Write a user guide.','work'),
            item('Deliver editable Word.','delivery_term'),item('Include one revision.','delivery_term'),
            item('Verify the documented steps.','work'),item('Export the source files.','handover')])
        job=' '.join(r['evidence_quote'] for r in raw['requirements'])
        result=validate_analysis(json.dumps(raw),job).model_dump()
        self.assertEqual(len(capability_requirements(result)),5)
        self.assertEqual(list(experience_requirements(result)),[0,3])
        self.assertEqual(automatic_priorities(result),{0:1,3:1})

    def test_delivered_substantive_outputs_are_work_not_automatically_handover(self):
        analysis={'requirements':[item('Deliver a cleaned dataset.','work'),
            item('Deliver an HTML quality report.','work'),item('Deliver source files.','handover')]}
        self.assertEqual(list(experience_requirements(analysis)),[0,1])
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw.update(requirements=[item('Write a user guide.','scope_constraint')],deliverables=[])
        result=validate_analysis(json.dumps(raw),'Write a user guide.').model_dump()
        self.assertEqual(result['requirements'][0]['category'],'capability')
        self.assertEqual(result['requirements'][0]['assessment_role'],'work')

    def test_matching_grammar_preserves_noncontiguous_canonical_indices(self):
        retrieval=[{'requirement_index':i,'candidates':[]} for i in [0,3]]
        _,schema,_=generation_request('{}',MatchDraft.model_json_schema(),retrieval)
        self.assertEqual(schema['properties']['requirements']['minItems'],2)
        self.assertEqual(schema['properties']['requirements']['maxItems'],2)
        for branch in schema['$defs']['RequirementMatch']['anyOf']:
            self.assertEqual(branch['properties']['requirement_index']['enum'],[0,3])

    def test_not_required_list_is_not_strengthened_into_prohibitions(self):
        source='No framework, backend or deployment is required.'
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw['requirements']=[{**item(source,'scope_constraint'),'description':label}
            for label in ['A framework is forbidden','No backend is allowed','Deployment is banned']]
        result=validate_analysis(json.dumps(raw),source)
        self.assertEqual(len(result.requirements),1)
        self.assertEqual(result.requirements[0].description,source)
        self.assertEqual(result.requirements[0].scope_effect,'not_required')

    def test_generated_output_cannot_omit_role(self):
        for raw in [{'requirements':[{'source_index':0}]},
                    {'requirements':[{'evidence_quote':'Export files.'}]}]:
            with self.assertRaisesRegex(ValueError,'assessment_role'):
                resolve(json.dumps(raw),['Export files.'])

    @patch('assistant_core.matching.generate')
    def test_delivery_only_job_is_not_given_a_zero_skill_score(self,generate):
        result=match_requirements(None,{'requirements':[item('Export source files.','handover')]},[],priorities={})
        self.assertIsNone(result['score'])
        self.assertEqual(result['requirements'],[])
        generate.assert_not_called()
        with self.assertRaisesRegex(ValueError,'No explicit requirements'):
            match_requirements(None,{},[],priorities={})


class FactorBindingTests(unittest.TestCase):
    def test_factor_description_and_quote_come_from_same_requirement(self):
        job='Write a guide. Verify it in the demo. Deliver Word.'
        analysis={'requirements':[item('Write a guide.','work'),item('Verify it in the demo.','work'),item('Deliver Word.','delivery_term')]}
        raw={'requirements':[{'requirement_index':i,'level':'standard','reason':'Part of delivery.',
             'importance_source_ref':None,'mandatory_source_ref':None} for i in range(3)],
             'complexity':{'level':'simple','reason':'Bounded documentation work.',
             'factors':[{'requirement_ref':'req:1'}],'unknowns':[]}}
        result=validate_scope_output(json.dumps(raw),analysis,job,source_catalog(analysis,job))
        self.assertEqual(result['complexity']['factors'][0],{
            'explanation':'Verify it in the demo.','evidence_quote':'Verify it in the demo.'})
        for factor in [{'source_index':1,'explanation':'Verification'},
                       {'requirement_ref':'src:1'},
                       {'requirement_ref':'req:1','explanation':'Unrelated interpretation'}]:
            raw['complexity']['factors']=[factor]
            with self.subTest(factor=factor),self.assertRaises(ValueError):
                validate_scope_output(json.dumps(raw),analysis,job,source_catalog(analysis,job))


if __name__=='__main__':
    unittest.main()
