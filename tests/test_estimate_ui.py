import unittest
from unittest.mock import patch,MagicMock

from streamlit.testing.v1 import AppTest
import estimate_ui
from assistant_core.profile import Profile
from assistant_core.estimation import calculate,EstimateInputs
from test_estimation import plan,ANALYSIS,MATCH


class EstimateUITests(unittest.TestCase):
    def test_generate_then_edit_keeps_run_and_avoids_second_model_call(self):
        inputs = EstimateInputs(weekly_hours=10,contingency_percent=20)
        estimate = {"plan":plan().model_dump(),"inputs":inputs.model_dump(),"calculation":calculate(plan(),inputs),"origin":"model_draft"}
        graph = MagicMock(); graph.invoke.return_value = {"estimation":estimate}
        with patch.object(estimate_ui,"load_profile",return_value=(Profile(availability_hours_per_week=10),1)), \
             patch.object(estimate_ui,"build_estimation_graph",return_value=graph), \
             patch.object(estimate_ui,"model_settings",return_value=None), \
             patch.object(estimate_ui,"save_estimation",side_effect=[1,2]) as save:
            app = AppTest.from_string("import streamlit as st\nfrom estimate_ui import render_estimation\nrender_estimation(st.session_state['saved'])",default_timeout=10)
            app.session_state["saved"] = {"workspace":"demo","profile_revision":1,"run_id":"test-run", "result":{"analysis":ANALYSIS,"matching":MATCH}}
            app.run()
            next(b for b in app.button if b.label=="Generate time & cost estimate").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(save.call_args.args[1],"test-run")
            self.assertEqual(save.call_args.args[3],0)
            next(n for n in app.number_input if n.label=="Revised weekly availability").set_value(6)
            next(b for b in app.button if b.label=="Recalculate and save revision").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(graph.invoke.call_count,1)
            self.assertEqual(save.call_args.args[3],1)
            self.assertEqual(save.call_args.args[2]["calculation"]["calendar_weeks"],{"min":2,"max":4})
