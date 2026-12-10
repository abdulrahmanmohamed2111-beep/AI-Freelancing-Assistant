"""Rollback-only estimate persistence integration test; no AI requests."""
from contextlib import contextmanager
from unittest.mock import patch
import copy

from assistant_core import database
from assistant_core.profile import demo_profile,load_profile,save_profile
from assistant_core.runs import persist_match,save_estimation
from assistant_core.sample import SAMPLE_JOB,SAMPLE_ANALYSIS
from assistant_core.estimation import EstimatePlan,EstimateInputs,calculate,EFFORT_BASIS,ESTIMATOR_VERSION


def main():
    plan = EstimatePlan(tasks=[{"title":"Synthetic API task","description":"Synthetic database persistence fixture only",
        "requirement_indices":[0,1,2],"hours_min":10,"hours_max":20,"assumptions":["Scope agreed"],"deliverables":["Synthetic API and handover"]}],
        assumptions=["Synthetic test"],risks=[],questions=[],exclusions=[],suggested_tools=["FastAPI"])
    inputs = EstimateInputs(weekly_hours=10,contingency_percent=20)
    output = {"contract_version":"delivery-estimate-v2","plan":plan.model_dump(),"inputs":inputs.model_dump(),"calculation":calculate(plan,inputs),"origin":"test_fixture"}
    with database.connection() as db:
        with db.transaction(force_rollback=True):
            @contextmanager
            def shared():
                yield db
            with patch.object(database,"connection",shared):
                profile = demo_profile()
                _,revision = load_profile("demo")
                revision = save_profile("demo",profile,revision)
                result = {"analysis":SAMPLE_ANALYSIS,"retrieval":[],"matching":{"test_only":True}}
                run = persist_match("demo",SAMPLE_JOB,result,revision)
                assert save_estimation("demo",run,output,0)==1
                assert save_estimation("demo",run,output,1)==2
                # Invalid plans or modified calculations must not create a revision.
                bad=copy.deepcopy(output)
                bad['calculation']['total_hours']['max']=999999
                try:
                    save_estimation('demo',run,bad,2)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Tampered estimate totals were accepted')
                bad=copy.deepcopy(output)
                bad['plan']['tasks'][0]['requirement_indices']=[0]
                try:
                    save_estimation('demo',run,bad,2)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Estimate missing source requirements was accepted')
                assert db.execute("SELECT count(*) FROM stage_results WHERE workspace_id='demo' AND run_id=%s AND stage='estimation'",(run,)).fetchone()[0]==2
                try:
                    save_estimation("demo",run,output,1)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Concurrent estimate overwrite was accepted")
                try:
                    save_estimation("personal",run,output,2)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Cross-workspace write was accepted")
                explained=copy.deepcopy(output)
                explained['estimator']={'rules_version':ESTIMATOR_VERSION,'effort_basis':EFFORT_BASIS}
                explained['plan']['tasks'][0].update(hours_min_basis='Implement agreed API contracts.',
                    hours_max_basis='Cover agreed invalid-input cases and final verification.')
                assert save_estimation('demo',run,explained,2)==3
                missing_reason=copy.deepcopy(explained)
                missing_reason['plan']['tasks'][0]['hours_max_basis']=''
                try:
                    save_estimation('demo',run,missing_reason,3)
                except ValueError:
                    pass
                else:
                    raise AssertionError('A current estimate lost its range explanation')
                assert db.execute("SELECT count(*) FROM stage_results WHERE workspace_id='demo' AND run_id=%s AND stage='estimation'",(run,)).fetchone()[0]==3
                save_profile("demo",profile,revision)
                try:
                    save_estimation("demo",run,output,3)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Stale run accepted an estimate")
    print("PASS: same-run revisions, persisted scope validation, tampered-total rejection, source references, stale-run protection, workspace isolation and concurrent-edit rejection. Writes rolled back.")


if __name__ == "__main__":
    main()
