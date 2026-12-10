import streamlit as st
from assistant_core.database import database_url
from assistant_core.profile import load_profile
from assistant_core.rag import build_index,index_status
from assistant_core.schemas import capability_requirements
from assistant_core.matching import RUBRIC_VERSION
from assistant_core.access import require_workspace


def render_index(workspace):
    st.subheader("Evidence index")
    st.caption("Index approved CV text and reviewed projects for job matching. English sources are supported in this first version. Embeddings run locally on CPU.")
    if not database_url():
        st.info("Set up PostgreSQL before building an evidence index.")
        return
    try:
        _, revision = load_profile(workspace)
        status = index_status(workspace)
        if status:
            st.write(f"{status[2]} chunks · profile version {status[0]}")
            if status[0] != revision:
                st.warning("Your profile has changed. Rebuild the index before matching.")
            else:
                st.success("Evidence index is up to date.")
        else:
            st.info("No evidence index yet. Approve your CV or review a project, then build it.")
        if st.button("Build / refresh evidence index", key=f"index_{workspace}"):
            with st.spinner("Building source chunks and local embeddings… First use downloads a small model."):
                result = build_index(workspace)
            st.success(f"Indexed {result['documents']} documents into {result['chunks']} chunks.")
    except (OSError,ValueError) as exc:
        st.error(str(exc))


def render_match(saved, *, compact=False):
    require_workspace(saved['workspace'])
    result = saved["result"]
    if "matching" not in result:
        return
    st.subheader("Your fit, backed by evidence")
    st.caption(f"{'Synthetic demo' if saved['workspace']=='demo' else 'Your profile'} · profile version {saved['profile_revision']} · run {saved['run_id'][:8]}")
    try:
        _, current = load_profile(saved["workspace"])
        if current != saved["profile_revision"]:
            st.warning("This assessment uses an older profile version. Rebuild the index and analyze again.")
    except (OSError,ValueError):
        st.warning("Could not check whether the profile has changed.")
    match = result["matching"]
    if "grounding_review" not in match:
        st.info("This saved result predates the additional evidence review. Analyze again to refresh it.")
    elif match["grounding_review"].get("rubric_version") != RUBRIC_VERSION:
        st.info("Assessment rules have changed. Analyze again to apply the current evidence checks.")
    modern=bool(match.get('scoring'))
    if modern:
        direct,related=st.columns(2)
        direct.metric('Direct evidence coverage',f"{match['score']}%" if match['score'] is not None else 'Not assessable')
        related.metric('Including transferable evidence',f"{match['related_coverage_score']}%" if match['related_coverage_score'] is not None else 'Not assessable')
        st.caption('The second score includes related work or explicitly self-reported related knowledge at half credit. A listed skill is not proof of project delivery. These are scoring conventions, not measured readiness or skill-test results.')
    else:
        st.metric("Evidence coverage", f"{match['score']}%" if match["score"] is not None else "Not assessable")
    if modern:
        with st.expander('How coverage is calculated'):
            st.caption('Requirements are weighted by their importance in the project. Evidence judgments remain separate from importance. Direct evidence receives full credit, partial evidence half credit; the second score also counts transferable evidence at half credit. These conventions do not measure readiness or acceptance probability.')
    else:
        st.caption(match["rubric"])
    st.caption("Not documented means no qualifying evidence was found in the retrieved profile excerpts; it does not prove inability. Transferable means related work or knowledge is evidenced, while requested work still needs confirmation.")
    st.info("Requirement coverage does not guarantee readiness or acceptance. A missing critical requirement may outweigh the overall score. Review gaps before estimating delivery or quoting.")
    sources = {c["chunk_id"]:c for item in result["retrieval"] for c in item["candidates"]}
    requirements = capability_requirements(result["analysis"])
    conditions=[r for r in requirements if r.get('assessment_role','work') in {'handover','delivery_term'}]
    if conditions:
        with st.expander('Delivery conditions · included in planning'):
            st.caption('These remain project obligations. They are not scored as past experience or reported as skill gaps.')
            for condition in conditions:
                st.write('• '+condition['description'])
    bases={item['requirement_index']:item['basis'] for item in match.get('transfer_review',{}).get('related_bases',[])}
    decisions={item['requirement_index']:item for item in match.get('priority_review',{}).get('decisions',[])}
    if modern:
        st.table([{'Requirement':requirements[item['requirement_index']]['description'],
                       'Evidence':{'supported':'Direct','partial':'Partial direct','transferable':'Transferable','missing':'Not documented'}[item['status']]}
                      for item in match['requirements']])
        if match.get('essential_unverified'):
            st.warning('One or more core requirements are not fully evidenced. Review their gaps individually; the overall score does not override them.')
        if match.get('mandatory_unverified'):
            st.warning('An explicit client gate is not fully evidenced. The overall score does not establish that this gate is met; confirm it before applying.')
    for item in match["requirements"]:
        label={'supported':'DIRECT','partial':'PARTIAL DIRECT','transferable':'TRANSFERABLE','missing':'NOT DOCUMENTED'}[item['status']] if modern else item['status'].upper()
        with st.expander(f"{label} · {requirements[item['requirement_index']]['description']}",expanded=not compact):
            decision=decisions.get(item['requirement_index'])
            if decision and decision.get('suggestion',{}):
                if decision['suggestion']['mandatory_quote']:
                    st.write('Explicit client gate: '+decision['suggestion']['mandatory_quote'])
            if bases.get(item['requirement_index'])=='self_reported':
                st.caption('Self-reported knowledge · This comes from a listed skill, not demonstrated project delivery.')
            st.write(item["explanation"])
            for part in item.get("covered_parts", []):
                st.write("Evidence supports: "+part)
            for gap in item["gaps"]:
                st.write("Gap: "+gap)
            for part in item.get('transferable_parts',[]):
                st.write('Related evidence: '+part)
            for evidence in item["evidence"]:
                source = sources[evidence["chunk_id"]]
                st.caption(f"{source['metadata']['title']} · chunk {evidence['chunk_id']}")
                st.text(evidence["quote"])
