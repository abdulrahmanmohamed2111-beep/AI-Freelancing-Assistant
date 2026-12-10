import copy
import unittest
from assistant_core.related_knowledge import listed_sql_quote,related_sql_knowledge,POLICY_VERSION
from assistant_core.matching import apply_related_knowledge,score_match


class RelatedKnowledgeTests(unittest.TestCase):
    def test_only_explicit_skill_items_qualify(self):
        for text in ['Skills: Python, SQL, Excel','Data: SQL, Microsoft Excel',
                     'Databases: PostgreSQL | SQL','Technical skills: sql; Python']:
            with self.subTest(text=text):
                self.assertEqual(listed_sql_quote(text),text)
        for text in ['Skills: NoSQL, Python','Skills to learn: SQL','No SQL experience',
                     'Skills: SQL not known','Skills: MySQL, SQLite','Job requires SQL',
                     'Built SQL queries.','Skills: SQLAlchemy','Data: No SQL skills',
                     'Skills: SQL (not experienced)']:
            with self.subTest(text=text):
                self.assertIsNone(listed_sql_quote(text))

    def test_relationships_are_narrow_and_never_direct(self):
        candidate={'chunk_id':'skills','content':'Data: SQL, Excel'}
        for target in ['sqlite','postgresql','mysql']:
            result=related_sql_knowledge({'unit_key':'technology.'+target},[candidate])
            self.assertEqual(result['status'],'transferable')
            self.assertEqual(result['covered_parts'],[])
            self.assertTrue(result['gaps'])
        for key in ['source.qualified','technology.react','quality.automated_tests',
                    'handover.setup_documentation','endpoint.add.products']:
            self.assertIsNone(related_sql_knowledge({'unit_key':key},[candidate]))

    def fixture(self):
        analysis={'requirements':[{'kind':'explicit','category':'capability',
                  'description':'Use SQLite for storage','unit_key':'technology.sqlite'}]}
        retrieval=[{'requirement_index':0,'candidates':[{'chunk_id':'skills','content':'Skills: Python, SQL, Excel'}]}]
        assessment={'requirements':[{'requirement_index':0,'status':'missing',
            'explanation':'SQLite use unverified','covered_parts':[],'transferable_parts':[],
            'gaps':['SQLite unverified'],'evidence':[]}],
            'grounding_review':{'requirements':[{'requirement_index':0,'reviewed_status':'missing'}]}}
        return assessment,analysis,retrieval

    def test_model_overlook_is_resolved_with_traceable_scoped_evidence(self):
        assessment,analysis,retrieval=self.fixture()
        before=copy.deepcopy(assessment)
        for _ in range(3):
            result=apply_related_knowledge(assessment,analysis,retrieval)
            self.assertEqual(result['requirements'][0]['evidence'],
                [{'chunk_id':'skills','quote':'Skills: Python, SQL, Excel'}])
            score=score_match(result)
            self.assertEqual((score['score'],score['related_coverage_score']),(0,50))
            self.assertEqual(result['knowledge_policy']['version'],POLICY_VERSION)
            self.assertEqual(result['transfer_review']['related_bases'],
                             [{'requirement_index':0,'basis':'self_reported'}])
        self.assertEqual(assessment,before)

    def test_no_borrowing_sources_or_overriding_direct_status(self):
        assessment,analysis,retrieval=self.fixture()
        retrieval[0]['candidates']=[]
        self.assertEqual(apply_related_knowledge(assessment,analysis,retrieval)['requirements'][0]['status'],'missing')
        assessment,analysis,retrieval=self.fixture()
        assessment['requirements'][0].update(status='supported',covered_parts=['SQLite'],gaps=[],
                    evidence=[{'chunk_id':'skills','quote':'Skills: Python, SQL, Excel'}])
        result=apply_related_knowledge(assessment,analysis,retrieval)
        self.assertEqual(result['requirements'][0]['status'],'supported')
        self.assertEqual(result['knowledge_policy']['applied_requirement_indices'],[])
