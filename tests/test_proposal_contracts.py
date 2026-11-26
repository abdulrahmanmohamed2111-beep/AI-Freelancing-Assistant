import copy
import json
import unittest
from pydantic import ValidationError

from assistant_core.proposal_contracts import (
    ClientSelection, ProjectPricing, StageReferences, prepare_proposal_context, validate_proposal_draft,
)


def inputs():
    refs={'workspace_id':'demo','job_id':'synthetic-job','run_id':'synthetic-run',
          'job_version':1,'profile_revision':2,'analysis_revision':1,'matching_revision':1,'estimation_revision':1}
    analysis={'requirements':[{'kind':'explicit','category':'capability','description':'Build an API'}]}
    estimate={'contract_version':'delivery-estimate-v2',
              'plan':{'tasks':[{'title':'PRIVATE_OLD_TASK_TEXT','description':'PRIVATE_OLD_DESCRIPTION',
                        'requirement_indices':[0],'hours_min':10,'hours_max':20,'assumptions':['PRIVATE_TASK_NOTE'],
                        'deliverables':['PRIVATE_UNSELECTED_OUTPUT'],'depends_on_task_indices':[]}],
                      'assumptions':['PRIVATE_LEARNING_ALLOWANCE'],'risks':['PRIVATE_SKILL_GAP'],
                      'questions':['PRIVATE_FEASIBILITY_QUESTION'],'exclusions':['PRIVATE_NOTE'],
                      'suggested_tools':['PRIVATE_TOOL_NOTE']},
              'inputs':{'weekly_hours':10,'contingency_percent':20,'project_hourly_rate_usd':None},
              'calculation':{'total_hours':{'min':999,'max':999}},
              'internal_notes':{'score':10,'gaps':['PRIVATE_MATCHING_GAP']}}
    selection={'title':'API delivery proposal','objective':'Deliver the requested API.',
               'tasks':[{'task_index':0,'title':'Implement the API','description':'Build the agreed endpoints.',
                         'deliverables':['Working API endpoints']}],
               'assumptions':['Client supplies access.'],'exclusions':['Hosting fees'],
               'questions_for_client':['Which deployment environment?']}
    pricing={'method':'fixed','currency':'USD','total_usd':'400.00','milestones':[]}
    return refs,analysis,estimate,selection,pricing


class ProposalContractTests(unittest.TestCase):
    def context(self):
        return prepare_proposal_context(*inputs())

    def draft(self,context):
        return {'references':context.references.model_dump(),'technical_text':'I propose implementing the agreed endpoints.',
                'financial_details':context.pricing.model_dump(),'experience_claims':[]}

    def test_private_plan_prose_and_matching_notes_never_enter_client_context(self):
        context=self.context()
        serialized=context.model_dump_json()
        self.assertNotIn('PRIVATE_',serialized)
        self.assertNotIn('internal_notes',serialized)
        self.assertNotIn('matching_observations',serialized)
        self.assertEqual(context.total_hours.min,12)
        self.assertEqual(context.total_hours.max,24)
        self.assertEqual(context.calendar_weeks.max,2.4)
        self.assertEqual(context.tasks[0].deliverables,['Working API endpoints'])

    def test_unpriced_is_allowed_and_no_hourly_rate_is_required(self):
        refs,a,e,s,_=inputs()
        context=prepare_proposal_context(refs,a,e,s,{'method':'unpriced'})
        self.assertIsNone(context.pricing.total_usd)
        self.assertNotIn('hourly_rate',context.model_dump_json())

    def test_exact_payment_totals_and_task_links(self):
        refs,a,e,s,_=inputs()
        pricing={'method':'milestones','total_usd':'0.30',
                 'milestones':[{'title':'First','amount_usd':'0.10','task_indices':[0]},
                               {'title':'Second','amount_usd':'0.20','task_indices':[0]}]}
        context=prepare_proposal_context(refs,a,e,s,pricing)
        self.assertEqual(str(context.pricing.total_usd),'0.30')
        pricing['total_usd']='0.31'
        with self.assertRaises(ValidationError):
            ProjectPricing.model_validate(pricing)
        pricing['total_usd']='0.30'; pricing['milestones'][0]['task_indices']=[99]
        with self.assertRaisesRegex(ValueError,'invalid task'):
            prepare_proposal_context(refs,a,e,s,pricing)

    def test_client_copy_must_explicitly_cover_every_task(self):
        refs,a,e,s,p=inputs()
        s['tasks']*=2
        with self.assertRaisesRegex(ValueError,'exactly once'):
            prepare_proposal_context(refs,a,e,s,p)

    def test_internal_fields_cannot_be_smuggled_into_nested_client_selection(self):
        s=inputs()[3]
        s['tasks'][0]['skill_gaps']=['PRIVATE']
        with self.assertRaises(ValidationError):
            ClientSelection.model_validate(s)

    def test_old_estimate_requires_delivery_review(self):
        refs,a,e,s,p=inputs()
        del e['contract_version']
        with self.assertRaisesRegex(ValueError,'delivery-only'):
            prepare_proposal_context(refs,a,e,s,p)

    def test_source_facts_require_traceable_quotes_and_current_profile_scope(self):
        refs,a,e,s,p=inputs()
        retrieval=[{'candidates':[{'chunk_id':'c1','content':'Built a FastAPI service.',
                    'metadata':{'profile_revision':2,'synthetic':True}}]}]
        facts=[{'id':'fact1','chunk_id':'c1','quote':'Built a FastAPI service.'}]
        context=prepare_proposal_context(refs,a,e,s,p,selected_facts=facts,retrieval=retrieval)
        self.assertEqual(context.selected_experience_facts[0].id,'fact1')
        facts[0]['quote']='Delivered fifty services'
        with self.assertRaises(ValueError):
            prepare_proposal_context(refs,a,e,s,p,selected_facts=facts,retrieval=retrieval)
        facts[0]['quote']='Built a FastAPI service.'
        retrieval[0]['candidates'][0]['metadata']['profile_revision']=3
        with self.assertRaisesRegex(ValueError,'version or workspace'):
            prepare_proposal_context(refs,a,e,s,p,selected_facts=facts,retrieval=retrieval)

    def test_generator_cannot_change_price_references_or_auto_approve(self):
        context=self.context()
        draft=self.draft(context)
        self.assertEqual(validate_proposal_draft(draft,context).approval_status,'draft')
        for field,value in [('price','500.00'),('reference',5),('approval','approved')]:
            changed=copy.deepcopy(draft)
            if field=='price': changed['financial_details']['total_usd']=value
            elif field=='reference': changed['references']['profile_revision']=value
            else: changed['approval_status']=value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_proposal_draft(changed,context)

    def test_claim_cannot_reference_a_fact_that_was_not_selected(self):
        context=self.context()
        draft=self.draft(context)
        draft['experience_claims']=[{'text':'I built an API.','source_fact_ids':['nonexistent']}]
        with self.assertRaisesRegex(ValueError,'unavailable source fact'):
            validate_proposal_draft(draft,context)
