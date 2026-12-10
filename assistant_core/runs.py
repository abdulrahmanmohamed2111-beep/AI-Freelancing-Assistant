"""Persist a completed analysis/retrieval/matching slice and source revisions."""
from hashlib import sha256
from uuid import uuid4
from psycopg.types.json import Jsonb
from assistant_core import database
from assistant_core.access import require_workspace
from assistant_core.estimation import validate_estimation


def persist_match(workspace,job,result,profile_revision):
    require_workspace(workspace)
    digest = sha256(job.encode()).hexdigest()
    with database.connection() as db:
        db.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE",(workspace,))
        row = db.execute("SELECT revision FROM profiles WHERE workspace_id=%s",(workspace,)).fetchone()
        if not row or row[0] != profile_revision:
            raise ValueError("Profile changed during matching. Run the assessment again.")
        db.execute("INSERT INTO jobs(workspace_id,id,description,description_hash) VALUES (%s,%s,%s,%s) ON CONFLICT(workspace_id,description_hash) DO NOTHING",(workspace,str(uuid4()),job,digest))
        job_id,job_version = db.execute("SELECT id,version FROM jobs WHERE workspace_id=%s AND description_hash=%s",(workspace,digest)).fetchone()
        run_id = str(uuid4())
        db.execute("INSERT INTO workflow_runs(workspace_id,id,job_id,job_version,profile_revision,status) VALUES (%s,%s,%s,%s,%s,'completed')",(workspace,run_id,job_id,job_version,profile_revision))
        for stage,key in [("analysis","analysis"),("retrieval","retrieval"),("matching","matching")]:
            refs = {"job_id":job_id,"job_version":job_version,"profile_revision":profile_revision,"previous_stage":None if stage=="analysis" else "analysis" if stage=="retrieval" else "retrieval"}
            db.execute("INSERT INTO stage_results(workspace_id,run_id,stage,revision,input_refs,output) VALUES (%s,%s,%s,1,%s,%s)",(workspace,run_id,stage,Jsonb(refs),Jsonb(result[key])))
    return run_id


def save_estimation(workspace, run_id, output, expected_revision=0):
    require_workspace(workspace)
    """Append a version to the same run, rejecting stale runs and concurrent edits."""
    with database.connection() as db:
        db.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE",(workspace,))
        run = db.execute("SELECT profile_revision,status,job_id,job_version FROM workflow_runs WHERE workspace_id=%s AND id=%s FOR UPDATE",(workspace,run_id)).fetchone()
        if not run:
            raise ValueError("This workflow run was not found.")
        current = db.execute("SELECT revision FROM profiles WHERE workspace_id=%s",(workspace,)).fetchone()
        job = db.execute("SELECT version FROM jobs WHERE workspace_id=%s AND id=%s",(workspace,run[2])).fetchone()
        if not current or current[0]!=run[0] or run[1]=='stale' or not job or job[0]!=run[3]:
            raise ValueError("The profile or job changed. Analyze and match again before estimating.")
        match = db.execute("SELECT revision FROM stage_results WHERE workspace_id=%s AND run_id=%s AND stage='matching' ORDER BY revision DESC LIMIT 1",(workspace,run_id)).fetchone()
        if not match:
            raise ValueError("Matching must complete before estimation.")
        row = db.execute("SELECT coalesce(max(revision),0) FROM stage_results WHERE workspace_id=%s AND run_id=%s AND stage='estimation'",(workspace,run_id)).fetchone()
        if row[0] != expected_revision:
            raise ValueError("The estimate changed in another session. Reload its latest revision before saving.")
        source=db.execute("SELECT output FROM stage_results WHERE workspace_id=%s AND run_id=%s AND stage='analysis' ORDER BY revision DESC LIMIT 1",(workspace,run_id)).fetchone()
        if not source:
            raise ValueError('The source analysis is not available for this estimate.')
        output=validate_estimation(output,source[0])
        revision = row[0]+1
        refs = {"previous_stage":"matching","matching_revision":match[0],"profile_revision":run[0],"job_version":run[3]}
        db.execute("INSERT INTO stage_results(workspace_id,run_id,stage,revision,input_refs,output) VALUES (%s,%s,'estimation',%s,%s,%s)",
                   (workspace,run_id,revision,Jsonb(refs),Jsonb(output)))
        db.execute("UPDATE proposals SET approval_status='stale' WHERE workspace_id=%s AND run_id=%s",(workspace,run_id))
    return revision


def list_runs(workspace,limit=50):
    require_workspace(workspace)
    with database.connection() as db:
        rows=db.execute('''SELECT r.id,a.output->>'title',r.created_at,r.status
            FROM workflow_runs r JOIN stage_results a
              ON a.workspace_id=r.workspace_id AND a.run_id=r.id AND a.stage='analysis' AND a.revision=1
            WHERE r.workspace_id=%s ORDER BY r.created_at DESC,r.id LIMIT %s''',
            (workspace,max(1,min(int(limit),100)))).fetchall()
    return [{'id':r[0],'title':r[1] or 'Untitled opportunity','created_at':r[2],'status':r[3]} for r in rows]


def load_run(workspace,run_id):
    require_workspace(workspace)
    with database.connection() as db:
        row=db.execute('''SELECT r.profile_revision,r.status,j.description
            FROM workflow_runs r JOIN jobs j ON j.workspace_id=r.workspace_id AND j.id=r.job_id
            WHERE r.workspace_id=%s AND r.id=%s''',(workspace,run_id)).fetchone()
        if not row:
            raise ValueError('This saved opportunity is not available to your account.')
        stages=db.execute('''SELECT DISTINCT ON (stage) stage,revision,output FROM stage_results
            WHERE workspace_id=%s AND run_id=%s ORDER BY stage,revision DESC''',(workspace,run_id)).fetchall()
    outputs={s[0]:s[2] for s in stages}
    if not {'analysis','retrieval','matching'}<=outputs.keys():
        raise ValueError('This workflow is not ready to open yet.')
    saved={'workspace':workspace,'profile_revision':row[0],'run_id':run_id,
           'job':row[2],'origin':'live_service','seconds':None,'stale':row[1]=='stale',
           'result':{**outputs,'error':'','attempts':1}}
    estimate=next((s[1] for s in stages if s[0]=='estimation'),None)
    if estimate is not None:
        saved['estimate_revision']=estimate
    proposal=next((s[1] for s in stages if s[0]=='proposal'),None)
    if proposal is not None:
        saved['proposal_revision']=proposal
    review=next((s[1] for s in stages if s[0]=='review'),None)
    if review is not None:
        saved['review_revision']=review
    return saved
