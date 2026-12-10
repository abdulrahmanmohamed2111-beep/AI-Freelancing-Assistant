import json
import streamlit as st
from pydantic import ValidationError

from assistant_core.estimation import EstimatePlan, EstimateInputs, build_estimation_graph, calculate, validate_plan,ESTIMATOR_VERSION,EFFORT_BASIS
from assistant_core.profile import load_profile
from assistant_core.providers import ProviderError
from assistant_core.runs import save_estimation
from assistant_core.pipeline import build_pipeline
from cv_page import model_settings
from assistant_core.access import require_workspace


def lines(value):
    return [line.strip() for line in value.splitlines() if line.strip()]


def render_estimation(saved):
    require_workspace(saved['workspace'])
    if "matching" not in saved["result"]:
        return
    st.subheader("Plan the work, then price the project")
    st.caption("Estimate delivery tasks, time and pricing for this project. Missing profile evidence does not automatically add learning time. Review scope and assumptions before quoting.")
    try:
        profile,current = load_profile(saved["workspace"])
    except (ValueError,OSError) as exc:
        st.error(str(exc)); return
    if current != saved["profile_revision"]:
        st.warning("Update your analysis and matching before estimating against a changed profile.")
        return
    result = saved["result"]
    if result["matching"].get("fit_tier") == "weak":
        st.info("Some requirements have limited profile evidence. Review your readiness privately; this does not automatically add learning tasks or hours.")
    run_id = saved["run_id"]
    panel = st.expander("Generate a new estimate",expanded=False) if result.get("estimation") else st.container()
    with panel, st.form(f"estimate_inputs_{run_id}"):
        weekly = st.number_input("Weekly hours available for this project",0,168,value=profile.availability_hours_per_week)
        contingency = st.number_input("Explicit contingency (%)",0.0,100.0,value=20.0,step=5.0,
                                      help="A visible planning allowance, not a measured risk probability. Change it for this project.")
        pricing = st.checkbox("Calculate an indicative price using a rate for this project")
        rate = st.number_input("Project-specific rate (USD/hour)",0.0,10000.0,value=0.0,step=1.0)
        st.caption("Pricing is optional. No hourly rate is stored in your profile. Without availability, calendar duration stays unspecified.")
        create = st.form_submit_button("Generate time & cost estimate",type="primary")
    if create:
        if pricing and rate<=0:
            st.error("Enter a positive project-specific rate, or leave pricing unchecked.")
        else:
            try:
                inputs = EstimateInputs(weekly_hours=weekly,contingency_percent=contingency,
                                         project_hourly_rate_usd=rate if pricing else None)
                with st.spinner("Breaking down the scope and calculating ranges…"):
                    settings=model_settings()
                    state = build_pipeline(settings,services={'estimation':lambda current:{'estimation':build_estimation_graph(settings).invoke(current)['estimation']}}).invoke({"action":"estimate","analysis":result["analysis"],
                        "matching":result["matching"],"estimate_inputs":inputs.model_dump()})
                estimation = state["estimation"]
                revision = save_estimation(saved["workspace"],run_id,estimation,saved.get("estimate_revision",0))
                result["estimation"] = estimation
                saved["estimate_revision"] = revision
                st.success("Estimate saved to this workflow.")
            except (ValueError,OSError,ProviderError) as exc:
                st.error(str(exc))
    estimate = result.get("estimation")
    if not estimate:
        return
    try:
        plan=EstimatePlan.model_validate(estimate['plan'])
        calc=calculate(plan,EstimateInputs.model_validate(estimate['inputs']))
    except ValueError:
        st.error('This saved estimate needs review. Generate a new estimate before continuing.')
        return
    if estimate.get("contract_version") != "delivery-estimate-v2":
        st.info("This estimate uses earlier planning rules. Review its tasks and remove any personal learning allowance before using it for a client proposal.")
    elif estimate.get('estimator',{}).get('rules_version')!=ESTIMATOR_VERSION:
        st.info('This saved estimate predates the current effort-calibration rules. Generate a new estimate to apply them; its saved hours are unchanged by viewing this page.')
    if estimate.get('estimator',{}).get('scope_review')=='not_rerun_after_edit':
        st.caption('This revision was edited after automatic scope review. Review the changed work and assumptions before quoting.')
    cols = st.columns(3)
    cols[0].metric("Effort including contingency",f"{calc['total_hours']['min']:g}–{calc['total_hours']['max']:g} h")
    weeks = calc["calendar_weeks"]
    cols[1].metric("Planning duration",f"{weeks['min']:g}–{weeks['max']:g} weeks" if weeks else "Availability needed")
    price = calc["cost_usd"]
    cols[2].metric("Indicative project price",f"${price['min']:,.2f}–${price['max']:,.2f}" if price else "Not priced")
    st.caption(f"Saved estimate revision {saved['estimate_revision']} · Based on job analysis and matching from this run.")
    st.caption(calc["method"])
    st.write("Client budget:",result["analysis"]["budget"] or "Not stated"," · Client deadline:",result["analysis"]["deadline"] or "Not stated")
    st.caption("Client constraints are shown for comparison; the estimate is not automatically forced to fit them.")
    st.subheader("Delivery plan")
    rows=[]
    for task,amounts in zip(plan.tasks,calc['task_breakdown']):
        total=amounts['total_hours']
        row={'Task':task.title,'Base effort':f'{task.hours_min:g}–{task.hours_max:g} h',
             'With contingency':f"{total['min']:g}–{total['max']:g} h"}
        if amounts['cost_usd']:
            row['Indicative cost (USD)']=f"${amounts['cost_usd']['min']:,.2f}–${amounts['cost_usd']['max']:,.2f}"
        row.update({'Depends on':', '.join(str(i+1) for i in task.depends_on_task_indices) or 'None',
                    'Deliverables':'; '.join(task.deliverables)})
        rows.append(row)
    st.dataframe(rows,hide_index=True,width='stretch')
    st.caption('Shown calculations are recomputed from the saved task ranges and project settings. No saved revision is changed by viewing this page.')
    with st.expander('Why these effort ranges?'):
        st.caption('Focused delivery by a developer proficient in the required tools. Base effort excludes the separately selected contingency.')
        for index,task in enumerate(plan.tasks):
            st.markdown(f'**{index+1}. {task.title}**')
            st.write('Lower bound: '+(task.hours_min_basis or 'Not recorded in this saved estimate.'))
            st.write('Upper bound: '+(task.hours_max_basis or 'Not recorded in this saved estimate.'))
    review=estimate.get('scope_review',{})
    if review.get('issues') and estimate.get('origin')!='user_edited':
        with st.expander('Planning review notes'):
            st.caption('Automated scope suggestions, not confirmed defects or a productivity benchmark. Check them against the agreed job scope.')
            for issue in review['issues']:
                tasks_label=', '.join(str(i+1) for i in issue['task_indices'])
                st.write('Tasks '+tasks_label+' · '+issue['explanation'])
    if calc['cost_usd']:
        st.caption('Task prices include the selected contingency and are rounded individually. The project total is calculated from unrounded effort.')
    with st.expander("Review and edit the saved estimate",expanded=False):
        with st.form(f"estimate_edit_{run_id}_{saved['estimate_revision']}"):
            tasks = []
            for index,task in enumerate(plan.tasks):
                st.markdown(f"**Task {index+1}**")
                title = st.text_input("Task title",task.title,key=f"{run_id}_{index}_title_{saved['estimate_revision']}",max_chars=160)
                description = st.text_area("Task scope",task.description,key=f"{run_id}_{index}_scope_{saved['estimate_revision']}",max_chars=2000)
                low,high = st.columns(2)
                minimum = low.number_input("Base hours — minimum",0.01,10000.0,value=float(task.hours_min),step=0.05,key=f"{run_id}_{index}_min_{saved['estimate_revision']}")
                maximum = high.number_input("Base hours — maximum",0.01,10000.0,value=float(task.hours_max),step=0.05,key=f"{run_id}_{index}_max_{saved['estimate_revision']}")
                min_basis=st.text_area('Lower-bound work and conditions',task.hours_min_basis,key=f"{run_id}_{index}_low_basis_{saved['estimate_revision']}",max_chars=1200)
                max_basis=st.text_area('Upper-bound work and conditions',task.hours_max_basis,key=f"{run_id}_{index}_high_basis_{saved['estimate_revision']}",max_chars=1200)
                assumptions = st.text_area("Task assumptions (one per line)","\n".join(task.assumptions),key=f"{run_id}_{index}_assumptions_{saved['estimate_revision']}")
                deliverables = st.text_area("Task deliverables (one per line)","\n".join(task.deliverables),key=f"{run_id}_{index}_deliverables_{saved['estimate_revision']}")
                st.caption("Depends on task numbers: "+(", ".join(str(i+1) for i in task.depends_on_task_indices) or "None"))
                st.caption("Capability requirement indices: "+", ".join(map(str,task.requirement_indices)))
                tasks.append({**task.model_dump(),"title":title,"description":description,"hours_min":minimum,"hours_max":maximum,
                              'hours_min_basis':min_basis,'hours_max_basis':max_basis,"assumptions":lines(assumptions),"deliverables":lines(deliverables)})
            assumptions = st.text_area("Overall assumptions (one per line)","\n".join(plan.assumptions))
            risks = st.text_area("Project delivery risks (one per line)","\n".join(plan.risks))
            questions = st.text_area("Questions to resolve (one per line)","\n".join(plan.questions))
            exclusions = st.text_area("Excluded scope (one per line)","\n".join(plan.exclusions))
            tools = st.text_area("Suggested tools — proposals, not proven skills (one per line)","\n".join(plan.suggested_tools))
            previous_inputs = EstimateInputs.model_validate(estimate["inputs"])
            edit_weekly = st.number_input("Revised weekly availability",0,168,value=previous_inputs.weekly_hours)
            edit_contingency = st.number_input("Revised contingency (%)",0.0,100.0,value=float(previous_inputs.contingency_percent))
            edit_price = st.checkbox("Include project-specific rate in this revision",value=previous_inputs.project_hourly_rate_usd is not None)
            edit_rate = st.number_input("Revised rate (USD/hour)",0.0,10000.0,value=float(previous_inputs.project_hourly_rate_usd or 0))
            update = st.form_submit_button("Recalculate and save revision",type="primary")
        if update:
            if edit_price and edit_rate<=0:
                st.error("Enter a positive rate or disable pricing for this revision.")
                return
            try:
                changed = EstimatePlan(tasks=tasks,assumptions=lines(assumptions),risks=lines(risks),
                                       questions=lines(questions),exclusions=lines(exclusions),suggested_tools=lines(tools))
                validate_plan(changed,result["analysis"],require_deliverables=True,
                              require_rationale=estimate.get('estimator',{}).get('effort_basis')==EFFORT_BASIS)
                changed_inputs = EstimateInputs(weekly_hours=edit_weekly,contingency_percent=edit_contingency,
                                                 project_hourly_rate_usd=edit_rate if edit_price else None)
                updated = {"contract_version":"delivery-estimate-v2","plan":changed.model_dump(),"inputs":changed_inputs.model_dump(),
                           "estimator":({**estimate.get('estimator',{}),'scope_review':'not_rerun_after_edit'}
                                        if estimate.get('estimator',{}).get('scope_review') else estimate.get('estimator',{})),
                           "internal_notes":estimate.get("internal_notes",{}),
                           "calculation":calculate(changed,changed_inputs),"origin":"user_edited"}
                new_revision = save_estimation(saved["workspace"],run_id,updated,saved["estimate_revision"])
                result["estimation"] = updated
                saved["estimate_revision"] = new_revision
                st.rerun()
            except ValidationError:
                st.error("Check task titles, positive hours, min ≤ max, and at least one overall assumption.")
            except (ValueError,OSError) as exc:
                st.error(str(exc))
    st.download_button("Download estimate JSON",json.dumps({"run_id":run_id,"revision":saved["estimate_revision"],**estimate,'calculation':calc},indent=2),
                       file_name="project-estimate.json",mime="application/json")
