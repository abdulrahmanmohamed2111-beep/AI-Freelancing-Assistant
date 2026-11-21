import unittest
from unittest.mock import patch
from pydantic import ValidationError

from assistant_core.estimation import EstimatePlan,EstimateInputs,TaskEstimate,calculate,validate_plan,build_estimation_graph


ANALYSIS = {"requirements":[{"kind":"explicit","category":"capability","description":"Build API"}],
            "tasks":["Build API"],"budget":"$100","deadline":None,"missing_information":[]}
MATCH = {"requirements":[{"requirement_index":0,"status":"partial","gaps":["Authentication experience missing"]}]}


def plan():
    return EstimatePlan(tasks=[TaskEstimate(title="Implement API",description="Build and test API endpoints",requirement_indices=[0],hours_min=10,hours_max=20,assumptions=["Schema is agreed"])],
                        assumptions=["No deployment included"],risks=["Authentication needs review"],questions=["Which endpoints?"],exclusions=["Hosting"],suggested_tools=["FastAPI"])


class EstimateTests(unittest.TestCase):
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

    def test_graph_retry_passes_gaps_and_calculates_in_code(self):
        with patch("assistant_core.estimation.generate",side_effect=["{}",plan().model_dump_json()]) as call:
            result = build_estimation_graph(None).invoke({"analysis":ANALYSIS,"matching":MATCH,
                "estimate_inputs":{"weekly_hours":10,"contingency_percent":20,"project_hourly_rate_usd":None}})
        self.assertEqual(call.call_count,2)
        self.assertIn("Authentication experience missing",call.call_args.args[1])
        self.assertEqual(result["estimation"]["calculation"]["total_hours"]["max"],24)
