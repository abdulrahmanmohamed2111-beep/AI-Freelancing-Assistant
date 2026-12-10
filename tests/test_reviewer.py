import copy,json,unittest
from unittest.mock import patch
from test_proposal_agent import fixture
from assistant_core.reviewer import validate_review,review_bundle,review_current,proposal_fingerprint,ReviewReport
from assistant_core.pipeline import build_pipeline

def draft_review(bundle):
    return {'summary':'Check the scope and terms before sharing.',
        'coverage':[{'requirement_index':r['requirement_index'],'status':'covered',
            'quote':'I propose delivering the agreed API and a clear handover.','explanation':'The API is offered.'}
            for r in bundle['context']['requirements']], 'issues':[]}

def report_for(bundle):
    return ReviewReport(**draft_review(bundle),references=bundle['context']['references'],
        proposal_fingerprint=proposal_fingerprint(bundle),structural_checks=['Synthetic fixture.']).model_dump(mode='json')

class ReviewerTests(unittest.TestCase):
    def test_exact_quotes_and_complete_nonduplicate_requirement_coverage(self):
        _,b,_,_=fixture();r=draft_review(b)
        self.assertEqual(len(validate_review(r,b).coverage),1)
        for changed in [dict(r,coverage=[]),dict(r,coverage=r['coverage']*2)]:
            with self.assertRaises(ValueError):validate_review(changed,b)
        r['coverage'][0]['quote']='Invented evidence'
        with self.assertRaises(ValueError):validate_review(r,b)

    def test_missing_is_valid_without_quote_but_issue_quotes_must_exist(self):
        _,b,_,_=fixture();r=draft_review(b)
        r['coverage'][0].update(status='missing',quote='')
        validate_review(r,b)
        r['issues']=[{'category':'pricing','severity':'warning','document':'financial',
            'quote':'USD 999999','explanation':'Wrong total','suggestion':'Review total'}]
        with self.assertRaises(ValueError):validate_review(r,b)

    def test_content_changes_invalidate_review_but_approval_only_does_not(self):
        _,b,_,_=fixture();report=report_for(b)
        approved=copy.deepcopy(b);approved['approval_status']='approved'
        self.assertTrue(review_current(report,approved))
        for section,key,value in [('draft','technical_text','Changed offer'),('details','payment_terms','50% upfront')]:
            changed=copy.deepcopy(b);changed[section][key]=value
            self.assertFalse(review_current(report,changed))

    def test_bounded_retry_allowlisted_input_and_server_owned_provenance(self):
        _,b,_,_=fixture();r=draft_review(b)
        with patch('assistant_core.reviewer.generate',side_effect=['{}',json.dumps(r)]) as generate:
            result=review_bundle(None,b)
        self.assertEqual(generate.call_count,2);self.assertTrue(review_current(result,b))
        sent=generate.call_args.args[1]
        self.assertNotIn('PRIVATE_',sent);self.assertNotIn('Example Freelancer',sent)
        self.assertNotIn('Example Client',sent);self.assertNotIn('profile_revision',sent)

    def test_rejects_untraceable_reviews_after_one_correction(self):
        _,b,_,_=fixture()
        with patch('assistant_core.reviewer.generate',return_value='{}') as generate:
            with self.assertRaisesRegex(ValueError,'traceable'):review_bundle(None,b)
        self.assertEqual(generate.call_count,2)

class PipelineTests(unittest.TestCase):
    def test_stage_boundaries_reuse_previous_outputs_and_auto_review_new_proposal(self):
        _,bundle,a,e=fixture();calls=[]
        def adapter(name,result):
            def call(s):calls.append(name);return result
            return call
        services={name:adapter(name,result) for name,result in {
            'analysis':{'analysis':a,'error':'','attempts':1},'retrieval':{'retrieval':[]},
            'matching':{'matching':{'score':0}},'estimation':{'estimation':e},
            'proposal':{'proposal':bundle},'reviewer':{'review':report_for(bundle)}}.items()}
        graph=build_pipeline(None,services=services)
        state=graph.invoke({'action':'analyze','job_text':'A synthetic job'})
        self.assertEqual(calls,['analysis']);self.assertEqual(state['next_stage'],'matching')
        state=graph.invoke({**state,'action':'match'})
        state=graph.invoke({**state,'action':'estimate','estimate_inputs':e['inputs']})
        state=graph.invoke({**state,'action':'propose','proposal_context':bundle['context'],'proposal_details':bundle['details']})
        self.assertEqual(calls,['analysis','retrieval','matching','estimation','proposal','reviewer'])
        self.assertEqual(state['proposal']['approval_status'],'draft')
        state=graph.invoke({**state,'action':'approve','human_approved':True})
        self.assertEqual(state['proposal']['approval_status'],'approved');self.assertEqual(len(calls),6)
        self.assertEqual(state['next_stage'],'export')

    def test_reviewer_failure_preserves_proposal_and_user_can_review_manually(self):
        _,b,a,e=fixture()
        def fail(s):raise ValueError('Review unavailable')
        state=build_pipeline(None,services={'reviewer':fail}).invoke({'action':'review',
            'analysis':a,'matching':{'score':0},'estimation':e,'proposal':b})
        self.assertEqual(state['proposal'],b);self.assertEqual(state['review_error'],'Review unavailable')
        self.assertEqual(state['pipeline_trace'][-1]['outcome'],'unavailable')

    def test_prerequisites_and_explicit_boolean_approval_are_required(self):
        graph=build_pipeline(None)
        with self.assertRaises(ValueError):graph.invoke({'action':'propose'})
        _,b,a,e=fixture()
        with self.assertRaises(ValueError):graph.invoke({'action':'approve','analysis':a,'matching':{},'estimation':e,'proposal':b,'human_approved':'yes'})
