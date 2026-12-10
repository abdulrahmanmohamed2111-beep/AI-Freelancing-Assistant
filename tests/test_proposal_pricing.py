import copy,unittest
from decimal import Decimal
from test_proposal_contracts import inputs
from assistant_core.proposal_pricing import estimate_quote,suggest_milestones

class ProposalPricingTests(unittest.TestCase):
    def test_quote_uses_recomputed_estimate_range_not_stale_cached_price(self):
        estimate=inputs()[2];estimate['inputs']['project_hourly_rate_usd']=10
        estimate['calculation']={'cost_usd':{'min':999,'max':999}}
        quote,cost=estimate_quote(estimate)
        self.assertEqual(cost,{'min':120,'max':240})
        self.assertEqual(quote,Decimal('180.00'))

    def test_no_rate_means_no_invented_quote_or_stage_prices(self):
        estimate=inputs()[2];quote,cost=estimate_quote(estimate)
        self.assertIsNone(quote);self.assertIsNone(cost)
        stages=suggest_milestones(estimate['plan']['tasks'],quote)
        self.assertEqual(stages[0]['title'],estimate['plan']['tasks'][0]['title'])
        self.assertIsNone(stages[0]['amount_usd'])

    def test_custom_quote_is_split_by_effort_and_keeps_exact_total(self):
        tasks=[{'title':'Design','hours_min':1,'hours_max':1},
               {'title':'Delivery','hours_min':3,'hours_max':3}]
        original=copy.deepcopy(tasks)
        rows=suggest_milestones(tasks,100)
        self.assertEqual([r['amount_usd'] for r in rows],['25.00','75.00'])
        self.assertEqual([r['task_indices'] for r in rows],[[0],[1]])
        self.assertEqual(tasks,original)

    def test_rounding_and_small_quotes_remain_positive_and_sum_exactly(self):
        for total,weights in [('100.00',[1,1,1]),('0.03',[10000,1,1]),('0.10',[1]*7)]:
            tasks=[{'title':str(i),'hours_min':w,'hours_max':w} for i,w in enumerate(weights)]
            with self.subTest(total=total):
                rows=suggest_milestones(tasks,total)
                amounts=[Decimal(r['amount_usd']) for r in rows]
                self.assertTrue(all(a>0 for a in amounts))
                self.assertEqual(sum(amounts),Decimal(total))
                self.assertEqual(rows,suggest_milestones(tasks,total))

    def test_invalid_or_insufficient_prices_are_rejected(self):
        tasks=[{'title':'a','hours_min':1,'hours_max':1}]*3
        for total in ['-1','NaN','Infinity','1.001','0.02']:
            with self.subTest(total=total),self.assertRaises(ValueError):suggest_milestones(tasks,total)
