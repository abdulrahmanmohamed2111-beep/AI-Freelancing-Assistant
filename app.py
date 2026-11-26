import json
import time
from functools import partial

import streamlit as st

from assistant_core.providers import ProviderError, generate
from assistant_core.workflow import build_graph
from ui import evidence_card, styles
from profile_page import render_profile
from rag_ui import render_match
from estimate_ui import render_estimation
from assistant_core.profile import load_profile
from assistant_core.rag import retrieve
from assistant_core.matching import match_requirements
from assistant_core.runs import persist_match
from cv_page import model_settings

st.set_page_config(page_title="Freelance AI | Job analysis", page_icon="🔎", layout="wide")
styles()


with st.sidebar:
    st.markdown('<div class="brand"><span class="brand-icon">f.</span>Freelance AI</div>'
                '<div class="eyebrow">Workspace</div>', unsafe_allow_html=True)
    page = st.selectbox("Open page", ["Job analysis", "My profile"], key="workspace_page")
    st.markdown(
                '<div class="eyebrow">Coming next</div>'
                '<div class="roadmap">Proposals <small>PLANNED</small></div>'
                '<div class="roadmap">Applications <small>PLANNED</small></div>', unsafe_allow_html=True)
    st.divider()
    st.markdown('<div class="workspace"><strong>Your freelance workspace</strong>One opportunity at a time.</div>', unsafe_allow_html=True)

if page == "My profile":
    render_profile()
    st.stop()

st.markdown('<div class="topline"><span>WORKSPACE &nbsp; / &nbsp; JOB ANALYSIS</span><span class="pill">YOUR WORKSPACE</span></div>', unsafe_allow_html=True)
st.title("Find clarity before you apply.")
st.markdown('<p class="intro">Turn a job description into clear requirements, useful context, and the right questions to ask next.</p>'
            '<div class="steps"><strong>01 &nbsp; Add opportunity</strong><span>—</span>02 &nbsp; Analyze requirements<span>—</span>03 &nbsp; Review insights</div>', unsafe_allow_html=True)

workspace = "personal"
include_match = st.checkbox("Include evidence-based profile matching", value=False)
if include_match:
    st.caption("Build your evidence index in My profile before matching a job.")

entry, guide = st.columns([1.8, 1], gap="large")
with entry:
    with st.container(border=True):
        st.subheader("The opportunity")
        st.caption("Start with the full description. Details make the analysis more useful.")
        job = st.text_area("Job description", height=230, max_chars=20000,
                           placeholder="Paste the job description, requested skills, deliverables, budget, and timeline…")
        analyze_clicked = st.button("Analyze job", type="primary", use_container_width=True)
        st.caption("Check requirements and source quotes before making a decision.")
with guide:
    st.markdown('<div class="guide"><div class="eyebrow" style="margin-top:0">A clearer starting point</div>'
                '<h3>Know what the job really needs.</h3><p>A focused breakdown to help you decide your next step.</p>'
                '<div class="guide-item"><span class="guide-num">1</span><div><strong>Separate fact from inference</strong>See what the client asked for and what may need clarification.</div></div>'
                '<div class="guide-item"><span class="guide-num">2</span><div><strong>Trace every requirement</strong>Review the original wording behind each extracted requirement.</div></div>'
                '<div class="guide-item"><span class="guide-num">3</span><div><strong>Ask better questions</strong>Spot missing scope, delivery details, and acceptance criteria.</div></div></div>', unsafe_allow_html=True)

if analyze_clicked:
    st.session_state.pop("analysis_result", None)
    try:
        settings = model_settings()
        model_call = partial(generate, settings)
        started = time.perf_counter()
        with st.spinner("Analyzing requirements and checking evidence…"):
            if include_match:
                _, profile_revision = load_profile(workspace)
                graph = build_graph(model_call,
                    retrieve=lambda analysis: retrieve(workspace,analysis,profile_revision),
                    match=lambda analysis,evidence: match_requirements(settings,analysis,evidence))
            else:
                graph = build_graph(model_call)
            result = graph.invoke({"job_text": job})
        if result["error"]:
            st.error("We couldn't produce a reliable analysis. Please try again or review the job description.")
        else:
            st.session_state.analysis_result = {
                "result": result, "job": job, "origin":"live_service",
                "seconds": round(time.perf_counter() - started, 2),
            }
            if include_match:
                run_id = persist_match(workspace,job,result,profile_revision)
                st.session_state.analysis_result.update(workspace=workspace,profile_revision=profile_revision,run_id=run_id)
    except (ValueError, ProviderError,OSError) as exc:
        st.session_state.pop("analysis_result",None)
        st.error(str(exc))

saved = st.session_state.get("analysis_result")
same_match_selection = bool(saved) and (("matching" in saved["result"]) == include_match) and (not include_match or saved.get("workspace") == workspace)
if saved and saved["job"] == job and saved.get("origin")=="live_service" and same_match_selection:
    result = saved["result"]
    analysis = result["analysis"]
    st.divider()
    st.markdown('<div class="eyebrow">Your opportunity brief</div>', unsafe_allow_html=True)
    st.subheader(analysis["title"])
    st.write(analysis["summary"])
    cols = st.columns(3)
    cols[0].metric("Budget stated", analysis["budget"] or "Not specified")
    cols[1].metric("Timeline stated", analysis["deadline"] or "Not specified")
    cols[2].metric("Analysis attempts", result["attempts"])
    count_explicit = sum(r["kind"] == "explicit" for r in analysis["requirements"])
    count_inferred = len(analysis["requirements"]) - count_explicit
    explicit, inferred, questions = st.tabs([f"Explicit requirements · {count_explicit}", f"Inferred suggestions · {count_inferred}", "Tasks & questions"])
    for tab, kind in [(explicit, "explicit"), (inferred, "inferred")]:
        with tab:
            items = [r for r in analysis["requirements"] if r["kind"] == kind]
            if not items:
                st.write("None identified.")
            for requirement in items:
                if requirement.get("category")=="constraint":
                    st.caption("Scope / constraint · excluded from experience matching")
                evidence_card(requirement["description"], requirement["evidence_quote"])
    with questions:
        st.subheader("Requested tasks")
        for task in analysis["tasks"]:
            st.write("• " + task)
        st.subheader("Questions to clarify")
        for question in analysis["missing_information"]:
            st.write("• " + question)
    st.caption(f"Completed in {saved['seconds']}s. Source quotes are checked automatically; review their meaning yourself.")
    st.download_button("Download analysis JSON", json.dumps(analysis, indent=2),
                       file_name="job-analysis.json", mime="application/json")
    render_match(saved)
    render_estimation(saved)
else:
    st.markdown('<div class="empty"><div class="empty-icon">◎</div><strong>Your opportunity brief will appear here</strong>'
                '<p>Analyze the description to explore requirements, evidence, and open questions.</p></div>', unsafe_allow_html=True)

st.markdown('<div class="footer">FREELANCE AI &nbsp; · &nbsp; Built for thoughtful applications. &nbsp; Your judgment stays in control.</div>', unsafe_allow_html=True)
