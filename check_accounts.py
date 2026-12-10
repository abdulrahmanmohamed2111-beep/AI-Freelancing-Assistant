"""Real PostgreSQL ownership checks; all test writes roll back, no model calls."""
from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4
import json

from assistant_core import auth,database,embeddings
from assistant_core.access import account_scope,AccessDenied
from assistant_core.profile import Profile,load_profile,save_profile
from assistant_core.rag import build_index,retrieve
from assistant_core.runs import persist_match,save_estimation,list_runs,load_run
from assistant_core.estimation import EstimatePlan,EstimateInputs,calculate
from manage_accounts import claim_legacy_profile


def main():
    checks=[]
    def check(name,condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
    def rejected(name,operation):
        try:
            operation()
        except ValueError:
            checks.append(name)
            return
        raise AssertionError(name)

    with database.connection() as db:
        baseline=db.execute('SELECT workspace_id,revision,md5(payload::text) FROM profiles ORDER BY workspace_id').fetchall()
        baseline_accounts=db.execute('SELECT count(*) FROM accounts').fetchone()[0]
        with db.transaction(force_rollback=True):
            @contextmanager
            def shared():
                yield db
            with patch.object(database,'connection',shared):
                suffix=uuid4().hex[:12]
                password='Synthetic test password 2026!'
                a=auth.register('qa_a_'+suffix,password)
                b=auth.register('qa_b_'+suffix,password)
                check('new_accounts_have_distinct_workspaces',a.workspace_id!=b.workspace_id)
                check('new_accounts_never_claim_personal',a.workspace_id!='personal' and b.workspace_id!='personal')
                token_a=auth.sign_in(a.username,password)
                token_b=auth.sign_in(b.username,password)
                check('login_resolves_own_identity',auth.session_principal(token_a)==a and auth.session_principal(token_b)==b)
                stored=db.execute('SELECT token_hash FROM account_sessions WHERE account_id=%s',(a.account_id,)).fetchone()[0]
                check('raw_session_token_not_stored',stored!=token_a and len(stored)==64)
                for i in range(5):
                    rejected('wrong_password_rejected_'+str(i),lambda:auth.sign_in(b.username,'not the password'))
                rejected('login_throttle_persists',lambda:auth.sign_in(b.username,password))
                db.execute('DELETE FROM login_attempts WHERE account_key=%s',(__import__('hashlib').sha256(b.username.encode()).hexdigest(),))
                check('login_throttle_can_expire',auth.sign_in(b.username,password) is not None)

                vector=[1.0]+[0.0]*383
                analysis={'title':'Synthetic isolation job','summary':'Test only','requirements':[
                    {'description':'Use Python','kind':'explicit','category':'capability','evidence_quote':'Use Python'}],
                    'tasks':['Build API'],'missing_information':[],'budget':None,'deadline':None}
                with patch.object(embeddings,'embed_documents',side_effect=lambda texts:[vector for _ in texts]), \
                     patch.object(embeddings,'embed_query',return_value=vector):
                    for principal,marker in [(a,'OWNER_A_ONLY'),(b,'OWNER_B_ONLY')]:
                        with account_scope(principal):
                            p,revision=load_profile(principal.workspace_id)
                            check('blank_initial_profile_'+marker,not p.cv_source_text and not p.projects)
                            p.cv_source_text=marker+' Built a Python API with synthetic test data.'
                            p.cv_source_id='isolation-'+marker
                            revision=save_profile(principal.workspace_id,p,revision)
                            build_index(principal.workspace_id)
                    with account_scope(a):
                        _,revision=load_profile(a.workspace_id)
                        evidence=retrieve(a.workspace_id,analysis,revision)
                        check('rag_returns_only_account_a_sources',bool(evidence[0]['candidates']) and all('OWNER_A_ONLY' in c['content'] and 'OWNER_B_ONLY' not in c['content'] for c in evidence[0]['candidates']))
                        rejected('cannot_read_other_profile',lambda:load_profile(b.workspace_id))
                        rejected('cannot_overwrite_other_profile',lambda:save_profile(b.workspace_id,Profile(),0))
                        rejected('cannot_retrieve_other_vectors',lambda:retrieve(b.workspace_id,analysis,2))
                        result={'analysis':analysis,'retrieval':evidence,'matching':{'score':100,'requirements':[]}}
                        run=persist_match(a.workspace_id,'Use Python to build a synthetic test API.',result,revision)
                        plan=EstimatePlan(tasks=[{'title':'Synthetic API','description':'Isolated fixture only',
                            'requirement_indices':[0],'hours_min':1,'hours_max':2,'assumptions':[],
                            'deliverables':['Synthetic API output']}],assumptions=['Test scope'],risks=[],questions=[],exclusions=[],suggested_tools=[])
                        inputs=EstimateInputs(weekly_hours=10,contingency_percent=20)
                        estimate={'contract_version':'delivery-estimate-v2','plan':plan.model_dump(),
                            'inputs':inputs.model_dump(),'calculation':calculate(plan,inputs),'internal_notes':{'marker':'OWNER_A_ONLY'}}
                        save_estimation(a.workspace_id,run,estimate)
                        check('owner_lists_saved_work',any(r['id']==run for r in list_runs(a.workspace_id)))
                        restored=load_run(a.workspace_id,run)
                        check('owner_restores_latest_estimate',restored['result']['estimation']==estimate and restored['estimate_revision']==1)
                    with account_scope(b):
                        check('other_account_cannot_list_owner_runs',not list_runs(b.workspace_id))
                        rejected('foreign_run_id_hidden_in_own_workspace',lambda:load_run(b.workspace_id,run))
                        rejected('foreign_workspace_history_denied',lambda:list_runs(a.workspace_id))
                        rejected('cannot_write_estimate_to_foreign_run',lambda:save_estimation(b.workspace_id,run,estimate))
                        rejected('cannot_write_into_foreign_workspace',lambda:save_estimation(a.workspace_id,run,estimate))
                        own=retrieve(b.workspace_id,analysis,2)
                        check('rag_returns_only_account_b_sources',all('OWNER_B_ONLY' in c['content'] and 'OWNER_A_ONLY' not in c['content'] for c in own[0]['candidates']))
                auth.sign_out(token_a)
                check('logout_revokes_server_session',auth.session_principal(token_a) is None)
                db.execute('UPDATE account_sessions SET expires_at=now()-interval \'1 minute\' WHERE account_id=%s',(b.account_id,))
                check('expired_sessions_denied',auth.session_principal(token_b) is None)
                # A fresh blank account can be assigned legacy data only by local admin.
                owner=db.execute("SELECT id FROM accounts WHERE workspace_id='personal'").fetchone()
                if owner is None:
                    c=auth.register('qa_owner_'+suffix,password)
                    check('admin_can_link_legacy_without_copying_rows',claim_legacy_profile(c.username))
                    rejected('another_account_cannot_claim_existing_owner',lambda:claim_legacy_profile(a.username))
                    with account_scope(c):
                        rejected('old_session_identity_cannot_access_new_owner_workspace',lambda:load_profile('personal'))
        after=db.execute('SELECT workspace_id,revision,md5(payload::text) FROM profiles ORDER BY workspace_id').fetchall()
        check('real_profiles_unchanged_after_rollback',after==baseline)
        check('test_accounts_rolled_back',db.execute('SELECT count(*) FROM accounts').fetchone()[0]==baseline_accounts)
    print(json.dumps({'passed':True,'checks':len(checks),'details':checks,'model_calls':0,'all_test_writes_rolled_back':True},indent=2))


if __name__=='__main__':
    main()
