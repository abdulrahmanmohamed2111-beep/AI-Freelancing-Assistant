"""Live local-model + actual embeddings/PostgreSQL smoke run; synthetic data rollback."""
import os,sys,json,time,copy
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
P=Path(__file__).resolve().parent;sys.path[:0]=[str(P),str(P/'tests')]
os.environ['HF_HUB_OFFLINE']='1'
from assistant_core import database
from assistant_core.profile import Profile
from assistant_core.rag import build_index,retrieve
from assistant_core.pipeline import build_pipeline
from assistant_core.matching import match_requirements
from assistant_core.priorities import suggest_priorities,automatic_priorities,attach_priority_decisions
from assistant_core.providers import Settings
from assistant_core.runs import persist_match,save_estimation,load_run
from assistant_core.proposal_contracts import prepare_proposal_context
from assistant_core.proposal_pricing import estimate_quote,suggest_milestones
from assistant_core.proposal_store import proposal_sources,save_proposal,save_review,fresh_proposal
from assistant_core.proposal_export import export_docx,export_pdf
from assistant_core.reviewer import review_bundle,review_current
from test_proposal_agent import fixture
def main():
    D=P/'data/evaluation/delivery_cycle_v1';D.mkdir(parents=True,exist_ok=True)
    OUT=D/'exports';OUT.mkdir(parents=True,exist_ok=True)
    settings=Settings('ollama','http://127.0.0.1:11434','qwen3.5:4b-q4_K_M')
    report={'model':settings.model,'synthetic':True,'checks':{}}
    def record(name,value):
     report['checks'][name]=value;(D/'results.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(name, str(value)[:180],flush=True)
    # Regression inputs do not impose job-specific production rules.
    _,base,_,_=fixture()
    base['context']['pricing'].update(method='milestones',milestones=[{'title':'Draft','amount_usd':'300.00','task_indices':[0]},{'title':'Included revision and handover','amount_usd':'100.00','task_indices':[0]}])
    base['draft']['financial_details']=copy.deepcopy(base['context']['pricing'])
    base['details']['revision_terms']='One consolidated round of in-scope client feedback is included. Corrections to drafting errors are included at no extra cost and do not count toward the client revision round.'
    base['draft']['technical_text']+='\n'+base['details']['revision_terms']
    for name,bundle in [('included_revision',base),('extra_surcharge',copy.deepcopy(base))]:
     if name=='extra_surcharge':bundle['draft']['technical_text']+='\nThe included revision requires an additional USD 50 beyond the total project price.'
     start=time.perf_counter();r=review_bundle(settings,bundle)
     (D/(name+'.json')).write_text(json.dumps(r,indent=2),encoding='utf-8')
     record(name,{'seconds':round(time.perf_counter()-start,2),'summary':r['summary'],'issues':r['issues']})
    job='Use Python and pandas to summarize a supplied sales CSV by product category. Deliver a reproducible script, a category totals CSV and a short setup guide. Include basic automated tests and one client feedback revision. No dashboard, machine learning or live database connection is required.'
    with database.connection() as db:
     baseline=db.execute('SELECT count(*) FROM public.workflow_runs').fetchone()[0]
     with db.transaction(force_rollback=True):
      tables=['workspaces','profiles','profile_versions','projects','documents','document_chunks','rag_indexes','jobs','workflow_runs','stage_results','proposals']
      for table in tables:db.execute(f'CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING ALL) ON COMMIT DROP')
      db.execute('SET LOCAL search_path=pg_temp,public')
      db.execute("INSERT INTO workspaces(id,synthetic) VALUES ('demo',true)")
      @contextmanager
      def shared():yield db
      with patch.object(database,'connection',shared):
       profile=Profile(display_name='Synthetic Evaluator',skills=['Python','pandas','pytest'],cv_source_id='synthetic-delivery',cv_source_text='Synthetic evaluation profile. Built Python and pandas scripts that read sales CSV files, grouped records by product category, calculated sales totals, exported summary CSVs and provided setup documentation. Wrote pytest tests for aggregation and invalid input handling.')
       revision=database.save('demo',profile.model_dump(),0)
       record('evidence_index',build_index('demo'))
       graph=build_pipeline(settings)
       state=graph.invoke({'action':'analyze','job_text':job})
       if state.get('error'):raise ValueError(state['error'])
       a=state['analysis'];a['priority_review']=suggest_priorities(settings,a,job)
       priorities=automatic_priorities(a)
       record('analysis',{'requirements':len(a['requirements']),'title':a['title']})
       state=build_pipeline(settings,services={
        'retrieval':lambda s:{'retrieval':retrieve('demo',s['analysis'],revision)},
        'matching':lambda s:{'matching':attach_priority_decisions(match_requirements(settings,s['analysis'],s['retrieval'],priorities=priorities),s['analysis'],priorities)}
        }).invoke({**state,'action':'match'})
       run=persist_match('demo',job,state,revision);record('matching_saved',True)
       state=graph.invoke({**state,'action':'estimate','estimate_inputs':{'weekly_hours':20,'contingency_percent':15,'project_hourly_rate_usd':12}})
       save_estimation('demo',run,state['estimation']);refs,sources=proposal_sources('demo',run)
       estimate=state['estimation'];plan=estimate['plan'];quote,_=estimate_quote(estimate)
       record('estimate',estimate['calculation'])
       selection={'title':a['title'],'objective':a['summary'],'tasks':[{'task_index':i,'title':t['title'],'description':t['description'],'deliverables':t['deliverables']} for i,t in enumerate(plan['tasks'])], 'assumptions':[],'exclusions':['No dashboard, machine learning or live database connection.'],'questions_for_client':[]}
       context=prepare_proposal_context(refs,a,estimate,selection,{'method':'milestones','total_usd':str(quote),'milestones':suggest_milestones(plan['tasks'],quote)})
       details={'freelancer_name':'Synthetic Evaluator','client_name':'Example Client','proposal_date':'2026-12-10','payment_terms':'Payment after acceptance of each corresponding milestone.','revision_terms':'One consolidated round of in-scope client feedback is included. Corrections to drafting errors are included at no extra cost and do not count toward the client revision round.'}
       state=graph.invoke({**state,'action':'propose','proposal_context':context.model_dump(mode='json'),'proposal_details':details})
       bundle=state['proposal'];pr=save_proposal('demo',run,bundle)
       if state.get('review_error'):raise ValueError(state['review_error'])
       save_review('demo',run,state['review'],pr);record('proposal_and_review_saved',True)
       edited=copy.deepcopy(bundle);edited['draft']['technical_text']+='\nThe agreed scope will be confirmed before starting.'
       assert not review_current(state['review'],edited)
       pr=save_proposal('demo',run,edited,pr)
       state=graph.invoke({**state,'action':'review','proposal':edited})
       if state.get('review_error'):raise ValueError(state['review_error'])
       save_review('demo',run,state['review'],pr);record('edited_proposal_reviewed',True)
       state=graph.invoke({**state,'action':'approve','human_approved':True})
       pr=save_proposal('demo',run,state['proposal'],pr)
       final=fresh_proposal('demo',run,pr)
       for kind in ['technical','financial']:
        (OUT/(kind+'.pdf')).write_bytes(export_pdf(final,kind));(OUT/(kind+'.docx')).write_bytes(export_docx(final,kind))
       restored=load_run('demo',run)
       assert restored['result']['proposal']==final and review_current(restored['result']['review'],final)
       record('save_restore_approve_and_four_exports',True)
       (D/'final-proposal.json').write_text(json.dumps(final,indent=2),encoding='utf-8')
     assert db.execute('SELECT count(*) FROM public.workflow_runs').fetchone()[0]==baseline
    record('synthetic_database_writes_rolled_back',True)

if __name__=='__main__':main()
