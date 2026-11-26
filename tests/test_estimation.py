import unittest
import json
import httpx
from assistant_core.providers import Settings, generate
from unittest.mock import patch
from pydantic import ValidationError

from assistant_core.estimation import EstimatePlan,EstimateInputs,TaskEstimate,calculate,validate_plan,build_estimation_graph
from assistant_core.estimation import generate_plan


ANALYSIS = {"requirements":[{"kind":"explicit","category":"capability","description":"Build API"}],
            "tasks":["Build API"],"budget":"$100","deadline":None,"missing_information":[]}
MATCH = {"requirements":[{"requirement_index":0,"status":"partial","gaps":["Authentication experience missing"]}]}


def plan():
    return EstimatePlan(tasks=[TaskEstimate(title="Implement API",description="Build and test API endpoints",requirement_indices=[0],hours_min=10,hours_max=20,assumptions=["Schema is agreed"],deliverables=["API endpoints and tests"])],
                        assumptions=["No deployment included"],risks=["Authentication needs review"],questions=["Which endpoints?"],exclusions=["Hosting"],suggested_tools=["FastAPI"])


class EstimateTests(unittest.TestCase):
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
