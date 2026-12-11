import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from assistant_core.schemas import validate_analysis, capability_requirements
from assistant_core.sample import SAMPLE_ANALYSIS, SAMPLE_JOB
from assistant_core.access import Principal


class DeliverableTests(unittest.TestCase):
    def test_verified_deliverable_and_source_recovery_do_not_duplicate_scope(self):
        raw=copy.deepcopy(SAMPLE_ANALYSIS)
        raw['deliverables']=[{'description':'Source code and setup documentation',
                             'evidence_quote':'Deliver the source code and setup documentation.'}]
        raw['suggested_files']=['main.py','tests/test_api.py','README.md']
        baseline=validate_analysis(json.dumps(SAMPLE_ANALYSIS),SAMPLE_JOB).model_dump()
        result=validate_analysis(json.dumps(raw),SAMPLE_JOB).model_dump()
        self.assertEqual(len(capability_requirements(result)),len(capability_requirements(baseline)))
        self.assertEqual(result['requirements'][-1]['evidence_quote'],raw['deliverables'][0]['evidence_quote'])
        self.assertEqual(result['suggested_files'],raw['suggested_files'])
        raw['deliverables'][0]['evidence_quote']='Deploy the application to AWS.'
        with self.assertRaises(ValueError):
            validate_analysis(json.dumps(raw),SAMPLE_JOB)

    def test_old_analysis_remains_readable_without_new_fields(self):
        result=validate_analysis(json.dumps(SAMPLE_ANALYSIS),SAMPLE_JOB)
        self.assertEqual(result.deliverables,[])
        self.assertEqual(result.suggested_files,[])

    def test_analysis_ui_labels_file_structure_as_a_suggestion(self):
        analysis=copy.deepcopy(SAMPLE_ANALYSIS)
        analysis['deliverables']=[{'description':'API source and documentation',
                                  'evidence_quote':'Deliver the source code and setup documentation.'}]
        analysis['suggested_files']=['main.py','tests/test_api.py','README.md']
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=10)
        app.session_state['analysis_result']={'workspace':'personal','origin':'live_service','job':SAMPLE_JOB,'seconds':1,
            'result':{'analysis':analysis,'attempts':1,'error':''}}
        with patch('assistant_core.providers.generate') as generate, \
             patch('auth_ui.require_login',return_value=Principal('test-owner','tester','personal')):
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(any(h.value=='Expected deliverables' for h in app.subheader))
            self.assertTrue(any('Suggested file structure — you can customize it.' in c.value for c in app.caption))
            tree=next(m.value for m in app.markdown if 'class="file-tree"' in m.value)
            self.assertIn('tests/</summary>',tree)
            self.assertIn('test_api.py',tree)
            self.assertIn('main.py',tree)
            self.assertIn('README.md',tree)
            generate.assert_not_called()

    def test_file_tree_groups_paths_escapes_names_and_does_not_invent_files(self):
        from ui import delivery_structure_html
        tree=delivery_structure_html(['tests/unit/test_api.py','tests/test_db.py','main.py','main.py','<img src=x>.md'])
        self.assertEqual(tree.count('tests/</summary>'),1)
        self.assertEqual(tree.count('unit/</summary>'),1)
        self.assertEqual(tree.count('main.py'),1)
        self.assertIn('&lt;img src=x&gt;.md',tree)
        self.assertNotIn('<img src=x>',tree)
        self.assertNotIn('database.py',tree)
        self.assertIn('4 files',tree)
