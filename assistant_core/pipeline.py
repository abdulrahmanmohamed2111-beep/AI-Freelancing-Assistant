"""One resumable LangGraph pipeline with deliberate human stage boundaries."""
import time
from typing import TypedDict
from langgraph.graph import StateGraph,START,END
from assistant_core.providers import ProviderError
from assistant_core.proposal import validate_bundle

class PipelineState(TypedDict,total=False):
    action: str
    job_text: str
    analysis: dict
    retrieval: list
    matching: dict
    estimate_inputs: dict
    estimation: dict
    proposal_context: dict
    proposal_details: dict
    proposal: dict
    review: dict
    review_error: str
    human_approved: bool
    error: str
    attempts: int
    pipeline_trace: list
    workflow_status: str
    next_stage: str

ACTIONS={'analyze','match','estimate','propose','review','approve'}

def build_pipeline(settings,*,services=None):
    services=services or {}
    def prepare(s):
        action=s.get('action')
        if action not in ACTIONS:raise ValueError('Unknown pipeline action.')
        required={'analyze':['job_text'],'match':['analysis'],
            'estimate':['analysis','matching','estimate_inputs'],
            'propose':['analysis','matching','estimation','proposal_context','proposal_details'],
            'review':['analysis','matching','estimation','proposal'],
            'approve':['analysis','matching','estimation','proposal','human_approved']}[action]
        if any(key not in s for key in required):raise ValueError('Complete the preceding pipeline stages and required user inputs first.')
        return {'pipeline_trace':[],'error':'','review_error':''}
    def call(name,s):
        if name in services:return services[name](s)
        if name=='analysis':
            from functools import partial
            from assistant_core.providers import generate
            from assistant_core.workflow import build_graph
            return build_graph(partial(generate,settings)).invoke({'job_text':s['job_text']})
        if name=='estimation':
            from assistant_core.estimation import build_estimation_graph
            return {'estimation':build_estimation_graph(settings).invoke(s)['estimation']}
        if name=='proposal':
            from assistant_core.proposal import generate_copy,make_bundle
            return {'proposal':make_bundle(s['proposal_context'],s['proposal_details'],generate_copy(settings,s['proposal_context']))}
        if name=='reviewer':
            from assistant_core.reviewer import review_bundle
            return {'review':review_bundle(settings,s['proposal'])}
        raise ValueError('This stage needs its account-scoped service adapter.')
    active={'analysis':{'analyze'},'retrieval':{'match'},'matching':{'match'},
        'estimation':{'estimate'},'proposal':{'propose'},'reviewer':{'propose','review'}}
    def node(name):
        def execute(s):
            started=time.perf_counter();outcome='reused';updates={}
            if s['action'] in active[name]:
                outcome='completed'
                try:updates=call(name,s)
                except (ValueError,ProviderError) as exc:
                    if name!='reviewer':raise
                    updates={'review_error':str(exc)};outcome='unavailable'
            return {**updates,'pipeline_trace':[*s.get('pipeline_trace',[]),
                {'stage':name,'outcome':outcome,'seconds':round(time.perf_counter()-started,3)}]}
        return execute
    def human_gate(s):
        action=s['action']
        if action=='approve':
            validate_bundle(s['proposal'])
            if not isinstance(s['human_approved'],bool):raise ValueError('Human approval must be an explicit decision.')
            proposal={**s['proposal'],'approval_status':'approved' if s['human_approved'] else 'draft'}
            return {'proposal':proposal,'workflow_status':'approved' if s['human_approved'] else 'draft',
                'next_stage':'export' if s['human_approved'] else 'review'}
        next_stage={'analyze':'matching','match':'estimation','estimate':'proposal','propose':'human_approval','review':'human_approval'}[action]
        return {'workflow_status':'awaiting_user','next_stage':next_stage}
    g=StateGraph(PipelineState);g.add_node('prepare_pipeline',prepare)
    for name in active:g.add_node(name,node(name))
    g.add_node('human_approval',human_gate)
    g.add_edge(START,'prepare_pipeline');g.add_edge('prepare_pipeline','analysis')
    g.add_conditional_edges('analysis',lambda s:END if s.get('error') else 'human_approval' if s['action']=='analyze' else 'retrieval')
    g.add_edge('retrieval','matching')
    g.add_conditional_edges('matching',lambda s:'human_approval' if s['action']=='match' else 'estimation')
    g.add_conditional_edges('estimation',lambda s:'human_approval' if s['action']=='estimate' else 'proposal')
    g.add_edge('proposal','reviewer');g.add_edge('reviewer','human_approval');g.add_edge('human_approval',END)
    return g.compile()
