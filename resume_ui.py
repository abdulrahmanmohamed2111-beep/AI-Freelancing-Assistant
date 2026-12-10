import json
import streamlit as st
from assistant_core.resume import load_checkpoint,save_checkpoint,checkpoint_payload,PAGES,STAGES
from assistant_core.runs import load_run
from assistant_core.schemas import JobAnalysis

def restore_progress(principal):
    if st.session_state.get('_resume_checked'):return
    token=st.session_state.get('auth_token')
    if not token:return
    try:
        checkpoint=load_checkpoint(token,principal)
        # An account binding change clears old state before reaching this code.
        # Do not overwrite live in-session work when persistence is first enabled.
        if not st.session_state.get('analysis_result'):
            if checkpoint.get('run_id'):
                st.session_state.analysis_result=load_run(principal.workspace_id,checkpoint['run_id'])
            elif checkpoint.get('analysis_draft'):
                draft=checkpoint['analysis_draft'];JobAnalysis.model_validate(draft['analysis'])
                if not isinstance(draft['job'],str) or len(draft['job'])>20000:raise ValueError('Invalid saved job draft.')
                st.session_state.analysis_result={'workspace':principal.workspace_id,'origin':'live_service',
                    'job':draft['job'],'seconds':None,'result':{'analysis':draft['analysis'],'attempts':1,'error':''}}
            if checkpoint.get('page') in PAGES:st.session_state.workspace_page=checkpoint['page']
            if checkpoint.get('stage') in STAGES:st.session_state.opportunity_stage=checkpoint['stage']
            if 'proposal_view' not in st.query_params and checkpoint.get('proposal_view') in {'Prepare proposal','Review & export'}:
                st.session_state.proposal_view=checkpoint['proposal_view']
            if isinstance(checkpoint.get('job_description'),str):st.session_state.job_description=checkpoint['job_description'][:20000]
        st.session_state['_resume_checked']=True
        st.session_state['_resume_last']=json.dumps(checkpoint,sort_keys=True)
    except (ValueError,OSError,KeyError,TypeError):
        st.session_state['_resume_checked']=True
        st.info('Your previous workspace could not be restored. Saved opportunities remain available to your account.')

def remember_progress(principal):
    token=st.session_state.get('auth_token')
    if not token:return
    payload=checkpoint_payload(st.session_state,principal.workspace_id)
    serialized=json.dumps(payload,sort_keys=True)
    if st.session_state.get('_resume_last')==serialized:return
    try:
        save_checkpoint(token,principal,payload)
        st.session_state['_resume_last']=serialized
    except (ValueError,OSError):
        st.caption('Your saved workflow is intact. Page restoration is temporarily unavailable.')
