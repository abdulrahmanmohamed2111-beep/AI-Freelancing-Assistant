"""Account-scoped proposal versions, tied to fresh upstream revisions."""
from psycopg.types.json import Jsonb
from assistant_core import database
from assistant_core.access import require_workspace
from assistant_core.proposal_contracts import StageReferences,prepare_proposal_context
from assistant_core.proposal import validate_bundle

def _sources(db,workspace,run_id):
    row=db.execute('''SELECT r.job_id,r.job_version,r.profile_revision,r.status,p.revision,j.version
        FROM workflow_runs r JOIN profiles p ON p.workspace_id=r.workspace_id
        JOIN jobs j ON j.workspace_id=r.workspace_id AND j.id=r.job_id
        WHERE r.workspace_id=%s AND r.id=%s FOR UPDATE OF r''',(workspace,run_id)).fetchone()
    if not row or row[3]=='stale' or row[2]!=row[4] or row[1]!=row[5]:
        raise ValueError('The profile or job changed. Refresh the workflow before preparing this proposal.')
    stages=db.execute('''SELECT DISTINCT ON (stage) stage,revision,output FROM stage_results
        WHERE workspace_id=%s AND run_id=%s AND stage IN ('analysis','matching','retrieval','estimation')
        ORDER BY stage,revision DESC''',(workspace,run_id)).fetchall()
    latest={s[0]:(s[1],s[2]) for s in stages}
    if not {'analysis','matching','estimation'}<=latest.keys():
        raise ValueError('Save the analysis, matching and estimate before preparing a proposal.')
    refs=StageReferences(workspace_id=workspace,job_id=row[0],run_id=run_id,job_version=row[1],profile_revision=row[2],
        analysis_revision=latest['analysis'][0],matching_revision=latest['matching'][0],estimation_revision=latest['estimation'][0])
    return refs,latest

def proposal_sources(workspace,run_id):
    require_workspace(workspace)
    with database.connection() as db:
        db.execute('SELECT id FROM workspaces WHERE id=%s FOR UPDATE',(workspace,))
        refs,stages=_sources(db,workspace,run_id)
    return refs.model_dump(),{stage:value[1] for stage,value in stages.items()}

def save_proposal(workspace,run_id,bundle,expected_revision=0):
    require_workspace(workspace)
    context,details,draft=validate_bundle(bundle)
    if context.references.workspace_id!=workspace or context.references.run_id!=run_id:
        raise ValueError('The proposal does not belong to this workflow.')
    with database.connection() as db:
        db.execute('SELECT id FROM workspaces WHERE id=%s FOR UPDATE',(workspace,))
        refs,stages=_sources(db,workspace,run_id)
        if refs!=context.references:
            raise ValueError('The source estimate changed. Prepare a new proposal against its latest revision.')
        # Rebuild derived numbers and validate selected facts from stored sources,
        # rather than trusting values supplied in a browser/session bundle.
        selection={k:getattr(context,k) for k in ['title','objective','assumptions','exclusions','questions_for_client']}
        selection['tasks']=[{k:t.model_dump()[k] for k in ['task_index','title','description','deliverables']} for t in context.tasks]
        canonical=prepare_proposal_context(refs,stages['analysis'][1],stages['estimation'][1],selection,
            context.pricing,selected_facts=[f.model_dump() for f in context.selected_experience_facts],
            retrieval=stages.get('retrieval',(0,[]))[1])
        if canonical!=context:
            raise ValueError('Proposal numbers must match the saved estimate.')
        current=db.execute("SELECT coalesce(max(revision),0) FROM stage_results WHERE workspace_id=%s AND run_id=%s AND stage='proposal'",(workspace,run_id)).fetchone()[0]
        if current!=expected_revision:
            raise ValueError('The proposal changed in another session. Reopen the saved workflow.')
        revision=current+1
        db.execute("UPDATE proposals SET approval_status='stale' WHERE workspace_id=%s AND run_id=%s",(workspace,run_id))
        db.execute('''INSERT INTO proposals(workspace_id,run_id,id,revision,technical_text,financial_details,approval_status)
            VALUES (%s,%s,%s,%s,%s,%s,%s)''',(workspace,run_id,run_id,revision,draft.technical_text,
                Jsonb(draft.financial_details.model_dump(mode='json')),bundle['approval_status']))
        db.execute('''INSERT INTO stage_results(workspace_id,run_id,stage,revision,input_refs,output)
            VALUES (%s,%s,'proposal',%s,%s,%s)''',(workspace,run_id,revision,Jsonb(refs.model_dump()),Jsonb(bundle)))
    return revision

def fresh_proposal(workspace,run_id,revision):
    require_workspace(workspace)
    with database.connection() as db:
        db.execute('SELECT id FROM workspaces WHERE id=%s FOR UPDATE',(workspace,))
        refs,_=_sources(db,workspace,run_id)
        row=db.execute('''SELECT s.revision,s.output,p.approval_status FROM stage_results s
            JOIN proposals p ON p.workspace_id=s.workspace_id AND p.run_id=s.run_id AND p.revision=s.revision
            WHERE s.workspace_id=%s AND s.run_id=%s AND s.stage='proposal'
            ORDER BY s.revision DESC LIMIT 1''',(workspace,run_id)).fetchone()
    if not row or row[0]!=revision or row[2]!='approved' or row[1].get('approval_status')!='approved':
        raise ValueError('Approve and save the current proposal before exporting.')
    context,_,_=validate_bundle(row[1])
    if context.references!=refs:
        raise ValueError('This proposal uses an earlier estimate. Generate a refreshed proposal.')
    return row[1]


def save_review(workspace,run_id,report,expected_proposal_revision):
    """Append an account-scoped review of exactly the current saved client copy."""
    from assistant_core.reviewer import ReviewReport,review_current,validate_review
    require_workspace(workspace)
    checked=ReviewReport.model_validate(report)
    with database.connection() as db:
        db.execute('SELECT id FROM workspaces WHERE id=%s FOR UPDATE',(workspace,))
        refs,_=_sources(db,workspace,run_id)
        row=db.execute("SELECT revision,output FROM stage_results WHERE workspace_id=%s AND run_id=%s AND stage='proposal' ORDER BY revision DESC LIMIT 1",(workspace,run_id)).fetchone()
        if not row or row[0]!=expected_proposal_revision or checked.references!=refs or not review_current(report,row[1]):
            raise ValueError('The proposal or its sources changed. Review the latest saved copy again.')
        validate_review(checked.model_dump(include={'summary','coverage','issues'}),row[1])
        current=db.execute("SELECT coalesce(max(revision),0) FROM stage_results WHERE workspace_id=%s AND run_id=%s AND stage='review'",(workspace,run_id)).fetchone()[0]
        revision=current+1
        inputs={**refs.model_dump(),'proposal_revision':row[0],'proposal_fingerprint':checked.proposal_fingerprint}
        db.execute("INSERT INTO stage_results(workspace_id,run_id,stage,revision,input_refs,output) VALUES (%s,%s,'review',%s,%s,%s)",
            (workspace,run_id,revision,Jsonb(inputs),Jsonb(checked.model_dump(mode='json'))))
    return revision
