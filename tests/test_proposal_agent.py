import copy,json,unittest
from io import BytesIO
from unittest.mock import patch,MagicMock
from zipfile import ZipFile
from pypdf import PdfReader
from test_proposal_contracts import inputs
from assistant_core.proposal_contracts import prepare_proposal_context
from assistant_core.proposal import ProposalCopy,generate_copy,make_bundle,financial_text,validate_bundle,compose_technical,optional_task_outputs
from assistant_core.proposal_export import export_docx,export_pdf
from assistant_core.proposal_store import save_proposal,fresh_proposal
from assistant_core.access import account_scope,Principal,AccessDenied

COPY={'executive_summary':'I propose delivering the agreed API and a clear handover.',
 'proposed_solution':'I will implement the agreed endpoints, verify their behavior and prepare the deliverables.',
 'resources':['Client confirms the endpoint contract.'],'technical_specifications':['The API implements the agreed endpoint contract.'],
 'next_step':'Please confirm the scope so we can agree a start date.'}
DETAILS={'freelancer_name':'Example Freelancer','client_name':'Example Client','proposal_date':'2026-12-10',
    'payment_terms':'Payment after delivery.','revision_terms':'One consolidated round of in-scope feedback.','validity':''}

def fixture():
    refs,a,e,s,p=inputs();a.update(title='API project',summary='Deliver an API.')
    c=prepare_proposal_context(refs,a,e,s,p)
    return c,make_bundle(c,DETAILS,COPY),a,e

class ProposalAgentTests(unittest.TestCase):
    def test_output_requirements_and_revision_terms_are_separate_in_both_offers(self):
        c,b,a,e=fixture()
        reqtype=type(c.requirements[0])
        descriptions=['Write an English user guide.','Deliver an editable Word document.','Include two revisions.',
                      'Implement revision history logging.']
        c.requirements=[reqtype(requirement_index=i,description=text) for i,text in enumerate(descriptions)]
        details={**DETAILS,'revision_terms':''}
        copytext={**COPY,'specification_heading':'Scope and Delivery Requirements'}
        technical=compose_technical(c,details,copytext)
        specs=technical.split('Scope and Delivery Requirements\n',1)[1].split('\n\nRevision Terms',1)[0]
        self.assertIn('editable Word document',specs)
        self.assertIn('revision history logging',specs)
        self.assertNotIn('Include two revisions',specs)
        self.assertIn('Two consolidated rounds of in-scope client feedback included.',technical)
        self.assertIn('Two consolidated rounds of in-scope client feedback included.',financial_text(c,details))
        # New drafts snapshot both offers' terms; legacy reconstruction is stable.
        self.assertIn('Corrections to drafting errors are handled separately.',financial_text(c,details))
        new=make_bundle(c,details,copytext)
        clearer='Corrections to drafting errors are included at no extra cost and do not count toward the client revision rounds.'
        self.assertIn(clearer,new['draft']['technical_text'])
        self.assertIn(clearer,financial_text(c,new['details']))
        self.assertNotIn('One consolidated round',technical)

    def test_explicit_revision_terms_are_preserved_and_mixed_work_is_not_dropped(self):
        c,b,a,e=fixture()
        c.requirements[0].description='Verify the workflow and include one revision.'
        text=compose_technical(c,DETAILS,COPY)
        self.assertIn('Verify the workflow and include one revision.',text)
        self.assertIn(DETAILS['revision_terms'],text)

    def test_pdf_hyphen_glyphs_are_readable_while_word_preserves_the_original(self):
        _,b,_,_=fixture();b['approval_status']='approved'
        b['draft']['technical_text']='Technical Proposal\nExecutive Summary\nStep\u2011by\u2011step and client\u2010requested work.'
        text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(export_pdf(b,'technical'))).pages)
        self.assertIn('Step-by-step and client-requested',text)
        self.assertNotIn('\x00',text)
        with ZipFile(BytesIO(export_docx(b,'technical'))) as z:
            self.assertIn('Step\u2011by\u2011step',z.read('word/document.xml').decode())

    def test_timeline_stays_together_and_financial_breakdown_is_a_word_table(self):
        c,b,_,_=fixture();b['approval_status']='approved'
        b['draft']['technical_text']='Technical Proposal\nExecutive Summary\n'+('A short paragraph about the agreed work.\n'*40)+'Timeline\nEstimated focused effort: 5.7–8.1 hours.\nDelivery dates will be agreed before work starts.'
        pages=[p.extract_text() for p in PdfReader(BytesIO(export_pdf(b,'technical'))).pages]
        timeline=[p for p in pages if 'Timeline' in p]
        self.assertEqual(len(timeline),1)
        self.assertIn('5.7',timeline[0]);self.assertIn('Delivery dates will be agreed',timeline[0])
        b['context']['pricing'].update(method='milestones',milestones=[{'title':'Draft','amount_usd':'100.00','task_indices':[0]},
            {'title':'Handover','amount_usd':'300.00','task_indices':[0]}])
        b['draft']['financial_details']=copy.deepcopy(b['context']['pricing'])
        with ZipFile(BytesIO(export_docx(b,'financial'))) as z:
            xml=z.read('word/document.xml').decode()
            self.assertIn('<w:tbl>',xml);self.assertIn('Amount (USD)',xml)
            self.assertIn('100.00',xml);self.assertIn('300.00',xml)

    def test_method_only_payment_terms_are_explicitly_pending_without_an_invented_schedule(self):
        c,b,_,_=fixture();details={**DETAILS,'payment_terms':'PayPal'}
        text=financial_text(c,details)
        self.assertIn('PayPal',text);self.assertIn('timing for each milestone is to be agreed',text)
        self.assertNotIn('50%',text);self.assertNotIn('upon acceptance',text)

    def test_short_schedule_avoids_fractional_weeks_and_accepts_an_explicit_schedule(self):
        c,b,_,_=fixture();c.calendar_weeks.min=.23;c.calendar_weeks.max=.33
        text=compose_technical(c,DETAILS,COPY)
        self.assertNotIn('0.23',text);self.assertIn('Delivery dates will be agreed',text)
        text=compose_technical(c,{**DETAILS,'delivery_schedule':'Delivery within two working days after the agreed start.'},COPY)
        self.assertIn('two working days',text)

    @patch('assistant_core.proposal.generate')
    def test_specifications_come_from_approved_requirements_not_model_extras(self,call):
        c,b,_,_=fixture()
        call.return_value=json.dumps({**COPY,'technical_specifications':['Include screenshots and an optional extra report.']})
        result=generate_copy(None,c)
        self.assertEqual(result.technical_specifications,[r.description for r in c.requirements])
        self.assertNotIn('technical_specifications',call.call_args.kwargs['output_schema']['properties'])
        self.assertEqual(optional_task_outputs([{'title':'Handover','deliverables':['Final guide','Optional README file.']}]),['Handover: Optional README file.'])

    @patch('assistant_core.proposal.generate',return_value=json.dumps(COPY))
    def test_private_matching_and_plan_notes_do_not_reach_generator(self,call):
        context,_,_,_=fixture();generate_copy(None,context)
        payload=call.call_args.args[1]
        for private in ['PRIVATE_','total_hours','calendar_weeks','hours_min','pricing','references','selected_experience_facts']:
            self.assertNotIn(private,payload)
        self.assertIn('Working API endpoints',payload)

    @patch('assistant_core.proposal.generate')
    def test_invalid_model_output_has_bounded_repair_and_never_becomes_saved_work(self,call):
        context,_,_,_=fixture()
        bad={**COPY,'executive_summary':'The matching score shows skill gaps.'}
        call.side_effect=[json.dumps(bad),json.dumps(COPY)]
        self.assertEqual(generate_copy(None,context).executive_summary,COPY['executive_summary'])
        self.assertEqual(call.call_count,2)
        call.side_effect=['{}','{}']
        with self.assertRaisesRegex(ValueError,'saved work is unchanged'):generate_copy(None,context)

    def test_financial_amounts_and_terms_are_inserted_without_model_pricing(self):
        c,b,_,_=fixture();text=financial_text(c,DETAILS)
        self.assertIn('USD 400.00',text);self.assertIn('Payment after delivery.',text)
        self.assertNotIn('50%',text);self.assertNotIn('PRIVATE_',text)
        self.assertIn('12–24 hours',b['draft']['technical_text'])

    def test_no_background_claims_without_selected_facts_and_drafts_cannot_export(self):
        c,b,_,_=fixture();self.assertNotIn('Relevant Background',b['draft']['technical_text'])
        with self.assertRaisesRegex(ValueError,'approve'):export_docx(b,'technical')
        with self.assertRaisesRegex(ValueError,'approve'):export_pdf(b,'financial')

    def test_unpriced_technical_can_export_but_financial_cannot(self):
        refs,a,e,s,_=inputs();c=prepare_proposal_context(refs,a,e,s,{'method':'unpriced'})
        b=make_bundle(c,DETAILS,COPY);b['approval_status']='approved'
        self.assertTrue(export_docx(b,'technical').startswith(b'PK'))
        with self.assertRaisesRegex(ValueError,'project price'):export_pdf(b,'financial')

    def test_both_formats_contain_the_approved_copy_without_private_fields(self):
        _,b,_,_=fixture();b['approval_status']='approved'
        for kind in ['technical','financial']:
            word=export_docx(b,kind)
            with ZipFile(BytesIO(word)) as z:
                xml=z.read('word/document.xml').decode()
                self.assertIn('Example Freelancer',xml);self.assertNotIn('PRIVATE_',xml)
            pdf=PdfReader(BytesIO(export_pdf(b,kind)))
            text='\n'.join(p.extract_text() for p in pdf.pages)
            self.assertIn('Example Freelancer',text);self.assertNotIn('PRIVATE_',text)
            if kind=='financial':self.assertIn('400.00',text)

    def test_mutated_prices_and_private_edited_text_are_rejected(self):
        _,b,_,_=fixture();b['draft']['financial_details']['total_usd']='999'
        with self.assertRaises(ValueError):validate_bundle(b)
        _,b,_,_=fixture();b['draft']['technical_text']='I need to learn the missing skills.'
        with self.assertRaises(ValueError):validate_bundle(b)

    def test_another_account_cannot_save_or_export_this_workflow(self):
        _,b,_,_=fixture()
        with account_scope(Principal('a','user','user:'+'a'*32)):
            with self.assertRaises(AccessDenied):save_proposal('demo','synthetic-run',b)
            with self.assertRaises(AccessDenied):fresh_proposal('demo','synthetic-run',1)

    @patch('assistant_core.proposal_store.database.connection')
    @patch('assistant_core.proposal_store._sources')
    def test_estimate_change_blocks_saving_before_any_proposal_insert(self,sources,connection):
        c,b,a,e=fixture();changed=c.references.model_copy(update={'estimation_revision':2})
        sources.return_value=(changed,{})
        db=connection.return_value.__enter__.return_value
        with self.assertRaisesRegex(ValueError,'estimate changed'):save_proposal('demo','synthetic-run',b)
        self.assertFalse(any('INSERT' in str(x.args[0]) for x in db.execute.call_args_list))
