"""Allowlisted server-side progress checkpoint, scoped to a revocable session."""
import json
from hashlib import sha256
from psycopg.types.json import Jsonb
from assistant_core import database
from assistant_core.access import require_workspace

PAGES={'Opportunity workspace','My profile','Saved opportunities'}
STAGES={'Intake','Analysis','Matching','Estimation','Proposal'}

def load_checkpoint(token,principal):
    require_workspace(principal.workspace_id)
    if not token or not database.database_url():return {}
    with database.connection() as db:
        row=db.execute('''SELECT s.ui_state FROM account_sessions s JOIN accounts a ON a.id=s.account_id
            WHERE s.token_hash=%s AND a.id=%s AND a.workspace_id=%s AND NOT a.disabled AND s.expires_at>now()''',
            (sha256(token.encode()).hexdigest(),principal.account_id,principal.workspace_id)).fetchone()
    return row[0] if row and isinstance(row[0],dict) else {}

def save_checkpoint(token,principal,state):
    require_workspace(principal.workspace_id)
    if not token or not database.database_url():return
    # This function only accepts state produced by checkpoint_payload below.
    if set(state)-{'page','stage','run_id','analysis_draft','job_description','proposal_view'}:
        raise ValueError('Unexpected session checkpoint fields.')
    if state.get('page') not in PAGES or state.get('stage') not in STAGES:
        raise ValueError('Invalid session route.')
    if len(json.dumps(state))>300000:raise ValueError('The workspace draft is too large to checkpoint.')
    with database.connection() as db:
        db.execute('''UPDATE account_sessions s SET ui_state=%s FROM accounts a
            WHERE s.account_id=a.id AND s.token_hash=%s AND a.id=%s AND a.workspace_id=%s
              AND NOT a.disabled AND s.expires_at>now()''',
            (Jsonb(state),sha256(token.encode()).hexdigest(),principal.account_id,principal.workspace_id))

def checkpoint_payload(state,workspace):
    page=state.get('workspace_page','Opportunity workspace')
    stage=state.get('opportunity_stage','Intake')
    payload={'page':page if page in PAGES else 'Opportunity workspace','stage':stage if stage in STAGES else 'Intake'}
    tab=state.get('proposal_view')
    if tab in {'Prepare proposal','Review & export'}:payload['proposal_view']=tab
    saved=state.get('analysis_result')
    if saved and saved.get('workspace')==workspace and saved.get('origin')=='live_service':
        if saved.get('run_id'):
            payload['run_id']=saved['run_id']
        elif saved.get('result',{}).get('analysis'):
            # Only pre-matching accepted job analysis. No CV upload drafts,
            # passwords, raw provider responses or private widget state.
            payload['analysis_draft']={'job':saved['job'],'analysis':saved['result']['analysis']}
    job=state.get('job_description')
    if isinstance(job,str):payload['job_description']=job[:20000]
    return payload
