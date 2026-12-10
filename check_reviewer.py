"""Rollback-only PostgreSQL review persistence checks; synthetic fixtures, no LLM."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import copy,sys
from psycopg.types.json import Jsonb

sys.path.insert(0,str(Path(__file__).parent/'tests'))
from test_proposal_agent import fixture
from test_reviewer import report_for
from assistant_core import database
from assistant_core.proposal_store import save_proposal,save_review,fresh_proposal
from assistant_core.runs import load_run
from assistant_core.access import account_scope,Principal,AccessDenied


def expect_error(call):
    try:call()
    except ValueError:return
    raise AssertionError('A stale review was accepted.')


def main():
    _,b,a,e=fixture();b['context']['references']['workspace_id']='personal'
    b['draft']['references']['workspace_id']='personal'
    with database.connection() as db:
        with db.transaction(force_rollback=True):
            for table in ['workspaces','profiles','jobs','workflow_runs','stage_results','proposals']:
                db.execute(f'CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING ALL) ON COMMIT DROP')
            db.execute('SET LOCAL search_path=pg_temp,public')
            db.execute("INSERT INTO workspaces(id,synthetic) VALUES ('personal',true)")
            db.execute("INSERT INTO profiles(workspace_id,payload,revision) VALUES ('personal','{}',2)")
            db.execute("INSERT INTO jobs(workspace_id,id,description,description_hash) VALUES ('personal','synthetic-job','Synthetic API job','synthetic-review-test')")
            db.execute("INSERT INTO workflow_runs(workspace_id,id,job_id,job_version,profile_revision,status) VALUES ('personal','synthetic-run','synthetic-job',1,2,'completed')")
            for stage,output in [('analysis',a),('matching',{'score':0,'requirements':[]}),('retrieval',[]),('estimation',e)]:
                db.execute("INSERT INTO stage_results(workspace_id,run_id,stage,revision,input_refs,output) VALUES ('personal','synthetic-run',%s,1,'{}',%s)",(stage,Jsonb(output)))
            @contextmanager
            def shared():yield db
            with patch.object(database,'connection',shared):
                r1=save_proposal('personal','synthetic-run',b)
                review=report_for(b);rr=save_review('personal','synthetic-run',review,r1)
                loaded=load_run('personal','synthetic-run')
                assert loaded['result']['review']==review and loaded['review_revision']==rr
                expect_error(lambda:save_review('personal','synthetic-run',review,r1+1))
                approved=copy.deepcopy(b);approved['approval_status']='approved'
                r2=save_proposal('personal','synthetic-run',approved,r1)
                save_review('personal','synthetic-run',review,r2)
                assert fresh_proposal('personal','synthetic-run',r2)==approved
                edited=copy.deepcopy(approved);edited['draft']['technical_text']+='\nA user edit.'
                r3=save_proposal('personal','synthetic-run',edited,r2)
                expect_error(lambda:save_review('personal','synthetic-run',review,r3))
                tampered=report_for(edited);tampered['coverage'][0]['quote']='Invented quote'
                expect_error(lambda:save_review('personal','synthetic-run',tampered,r3))
                with account_scope(Principal('synthetic-other','synthetic-other','user:synthetic-other')):
                    try:save_review('personal','synthetic-run',review,r3)
                    except AccessDenied:pass
                    else:raise AssertionError('Cross-account review write accepted.')
                db.execute("UPDATE profiles SET revision=3 WHERE workspace_id='personal'")
                expect_error(lambda:save_review('personal','synthetic-run',report_for(edited),r3))
        assert not db.execute("SELECT 1 FROM public.workflow_runs WHERE id='synthetic-run'").fetchone()
    print('PASS review save/load, approval-only freshness, edited/stale/tampered rejection and account ownership. All synthetic writes rolled back; no LLM calls.')

if __name__=='__main__':main()
