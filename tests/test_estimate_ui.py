import unittest
from unittest.mock import patch,MagicMock

from streamlit.testing.v1 import AppTest
import estimate_ui
from assistant_core.profile import Profile
from assistant_core.estimation import calculate,EstimateInputs
from test_estimation import plan,ANALYSIS,MATCH


class EstimateUITests(unittest.TestCase):
    def test_fractional_effort_and_bound_explanations_are_visible_without_generation(self):
        small=plan()
        small.tasks[0].hours_min=0.1
        small.tasks[0].hours_max=0.2
        inputs=EstimateInputs(weekly_hours=10,contingency_percent=20)
        estimate={'contract_version':'delivery-estimate-v2','plan':small.model_dump(),
                  'inputs':inputs.model_dump(),'calculation':calculate(small,inputs)}
        with patch.object(estimate_ui,'load_profile',return_value=(Profile(),1)), \
             patch.object(estimate_ui,'save_estimation') as save, \
             patch.object(estimate_ui,'build_estimation_graph') as graph:
            app=AppTest.from_string("import streamlit as st\nfrom estimate_ui import render_estimation\nrender_estimation(st.session_state['saved'])",default_timeout=10)
            app.session_state['saved']={'workspace':'demo','profile_revision':1,'run_id':'fractional-test',
                'estimate_revision':1,'result':{'analysis':ANALYSIS,'matching':MATCH,'estimation':estimate}}
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(any(e.label=='Why these effort ranges?' for e in app.expander))
            text=' '.join(str(x.value) for x in app.markdown)
            self.assertIn(small.tasks[0].hours_min_basis,text)
            self.assertIn(small.tasks[0].hours_max_basis,text)
            self.assertEqual(next(n.value for n in app.number_input if n.label=='Base hours — minimum'),0.1)
            graph.assert_not_called()
            save.assert_not_called()

    def test_old_saved_estimate_gets_task_prices_without_writing_or_using_cached_totals(self):
        inputs=EstimateInputs(weekly_hours=10,contingency_percent=20,project_hourly_rate_usd=15)
        calc=calculate(plan(),inputs)
        calc.pop('task_breakdown')  # Previously saved calculation shape.
        calc['total_hours']={'min':999,'max':999}  # Never trust a cached display total.
        estimate={'contract_version':'delivery-estimate-v2','plan':plan().model_dump(),
                  'inputs':inputs.model_dump(),'calculation':calc,'origin':'model_draft'}
        with patch.object(estimate_ui,'load_profile',return_value=(Profile(),1)), \
             patch.object(estimate_ui,'save_estimation') as save, \
             patch.object(estimate_ui,'build_estimation_graph') as graph:
            app=AppTest.from_string("import streamlit as st\nfrom estimate_ui import render_estimation\nrender_estimation(st.session_state['saved'])",default_timeout=10)
            app.session_state['saved']={'workspace':'demo','profile_revision':1,'run_id':'saved-test',
                'estimate_revision':1,'result':{'analysis':ANALYSIS,'matching':MATCH,'estimation':estimate}}
            app.run()
            self.assertFalse(app.exception)
            effort=next(m for m in app.metric if m.label=='Effort including contingency')
            self.assertEqual(effort.value,'12–24 h')
            row=app.dataframe[0].value.iloc[0]
            self.assertEqual(row['Indicative cost (USD)'],'$180.00–$360.00')
            self.assertEqual(row['With contingency'],'12–24 h')
            self.assertEqual(app.session_state['saved']['result']['estimation']['calculation']['total_hours']['max'],999)
            graph.assert_not_called()
            save.assert_not_called()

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
