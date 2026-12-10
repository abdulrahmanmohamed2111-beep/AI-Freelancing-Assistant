import copy
import json
from hashlib import sha256
from decimal import Decimal
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
from pydantic import ValidationError
from assistant_core.profile import load_profile
from assistant_core.proposal import ProposalDetails,generate_copy,make_bundle,validate_bundle,financial_text,check_client_text,payment_timing_missing,optional_task_outputs
from assistant_core.proposal_contracts import prepare_proposal_context
from assistant_core.proposal_store import proposal_sources,save_proposal,fresh_proposal,save_review
from assistant_core.pipeline import build_pipeline
from assistant_core.reviewer import review_bundle,review_current
from assistant_core.proposal_export import export_docx,export_pdf
from assistant_core.providers import ProviderError
from assistant_core.proposal_pricing import estimate_quote,suggest_milestones
from cv_page import model_settings

def lines(value):return [x.strip() for x in value.splitlines() if x.strip()]

def render_agent_review(saved,bundle,sources):
    st.subheader('Reviewer feedback')
    st.caption('A second check of the saved client copy against the agreed scope, claims and terms. Suggestions stay private; you decide what to change and approve.')
    report=saved['result'].get('review')
    if report and review_current(report,bundle):
        st.write(report['summary'])
        with st.expander('Scope coverage'):
            descriptions={r['requirement_index']:r['description'] for r in bundle['context']['requirements']}
            for item in report['coverage']:
                st.markdown(f"**{item['status'].capitalize()} · {descriptions[item['requirement_index']]}**")
                st.write(item['explanation'])
                if item['quote']:st.text(item['quote'])
        if not report['issues']:st.info('The reviewer raised no additional concerns. Your own review is still required.')
        for issue in report['issues']:
            with st.expander(f"{issue['severity'].capitalize()} · {issue['category'].replace('_',' ')} · {issue['document']}"):
                st.text(issue['quote']);st.write(issue['explanation']);st.write('Suggested edit: '+issue['suggestion'])
        st.caption('Review applies to this saved version. It does not certify correctness or freelancer readiness.')
    elif report:
        st.info('The saved copy changed after its last review. Save your edits, then run the reviewer again for current feedback.')
    else:st.info('Reviewer feedback is not available yet. You can request a review or continue with your own review.')
    if saved.get('review_error'):st.warning(saved['review_error'])
    if st.button('Run reviewer on saved draft',key=f"review_agent_{saved['run_id']}"):
        try:
            with st.spinner('Checking scope, claims and proposal consistency…'):
                state=build_pipeline(model_settings()).invoke({'action':'review',
                    **{key:sources[key] for key in ['analysis','matching','estimation']},'proposal':bundle})
            if state.get('review_error'):st.warning(state['review_error'])
            else:
                revision=save_review(saved['workspace'],saved['run_id'],state['review'],saved['proposal_revision'])
                saved['result']['review']=state['review'];saved['review_revision']=revision;saved.pop('review_error',None)
                st.rerun()
        except (ValueError,OSError,ProviderError) as exc:st.error(str(exc))

def render_proposal(saved):
    st.subheader('Prepare your client proposal')
    st.caption('Your decision to proceed is yours. Review the scope, claims and commercial terms before sharing either document.')
    if not saved['result'].get('estimation'):
        st.info('Save a delivery estimate first.');return
    try:
        refs,sources=proposal_sources(saved['workspace'],saved['run_id'])
    except (ValueError,OSError) as exc:
        st.error(str(exc));return
    if refs['estimation_revision']!=saved.get('estimate_revision'):
        st.warning('A newer estimate is available. Reopen this saved opportunity before preparing a proposal.');return
    estimate=sources['estimation'];analysis=sources['analysis']
    if estimate.get('contract_version')!='delivery-estimate-v2':
        st.info('Review and save the delivery estimate before continuing.');return
    bundle=saved['result'].get('proposal')
    setup,review=st.tabs(['Prepare proposal','Review & export'],key='proposal_view',on_change='rerun',bind='query-params')
    with setup:
        st.caption('Check the client-facing task copy below. Remove private planning notes and keep only the work you intend to offer.')
        old_context=bundle.get('context',{}) if bundle else {}
        same_source=bool(bundle and old_context.get('references')==refs)
        task_copy=old_context['tasks'] if same_source else estimate['plan']['tasks']
        rows=[{'Task':t['title'],'Scope':t['description'],'Deliverables':'\n'.join(t['deliverables'])} for t in task_copy]
        pool={}
        for item in sources.get('retrieval',[]):
            for candidate in item['candidates']:pool[candidate['chunk_id']]=candidate
        facts=[];seen=set()
        # Only already-cited matching excerpts are offered for background claims.
        for match in sources['matching'].get('requirements',[]):
            for e in match.get('evidence',[]):
                if e['chunk_id'] in pool and (e['chunk_id'],e['quote']) not in seen:
                    seen.add((e['chunk_id'],e['quote']))
                    facts.append({'id':f'fact-{len(facts)+1}','chunk_id':e['chunk_id'],'quote':e['quote']})
        details=bundle.get('details',{}) if bundle else {}
        default_name=details.get('freelancer_name','')
        if not default_name.strip():
            try:
                profile,_=load_profile(saved['workspace'])
                default_name=profile.display_name
            except (ValueError,OSError):
                default_name=''
        key=f"proposal_setup_{saved['run_id']}_{refs['estimation_revision']}"
        with st.container():
            freelancer=st.text_input('Freelancer name',default_name,
                help='Your name as it should appear in the proposal and signature. You can edit the profile suggestion.',key=key+'_name')
            client=st.text_input('Client name (optional)',details.get('client_name',''),key=key+'_client')
            day=st.date_input('Proposal date',datetime.fromisoformat(details['proposal_date']).date() if details.get('proposal_date') else datetime.now(ZoneInfo('Africa/Cairo')).date(),key=key+'_date')
            schedule=st.text_input('Client-facing delivery schedule (optional)',details.get('delivery_schedule',''),
                help='Enter confirmed delivery dates or a working-day schedule. Blank means dates are still to be agreed; the estimated effort remains in the proposal.',key=key+'_schedule')
            title=st.text_input('Proposal title',old_context.get('title',analysis['title']),key=key+'_title')
            objective=st.text_area('Project objective',old_context.get('objective',analysis['summary']),key=key+'_objective')
            edited=st.data_editor(rows,hide_index=True,width='stretch',num_rows='fixed',key=key+'_tasks')
            optional=optional_task_outputs([{'title':r['Task'],'deliverables':lines(r['Deliverables'])} for r in edited])
            if optional:
                st.warning('Optional deliverables are present in the selected scope: '+'; '.join(optional)+'. Remove them from the task table unless you intend to offer them; they are not automatically client requirements.')
            selected=st.multiselect('Approved experience to mention (optional)',list(range(len(facts))),
                default=[i for i,f in enumerate(facts) if any(f['chunk_id']==x['chunk_id'] and f['quote']==x['quote'] for x in old_context.get('selected_experience_facts',[]))],
                format_func=lambda i:facts[i]['quote'],help='Selected excerpts appear verbatim. Leave empty to omit the background section.',key=key+'_experience')
            assumptions=st.text_area('Client-facing assumptions (one per line)','\n'.join(old_context.get('assumptions',[])),key=key+'_assumptions')
            exclusions=st.text_area('Excluded scope and costs (one per line)','\n'.join(old_context.get('exclusions',[])),key=key+'_exclusions')
            questions=st.text_area('Points to confirm with the client (one per line)','\n'.join(old_context.get('questions_for_client',[])),key=key+'_questions')
            old_pricing=old_context.get('pricing',{}) if same_source else {}
            suggested_total,cost_range=estimate_quote(estimate)
            st.subheader('Payment milestones')
            st.caption('Review the suggested delivery stages and their amounts before including them in your financial proposal.')
            total=st.number_input('Project quote (USD)',min_value=0.0,max_value=100000000.0,
                value=float(old_pricing.get('total_usd') or suggested_total or 0),step=10.0,key=key+'_quote')
            if cost_range:
                st.caption(f"Estimate range: USD {cost_range['min']:,.2f}–{cost_range['max']:,.2f}. The initial quote suggestion is its midpoint; edit it before approval.")
            else:
                st.caption('No price was set in the estimate. Enter a project quote to calculate suggested milestone amounts; no hourly rate is required.')
            milestones=[]
            try:
                task_suggestions=[{**t,'title':edited[i]['Task']} for i,t in enumerate(estimate['plan']['tasks'])]
                if old_pricing.get('milestones') and Decimal(str(total))==Decimal(str(old_pricing['total_usd'])):
                    proposed=old_pricing['milestones']
                else:proposed=suggest_milestones(task_suggestions,total)
                payment_rows=[{'Milestone':m['title'],'Amount (USD)':float(m['amount_usd']) if m['amount_usd'] is not None else None} for m in proposed]
                # Rebalance only after the quote/source changes. Normal reruns
                # keep edits to the same table, including custom milestones.
                seed=sha256(json.dumps(payment_rows,sort_keys=True).encode()).hexdigest()[:12]
                milestones=st.data_editor(payment_rows,num_rows='dynamic',hide_index=True,width='stretch',key=key+'_milestones_'+seed)
                st.caption('Suggested stages follow your delivery tasks. Amounts share the quote in proportion to midpoint task effort and add up exactly, rounded to cents. Edit or combine stages. Changing the quote refreshes the suggested split. No deposit or payment dates are assumed.')
                if total<=0:st.caption('Stage names are available now. Enter a project quote to fill their amounts and enable the financial proposal. You can still prepare the technical draft.')
            except ValueError as exc:st.error(str(exc))
            payment=st.text_area('Payment terms (optional)',details.get('payment_terms',''),key=key+'_payment',
                help='Include the payment method and when each milestone payment becomes due. No deposit or payment timing is assumed.')
            if payment.strip() and payment_timing_missing(payment):
                st.info('This specifies a payment method only. Add when each milestone payment is due, or the financial proposal will mark its timing as still to be agreed.')
            revisions=st.text_area('Agreed revision terms (optional)',details.get('revision_terms',''),key=key+'_revisions')
            validity=st.text_input('Offer validity (optional)',details.get('validity',''),key=key+'_validity')
            ready=st.checkbox('I reviewed the client-facing scope and am ready to offer this work.',key=key+'_ready')
            create=st.button('Generate proposal draft',type='primary',key=key+'_generate')
        if create:
            if not ready:st.error('Review the scope and confirm you are ready to offer this work.')
            elif not freelancer.strip():st.error('Enter your name in Freelancer name before generating the proposal.')
            elif not title.strip():st.error('Enter a proposal title before generating the proposal.')
            elif not objective.strip():st.error('Enter the project objective before generating the proposal.')
            else:
                try:
                    selection={'title':title,'objective':objective,'tasks':[
                        {'task_index':i,'title':r['Task'],'description':r['Scope'],'deliverables':lines(r['Deliverables'])} for i,r in enumerate(edited)],
                        'assumptions':lines(assumptions),'exclusions':lines(exclusions),'questions_for_client':lines(questions)}
                    check_client_text(str(selection))
                    pricing={'method':'milestones' if total>0 else 'unpriced'}
                    if pricing['method']!='unpriced':pricing['total_usd']=str(total)
                    if pricing['method']=='milestones':
                        pricing['milestones']=[{'title':r['Milestone'],'amount_usd':str(r['Amount (USD)']),
                            'task_indices':[i for i,t in enumerate(edited) if t['Task']==r['Milestone']] or list(range(len(edited)))} for r in milestones if r['Milestone'] or r['Amount (USD)']]
                    context=prepare_proposal_context(refs,analysis,estimate,selection,pricing,
                        selected_facts=[facts[i] for i in selected],retrieval=sources.get('retrieval',[]))
                    info=ProposalDetails(freelancer_name=freelancer,client_name=client,proposal_date=day,
                        payment_terms=payment,revision_terms=revisions,validity=validity,delivery_schedule=schedule)
                    with st.spinner('Preparing your proposal and checking its client-facing content…'):
                        settings=model_settings()
                        state=build_pipeline(settings,services={
                            'proposal':lambda current:{'proposal':make_bundle(context,info,generate_copy(settings,context))},
                            'reviewer':lambda current:{'review':review_bundle(settings,current['proposal'])}
                            }).invoke({'action':'propose',**{key:sources[key] for key in ['analysis','matching','estimation']},
                                'proposal_context':context.model_dump(mode='json'),'proposal_details':info.model_dump(mode='json')})
                        generated=state['proposal']
                    revision=save_proposal(saved['workspace'],saved['run_id'],generated,saved.get('proposal_revision',0))
                    saved['result']['proposal']=generated;saved['proposal_revision']=revision;bundle=generated
                    saved.pop('review_error',None)
                    if state.get('review_error'):saved['review_error']=state['review_error']
                    elif state.get('review'):
                        try:
                            saved['review_revision']=save_review(saved['workspace'],saved['run_id'],state['review'],revision)
                            saved['result']['review']=state['review']
                        except (ValueError,OSError):saved['review_error']='Your proposal was saved, but its review could not be saved. Run the reviewer again.'
                    st.success('Draft saved. Open Review & export to edit and approve it.')
                except ValidationError:
                    st.error('Check the required proposal fields, task deliverables and pricing. Milestone payments must equal the project total. Your saved proposal has not changed.')
                except (ValueError,OSError,ProviderError) as exc:st.error(str(exc))
    with review:
        if not bundle:
            st.info('Prepare a proposal draft first.');return
        if bundle['context']['references']!=refs:
            st.warning('This proposal uses an earlier estimate. Generate a refreshed draft; the old copy is retained.');return
        try:c,d,draft=validate_bundle(bundle)
        except ValueError:
            st.error('This draft needs to be generated again.');return
        st.caption(f"Saved proposal revision {saved.get('proposal_revision',0)} · {bundle['approval_status'].capitalize()}")
        render_agent_review(saved,bundle,sources)
        with st.form(f"proposal_review_{saved['run_id']}_{saved.get('proposal_revision',0)}"):
            technical=st.text_area('Technical proposal — editable',draft.technical_text,height=550)
            st.caption('Check every claim and commitment. Background excerpts are sourced, but generated wording still needs your review.')
            revised_total=None;revised_milestones=None;revised_payment=d.payment_terms
            if c.pricing.method!='unpriced':
                st.text(financial_text(c,d))
                revised_total=st.number_input('Reviewed project quote (USD)',min_value=0.01,max_value=100000000.0,value=float(c.pricing.total_usd))
                if c.pricing.milestones:
                    revised_milestones=st.data_editor([{'Milestone':m.title,'Amount (USD)':float(m.amount_usd)} for m in c.pricing.milestones],
                        num_rows='fixed',hide_index=True,width='stretch',key=f"review_payments_{saved['run_id']}_{saved.get('proposal_revision',0)}")
                revised_payment=st.text_area('Reviewed payment terms',d.payment_terms,
                    help='Include the payment method and when each milestone payment is due.')
                if payment_timing_missing(d.payment_terms):st.info('Payment timing is not yet specified; no deposit or due date has been assumed.')
            else:st.info('Financial proposal is unavailable until a project price is set in Prepare proposal.')
            approve=st.checkbox('I reviewed the scope, experience claims, timeline, price and terms and approve this copy for export.')
            submit=st.form_submit_button('Save reviewed proposal',type='primary')
        if submit:
            try:
                updated=copy.deepcopy(bundle);updated['draft']['technical_text']=technical
                if revised_total is not None:
                    updated['context']['pricing']['total_usd']=str(revised_total)
                    if revised_milestones is not None:
                        for old,row in zip(updated['context']['pricing']['milestones'],revised_milestones):
                            old.update(title=row['Milestone'],amount_usd=str(row['Amount (USD)']))
                    updated['draft']['financial_details']=copy.deepcopy(updated['context']['pricing'])
                    updated['details']['payment_terms']=revised_payment
                updated=build_pipeline(None).invoke({'action':'approve',
                    **{key:sources[key] for key in ['analysis','matching','estimation']},
                    'proposal':updated,'human_approved':approve})['proposal']
                revision=save_proposal(saved['workspace'],saved['run_id'],updated,saved.get('proposal_revision',0))
                saved['result']['proposal']=updated;saved['proposal_revision']=revision
                st.success('Reviewed proposal saved.');st.rerun()
            except ValidationError:
                st.error('Check the proposal text and payment amounts. Milestone payments must equal the project total. Your saved proposal has not changed.')
            except (ValueError,OSError) as exc:st.error(str(exc))
        if bundle['approval_status']=='approved':
            try:
                approved=fresh_proposal(saved['workspace'],saved['run_id'],saved['proposal_revision'])
                for kind in ['technical','financial']:
                    if kind=='financial' and c.pricing.method=='unpriced':continue
                    a,b=st.columns(2)
                    a.download_button(f'Download {kind} Word',export_docx(approved,kind),file_name=f'{kind}-proposal.docx',
                        mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
                    b.download_button(f'Download {kind} PDF',export_pdf(approved,kind),file_name=f'{kind}-proposal.pdf',mime='application/pdf')
            except (ValueError,OSError,ImportError) as exc:st.error(str(exc))
