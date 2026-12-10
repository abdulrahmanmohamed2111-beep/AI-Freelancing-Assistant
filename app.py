"""One opportunity, one visible workflow stage at a time."""
import json
import time
from functools import partial

import streamlit as st
from assistant_core.providers import ProviderError, generate
from assistant_core.workflow import build_graph
from assistant_core.pipeline import build_pipeline
from assistant_core.profile import load_profile
from assistant_core.rag import retrieve
from assistant_core.matching import match_requirements
from assistant_core.runs import persist_match, list_runs, load_run
from assistant_core.access import active_workspace, account_scope
from assistant_core.requirement_units import UNITS_VERSION
from assistant_core.priorities import suggest_priorities,automatic_priorities,attach_priority_decisions
from auth_ui import require_login, logout
from cv_page import model_settings
from ui import evidence_card, styles, delivery_structure
from profile_page import render_profile
from rag_ui import render_match
from estimate_ui import render_estimation
from proposal_ui import render_proposal
from resume_ui import restore_progress,remember_progress


def go_to(stage):
    st.session_state.opportunity_stage = stage


def render_intake(saved):
    st.title("Find your next opportunity.")
    st.markdown('<p class="intro">Start with the job description. Review the scope, check your fit, then plan delivery in a focused workspace.</p>', unsafe_allow_html=True)
    if saved:
        st.info("Your current results stay available until a new analysis succeeds. A new analysis starts a fresh workflow; its matching and estimate must be generated again.")
        st.button("Back to analysis", on_click=go_to, args=("Analysis",))
    entry, guide = st.columns([1.8, 1], gap="large")
    with entry, st.container(border=True):
        st.subheader("The opportunity")
        st.caption("Include requested skills, deliverables, budget and timeline when available.")
        job = st.text_area("Job description", value=saved["job"] if saved else "",
                           height=280, max_chars=20000, key="job_description",
                           placeholder="Paste the complete job description here…")
        if st.button("Analyze job", type="primary", use_container_width=True):
            try:
                with st.spinner("Understanding the scope and checking source quotes…"):
                    started = time.perf_counter()
                    settings=model_settings()
                    result = build_pipeline(settings,services={'analysis':lambda state:build_graph(partial(generate,settings)).invoke({'job_text':state['job_text']})}).invoke({'action':'analyze','job_text':job})
                    if not result['error']:
                        result['analysis']['priority_review']=suggest_priorities(model_settings(),result['analysis'],job)
                if result["error"]:
                    st.error("We couldn't produce a reliable analysis. Please try again or review the job description.")
                else:
                    st.session_state.analysis_result = {
                        "result": result, "job": job, "origin": "live_service",
                        "workspace": active_workspace(),
                        "seconds": round(time.perf_counter() - started, 2),
                    }
                    go_to("Analysis")
                    st.rerun()
            except (ValueError, ProviderError, OSError) as exc:
                st.error(str(exc))
    with guide:
        st.markdown('<div class="guide"><div class="eyebrow">Your application workflow</div>'
                    '<h3>A clear decision at every stage.</h3>'
                    '<p><strong>Analysis</strong><br>Understand the deliverables and open questions.</p>'
                    '<p><strong>Matching</strong><br>Compare requirements with your profile evidence.</p>'
                    '<p><strong>Estimation</strong><br>Plan tasks, effort and project pricing.</p>'
                    '<p><strong>Proposal</strong><br>Prepare, edit and export your technical and financial offer.</p></div>',
                    unsafe_allow_html=True)


def render_analysis(saved):
    result = saved["result"]
    analysis = result["analysis"]
    st.subheader("Understand the scope")
    st.write(analysis["summary"])
    review=analysis.get('priority_review') or {}
    complexity=review.get('complexity') if review.get('status')=='ready' else None
    if complexity:
        st.subheader('Project complexity · '+complexity['level'].title())
        st.write(complexity['reason'])
        st.caption('Provisional scope assessment, independent of your profile, matching score, delivery time and price.')
        with st.expander('Why this complexity?'):
            for factor in complexity['factors']:
                st.write(factor['explanation'])
                st.text('Source: '+factor['evidence_quote'])
            for unknown in complexity.get('unknowns',[]):
                st.write('To clarify: '+unknown)
    else:
        st.caption('Project complexity is not available for this analysis. Analyze again to refresh the scope assessment.')
    explicit = sum(r["kind"] == "explicit" for r in analysis["requirements"])
    cols = st.columns(3)
    cols[0].metric("Budget stated", analysis["budget"] or "Not specified")
    cols[1].metric("Timeline stated", analysis["deadline"] or "Not specified")
    cols[2].metric("Explicit requirements", explicit)
    st.subheader("Expected deliverables")
    st.caption("What the client should receive when the agreed work is complete.")
    deliverables = analysis.get("deliverables", [])
    if deliverables:
        for item in deliverables:
            evidence_card(item["description"], item["evidence_quote"])
    else:
        # Keep older accepted results readable without inventing new model output.
        for task in analysis["tasks"]:
            st.write("• " + task)
        if analysis["tasks"]:
            st.caption("From this analysis's requested tasks. A new analysis can provide separate, source-linked deliverables and file suggestions.")
        else:
            st.write("No concrete deliverables identified. Clarify the expected outputs with the client.")
    files = analysis.get("suggested_files", [])
    if files:
        with st.expander("Suggested delivery structure", expanded=True):
            st.caption("Implementation suggestion · File names, organization and typical file roles can be changed. Roles are inferred from conventional names. This does not add client requirements or create files.")
            delivery_structure(files)
    st.divider()
    tabs = st.tabs([f"Explicit requirements · {explicit}",
                    f"Inferred suggestions · {len(analysis['requirements']) - explicit}", "Tasks & questions"])
    for tab, kind in zip(tabs[:2], ["explicit", "inferred"]):
        with tab:
            items = [r for r in analysis["requirements"] if r["kind"] == kind]
            if not items:
                st.write("None identified.")
            for requirement in items:
                if requirement.get("category") == "constraint":
                    st.caption("Scope / constraint · excluded from experience matching")
                elif requirement.get('assessment_role') in {'handover','delivery_term'}:
                    st.caption('Delivery condition · included in planning, not experience-scored')
                evidence_card(requirement["description"], requirement["evidence_quote"])
    with tabs[2]:
        st.subheader("Requested tasks")
        for task in analysis["tasks"]:
            st.write("• " + task)
        st.subheader("Questions to clarify")
        for question in analysis["missing_information"]:
            st.write("• " + question)
        if not analysis["missing_information"]:
            st.write("No additional questions identified. Review scope before committing.")
    timing=f"Analysis completed in {saved['seconds']}s." if saved.get('seconds') is not None else "Loaded saved analysis."
    st.caption(timing+" Source quotes are checked automatically; review their meaning yourself.")
    st.download_button("Download analysis JSON", json.dumps(analysis, indent=2),
                       file_name="job-analysis.json", mime="application/json")
    st.divider()
    if "matching" in result:
        st.button("View my fit", type="primary", on_click=go_to, args=("Matching",))
    else:
        st.caption("Next: compare this scope with your approved CV and reviewed projects. Your evidence index must be up to date.")
        current_units=analysis.get('normalization_version')==UNITS_VERSION
        priorities=automatic_priorities(analysis)
        if not current_units:
            st.info('Analysis rules have changed. Edit the job description and analyze again before creating a new matching assessment. Your saved results are unchanged.')
        elif review.get('status')=='unavailable':
            st.info('The scope assessment is temporarily incomplete. Matching can continue with equal requirement weights; review the job conditions before committing.')
            if st.button('Retry scope assessment'):
                with st.spinner('Assessing project scope…'):
                    analysis['priority_review']=suggest_priorities(model_settings(),analysis,saved['job'])
                st.rerun()
        clicked=st.button("Check my fit", type="primary",disabled=not current_units)
        if clicked and current_units:
            try:
                with st.spinner("Retrieving profile evidence and reviewing your fit…"):
                    workspace = active_workspace()
                    _, revision = load_profile(workspace)
                    settings=model_settings()
                    completed = {**result,**build_pipeline(settings,services={
                        'retrieval':lambda state:{'retrieval':retrieve(workspace,state['analysis'],revision)},
                        'matching':lambda state:{'matching':attach_priority_decisions(
                            match_requirements(settings,state['analysis'],state['retrieval'],priorities=priorities),state['analysis'],priorities)}
                        }).invoke({'action':'match','analysis':analysis})}
                    # A failed generation or save leaves the accepted analysis intact.
                    run_id = persist_match(workspace, saved["job"], completed, revision)
                saved.update(result=completed, workspace=workspace, profile_revision=revision, run_id=run_id)
                go_to("Matching")
                st.rerun()
            except (ValueError, ProviderError, OSError) as exc:
                st.error(str(exc))


def render_workspace(saved):
    result = saved["result"]
    has_match = "matching" in result
    stage = st.session_state.get("opportunity_stage", "Analysis")
    if stage not in {"Analysis", "Matching", "Estimation", "Proposal"} or (stage != "Analysis" and not has_match) or (stage=='Proposal' and not result.get('estimation')):
        stage = "Analysis"
        go_to(stage)
    st.title(result["analysis"]["title"])
    st.caption("Your opportunity workspace · Review each stage, then decide what comes next.")
    if saved.get('stale'):
        st.warning('This saved workflow uses an earlier profile or job version. Start a new analysis before estimating delivery.')
    cols = st.columns(4)
    for col, name, enabled in zip(cols, ["Analysis", "Matching", "Estimation", "Proposal"],
                                   [True, has_match, has_match, bool(result.get('estimation'))]):
        with col:
            st.button(name, key="stage_" + name, disabled=not enabled,
                      type="primary" if name == stage else "secondary", use_container_width=True,
                      on_click=go_to, args=(name,))
            if name == "Analysis":
                status = "Complete"
            elif name == "Matching":
                status = "Complete" if has_match else "Review analysis first"
            elif name == "Estimation":
                status = "Complete" if "estimation" in result else "Ready to plan" if has_match else "Complete matching first"
            else:
                status = "Saved" if result.get('proposal') else "Ready to draft" if result.get('estimation') else "Save estimate first"
            st.caption(status)
    st.divider()
    if stage == "Analysis":
        render_analysis(saved)
    elif stage == "Matching":
        render_match(saved, compact=True)
        st.button("Estimate this project", type="primary", on_click=go_to, args=("Estimation",))
        st.button("Back to analysis", on_click=go_to, args=("Analysis",))
    elif stage=='Proposal':
        render_proposal(saved)
        st.button('Back to estimation',on_click=go_to,args=('Estimation',))
    else:
        render_estimation(saved)
        st.divider()
        st.button("Create proposal", disabled=not bool(result.get('estimation')),on_click=go_to,args=('Proposal',))
        st.caption("Your estimate stays available when you return to analysis or matching.")
        st.button("Back to matching", on_click=go_to, args=("Matching",))
    st.divider()
    st.button("Edit job description", on_click=go_to, args=("Intake",))


def render_application(principal):
    pending=st.session_state.pop('pending_run',None)
    if pending:
        try:
            st.session_state.analysis_result=load_run(principal.workspace_id,pending)
            st.session_state.opportunity_stage='Analysis'
            st.session_state.workspace_page='Opportunity workspace'
        except (ValueError,OSError) as exc:
            st.error(str(exc))
    with st.sidebar:
        st.markdown('<div class="brand"><span class="brand-icon">f.</span>Freelance AI</div>'
                    '<div class="eyebrow">Workspace</div>', unsafe_allow_html=True)
        page = st.selectbox("Open page", ["Opportunity workspace", "My profile", "Saved opportunities"], key="workspace_page")
        st.caption(f"Signed in as {principal.username}")
        if st.button("Sign out"):
            logout()
        st.caption("One opportunity. A clear path from scope to delivery.")
        st.divider()
        st.markdown('<div class="eyebrow">Local submission</div>'
                    '<div class="roadmap">Proposals & review <small>AVAILABLE</small></div>'
                    '<div class="roadmap">Application tracking <small>FUTURE WORK</small></div>', unsafe_allow_html=True)

    if page == "My profile":
        remember_progress(principal)
        render_profile(principal.workspace_id)
        st.stop()
    if page == 'Saved opportunities':
        remember_progress(principal)
        st.title('Pick up where you left off.')
        st.caption('Completed matching workflows and their saved estimate revisions belong to your account. Opening a result does not rerun any models.')
        try:
            runs=list_runs(principal.workspace_id)
            if not runs:
                st.info('No saved opportunities yet. Analyze a job and complete matching to save your first workflow.')
            else:
                labels={r['id']:r['title']+' · '+r['created_at'].strftime('%Y-%m-%d %H:%M UTC')+' · '+r['status'] for r in runs}
                chosen=st.selectbox('Saved opportunity',[r['id'] for r in runs],format_func=lambda value:labels[value])
                if st.button('Open workflow',type='primary'):
                    st.session_state.pending_run=chosen
                    st.rerun()
        except (ValueError,OSError) as exc:
            st.error(str(exc))
        st.stop()
    st.markdown('<div class="topline"><span>WORKSPACE &nbsp; / &nbsp; OPPORTUNITY</span>'
                '<span class="pill">YOUR WORKSPACE</span></div>', unsafe_allow_html=True)
    saved = st.session_state.get("analysis_result")
    if saved and (saved.get("origin") != "live_service" or saved.get("workspace") != principal.workspace_id):
        st.session_state.pop("analysis_result",None)
        st.session_state.pop("opportunity_stage",None)
        saved = None
    if not saved or st.session_state.get("opportunity_stage") == "Intake":
        render_intake(saved)
    else:
        render_workspace(saved)
    st.markdown('<div class="footer">FREELANCE AI &nbsp; · &nbsp; Your judgment stays in control.</div>', unsafe_allow_html=True)


st.set_page_config(page_title="Freelance AI | Opportunity workspace", page_icon="🔎", layout="wide")
styles()
principal = require_login()
with account_scope(principal):
    restore_progress(principal)
    try:
        render_application(principal)
    finally:
        remember_progress(principal)
