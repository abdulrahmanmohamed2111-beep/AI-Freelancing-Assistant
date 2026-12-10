import unittest
import json
import copy
import httpx
from assistant_core.providers import Settings, generate
from unittest.mock import patch
from pydantic import ValidationError

from assistant_core.estimation import EstimatePlan,EstimateInputs,TaskEstimate,calculate,validate_plan,build_estimation_graph
from assistant_core.estimation import generate_plan,validate_estimation,ESTIMATOR_VERSION,EFFORT_BASIS,_parse_generated_plan


ANALYSIS = {"requirements":[{"kind":"explicit","category":"capability","description":"Build API"}],
            "tasks":["Build API"],"budget":"$100","deadline":None,"missing_information":[]}
MATCH = {"requirements":[{"requirement_index":0,"status":"partial","gaps":["Authentication experience missing"]}]}


def plan():
    return EstimatePlan(tasks=[TaskEstimate(title="Implement API",description="Build and test API endpoints",requirement_indices=[0],hours_min=10,hours_max=20,
                        hours_min_basis='Implement the agreed endpoint contract and successful-request tests.',
                        hours_max_basis='Include the agreed error responses, invalid-input tests and clean-run verification.',
                        assumptions=["Schema is agreed"],deliverables=["API endpoints and tests"])],
                        assumptions=["No deployment included"],risks=["Authentication needs review"],questions=["Which endpoints?"],exclusions=["Hosting"],suggested_tools=["FastAPI"])


class EstimateTests(unittest.TestCase):
    def test_revision_allowance_is_project_scope_not_a_default_for_every_plan(self):
        for quote,expected in [('',False),('Include one revision.',True)]:
            analysis=copy.deepcopy(ANALYSIS)
            analysis['requirements'][0]['evidence_quote']=quote
            with patch('assistant_core.estimation.generate',return_value=plan().model_dump_json()) as call:
                generate_plan(None,analysis,MATCH)
            payload=json.loads(call.call_args.args[1])
            self.assertEqual(bool(payload['client_revision_terms']),expected)
            if expected:
                self.assertEqual(payload['client_revision_terms'][0]['source_quote'],quote)
            else:
                self.assertIn('No client revision allowance',payload['client_revision_policy'])

    def test_short_tasks_are_not_forced_to_quarter_hour_or_multi_hour_blocks(self):
        data=plan().model_dump()
        data['tasks'][0].update(hours_min=0.1,hours_max=0.2)
        small=EstimatePlan.model_validate(data)
        calc=calculate(small,EstimateInputs(weekly_hours=10,contingency_percent=20))
        self.assertEqual(calc['base_hours'],{'min':0.1,'max':0.2})
        self.assertEqual(calc['total_hours'],{'min':0.12,'max':0.24})

    def test_new_generation_requires_both_bound_explanations_but_legacy_is_readable(self):
        data=plan().model_dump()
        data['tasks'][0].pop('hours_min_basis')
        data['tasks'][0].pop('hours_max_basis')
        old=EstimatePlan.model_validate(data)
        validate_plan(old,ANALYSIS,require_deliverables=True)
        with self.assertRaisesRegex(ValueError,'hours_min_basis'):
            validate_plan(old,ANALYSIS,require_rationale=True)
        with patch('assistant_core.estimation.generate',side_effect=[json.dumps(data),plan().model_dump_json()]) as call:
            generate_plan(None,ANALYSIS,MATCH)
        self.assertIn('hours_min_basis',call.call_args.args[2])

    def test_new_persisted_estimate_cannot_drop_range_rationale(self):
        inputs=EstimateInputs(weekly_hours=10,contingency_percent=20)
        output={'contract_version':'delivery-estimate-v2','plan':plan().model_dump(),
                'inputs':inputs.model_dump(),'calculation':calculate(plan(),inputs),
                'estimator':{'effort_basis':EFFORT_BASIS,'rules_version':ESTIMATOR_VERSION}}
        output['plan']['tasks'][0]['hours_max_basis']=' '
        with self.assertRaisesRegex(ValueError,'hours_max_basis'):
            validate_estimation(output,ANALYSIS)

    def test_complexity_is_context_and_never_a_forced_hours_multiplier(self):
        analysis={**ANALYSIS,'priority_review':{'complexity':{'level':'simple','reason':'Small scope'}}}
        with patch('assistant_core.estimation.generate',return_value=plan().model_dump_json()) as call:
            result=generate_plan(None,analysis,MATCH)
        payload=json.loads(call.call_args.args[1])
        self.assertEqual(payload['project_complexity']['level'],'simple')
        self.assertEqual(result.tasks[0].hours_min,10)
        self.assertNotIn('Authentication experience missing',call.call_args.args[1])

    def test_fresh_output_schema_requires_range_reasons_without_breaking_legacy_schema(self):
        original=EstimatePlan.model_json_schema()
        with patch('assistant_core.estimation.generate',return_value=plan().model_dump_json()) as call:
            generate_plan(None,ANALYSIS,MATCH)
        schema=call.call_args.kwargs['output_schema']['$defs']['TaskEstimate']
        for name in ['hours_min_basis','hours_max_basis']:
            self.assertIn(name,schema['required'])
            self.assertEqual(schema['properties'][name]['minLength'],1)
        self.assertEqual(schema['properties']['deliverables']['minItems'],1)
        self.assertIn('deliverables',schema['required'])
        self.assertIn('depends_on_task_titles',schema['required'])
        self.assertNotIn('depends_on_task_indices',schema['properties'])
        self.assertEqual(EstimatePlan.model_json_schema(),original)

    def test_fresh_plan_cannot_count_the_same_deliverable_twice(self):
        raw=plan().model_dump()
        raw['tasks']*=2
        with self.assertRaisesRegex(ValueError,'repeat the same deliverable'):
            validate_plan(EstimatePlan.model_validate(raw),ANALYSIS,require_rationale=True)

    def test_named_dependencies_are_resolved_without_off_by_one_or_self_edges(self):
        raw=plan().model_dump()
        first=raw['tasks'][0]
        first.pop('depends_on_task_indices')
        first['depends_on_task_titles']=[]
        second={**first,'title':'Final verification','deliverables':['Clean test run and setup smoke check'],
                'depends_on_task_titles':['Implement API']}
        raw['tasks'].append(second)
        parsed=_parse_generated_plan(json.dumps(raw))
        self.assertEqual(parsed.tasks[1].depends_on_task_indices,[0])
        self.assertNotIn('depends_on_task_titles',parsed.tasks[1].model_dump())
        for bad in [['Final verification'],['Missing task'],['1'],[1]]:
            wrong=copy.deepcopy(raw)
            wrong['tasks'][1]['depends_on_task_titles']=bad
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                _parse_generated_plan(json.dumps(wrong))
    def test_task_time_and_cost_include_only_selected_project_contingency(self):
        result=calculate(plan(),EstimateInputs(weekly_hours=10,contingency_percent=20,project_hourly_rate_usd=15))
        self.assertEqual(result['task_breakdown'],[{'task_index':0,'base_hours':{'min':10,'max':20},
            'total_hours':{'min':12,'max':24},'cost_usd':{'min':180,'max':360}}])
        self.assertIsNone(calculate(plan(),EstimateInputs(weekly_hours=0,contingency_percent=0))['task_breakdown'][0]['cost_usd'])

    def test_invalid_project_inputs_are_rejected_before_a_model_call(self):
        with patch('assistant_core.estimation.generate') as generate:
            with self.assertRaises(ValidationError):
                build_estimation_graph(None).invoke({'analysis':ANALYSIS,'matching':MATCH,
                    'estimate_inputs':{'weekly_hours':10,'contingency_percent':-1}})
            generate.assert_not_called()

    def test_plan_rejects_coerced_boolean_indices_and_duplicate_refs(self):
        for key in ['requirement_indices','depends_on_task_indices']:
            data=plan().model_dump()
            data['tasks'][0][key]=[True]
            with self.subTest(key=key),self.assertRaises(ValidationError):
                EstimatePlan.model_validate(data)
        data=plan().model_dump()
        data['tasks'][0]['requirement_indices']=[0,0]
        with self.assertRaisesRegex(ValueError,'duplicate'):
            validate_plan(EstimatePlan.model_validate(data),ANALYSIS)

    def test_blank_assumptions_and_deliverables_are_not_valid_content(self):
        for key in ['assumptions','deliverables']:
            data=plan().model_dump()
            data['tasks'][0][key]=['  ']
            with self.subTest(key=key),self.assertRaises(ValidationError):
                EstimatePlan.model_validate(data)

    def test_calculation_revalidates_mutated_model_instances(self):
        changed=plan()
        changed.tasks[0].hours_min=float('nan')
        with self.assertRaises(ValidationError):
            calculate(changed,EstimateInputs(weekly_hours=10,contingency_percent=20))

    def test_persistence_contract_rejects_tampered_calculation_and_scope(self):
        inputs=EstimateInputs(weekly_hours=10,contingency_percent=20)
        good={'contract_version':'delivery-estimate-v2','plan':plan().model_dump(),
              'inputs':inputs.model_dump(),'calculation':calculate(plan(),inputs)}
        self.assertEqual(validate_estimation(good,ANALYSIS),good)
        for key in ['total_hours','base_hours']:
            bad=copy.deepcopy(good)
            bad['calculation'][key]['max']=999999
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'Recalculate'):
                validate_estimation(bad,ANALYSIS)
        with self.assertRaises(ValueError):
            validate_estimation(good,{'requirements':ANALYSIS['requirements']*2})
    @patch('assistant_core.providers.httpx.post')
    def test_groq_estimate_requests_strict_structured_output(self,post):
        post.return_value=httpx.Response(200,request=httpx.Request('POST','https://api.groq.com/openai/v1/chat/completions'),
            json={'choices':[{'message':{'content':plan().model_dump_json()}}]})
        generate(Settings('compatible_api','https://api.groq.com/openai/v1','openai/gpt-oss-20b','test'),
                 'Scope',output_schema=EstimatePlan.model_json_schema())
        fmt=post.call_args.kwargs['json']['response_format']
        self.assertEqual(fmt['type'],'json_schema')
        schema=fmt['json_schema']['schema']['$defs']['TaskEstimate']
        self.assertIn('deliverables',schema['required'])
        self.assertIn('depends_on_task_indices',schema['required'])
        self.assertFalse(schema['additionalProperties'])

    def test_correction_receives_specific_field_errors_without_raw_values(self):
        invalid=plan().model_dump()
        invalid['tasks'][0]['hours_min']='PRIVATE_INPUT_NOT_A_NUMBER'
        with patch('assistant_core.estimation.generate',side_effect=[json.dumps(invalid),plan().model_dump_json()]) as call, self.assertLogs('assistant_core.estimation',level='WARNING') as logs:
            generate_plan(None,ANALYSIS,MATCH)
        feedback=call.call_args.args[2]
        self.assertIn('tasks.0.hours_min',feedback)
        self.assertNotIn('PRIVATE_INPUT_NOT_A_NUMBER',feedback)
        self.assertNotIn('PRIVATE_INPUT_NOT_A_NUMBER',str(logs.output))

    def test_invalid_dependencies_are_explained_to_correction(self):
        invalid=plan().model_dump()
        invalid['tasks'][0]['depends_on_task_indices']=[0]
        with patch('assistant_core.estimation.generate',side_effect=[json.dumps(invalid),plan().model_dump_json()]) as call:
            generate_plan(None,ANALYSIS,MATCH)
        self.assertIn('Invalid task dependency indices',call.call_args.args[2])
        correction=json.loads(call.call_args.args[1])
        self.assertEqual(correction['previous_estimate']['tasks'][0]['depends_on_task_indices'],[0])
        self.assertEqual(correction['repair_task_indices'],[{'task_index':0,'title':'Implement API','allowed_earlier_dependencies':[],
                                                          'allowed_earlier_task_titles':[]}])

    def test_estimate_receives_scope_exclusions_without_private_matching_gaps(self):
        analysis={**ANALYSIS,'requirements':ANALYSIS['requirements']+[
            {'kind':'explicit','category':'constraint','description':'Deployment excluded','evidence_quote':'Deployment is not included.'}]}
        with patch('assistant_core.estimation.generate',return_value=plan().model_dump_json()) as call:
            generate_plan(None,analysis,MATCH)
        payload=json.loads(call.call_args.args[1])
        self.assertEqual(payload['scope_constraints'][0]['description'],'Deployment excluded')
        self.assertEqual(len(payload['requirements']),1)
        self.assertNotIn('Authentication experience missing',call.call_args.args[1])

    def test_deterministic_totals_duration_and_project_price(self):
        result = calculate(plan(),EstimateInputs(weekly_hours=6,contingency_percent=20,project_hourly_rate_usd=15))
        self.assertEqual(result["total_hours"],{"min":12,"max":24})
        self.assertEqual(result["calendar_weeks"],{"min":2,"max":4})
        self.assertEqual(result["cost_usd"],{"min":180,"max":360})
        self.assertEqual(result["base_hours"],{"min":10,"max":20})

    def test_unset_availability_and_price_remain_unknown(self):
        result = calculate(plan(),EstimateInputs(weekly_hours=0,contingency_percent=0))
        self.assertIsNone(result["calendar_weeks"])
        self.assertIsNone(result["cost_usd"])

    def test_invalid_ranges_and_nonfinite_inputs_rejected(self):
        for high in [-1,5,float("nan"),float("inf")]:
            data = plan().tasks[0].model_dump(); data["hours_max"] = high
            with self.assertRaises(ValidationError):
                TaskEstimate(**data)
        with self.assertRaises(ValidationError):
            EstimateInputs(weekly_hours=10,contingency_percent=-1)

    def test_missing_requirement_coverage_rejected(self):
        analysis = {"requirements":ANALYSIS["requirements"]*2}
        with self.assertRaises(ValueError):
            validate_plan(plan(),analysis)

    def test_graph_keeps_matching_gaps_private_and_calculates_in_code(self):
        with patch("assistant_core.estimation.generate",side_effect=["{}",plan().model_dump_json()]) as call:
            result = build_estimation_graph(None).invoke({"analysis":ANALYSIS,"matching":MATCH,
                "estimate_inputs":{"weekly_hours":10,"contingency_percent":20,"project_hourly_rate_usd":None}})
        self.assertEqual(call.call_count,2)
        self.assertNotIn("Authentication experience missing",call.call_args.args[1])
        self.assertIn("Authentication experience missing",str(result['estimation']['internal_notes']))
        self.assertEqual(result['estimation']['internal_notes']['visibility'],'freelancer_only')
        self.assertEqual(result['estimation']['contract_version'],'delivery-estimate-v2')
        self.assertEqual(result['estimation']['estimator']['rules_version'],ESTIMATOR_VERSION)
        self.assertEqual(len(result['estimation']['estimator']['prompt_sha256']),64)
        self.assertEqual(result["estimation"]["calculation"]["total_hours"]["max"],24)

    def test_cyclic_or_out_of_range_dependencies_are_rejected(self):
        value=plan().model_dump()
        value['tasks']*=2
        value['tasks'][0]={**value['tasks'][0],'depends_on_task_indices':[1]}
        value['tasks'][1]={**value['tasks'][1],'depends_on_task_indices':[0]}
        with self.assertRaisesRegex(ValueError,'cycle'):
            validate_plan(EstimatePlan.model_validate(value),ANALYSIS)
        value['tasks'][1]['depends_on_task_indices']=[9]
        with self.assertRaisesRegex(ValueError,'dependency'):
            validate_plan(EstimatePlan.model_validate(value),ANALYSIS)

    def test_legacy_tasks_are_readable_but_fresh_generation_needs_deliverables(self):
        old=plan().model_dump()
        del old['tasks'][0]['deliverables']
        p=EstimatePlan.model_validate(old)
        validate_plan(p,ANALYSIS)
        with self.assertRaisesRegex(ValueError,'deliverable'):
            validate_plan(p,ANALYSIS,require_deliverables=True)
