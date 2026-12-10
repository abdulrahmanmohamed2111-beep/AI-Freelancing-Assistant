"""Editable quote suggestions derived from the delivery estimate, never an LLM."""
from decimal import Decimal,ROUND_HALF_UP,ROUND_FLOOR
from assistant_core.estimation import EstimatePlan,EstimateInputs,calculate

def estimate_quote(estimation):
    plan=EstimatePlan.model_validate(estimation['plan'])
    amounts=calculate(plan,EstimateInputs.model_validate(estimation['inputs']))
    cost=amounts['cost_usd']
    total=None if cost is None else ((Decimal(str(cost['min']))+Decimal(str(cost['max'])))/2).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    return total,cost

def suggest_milestones(tasks,total):
    """One proposed payment milestone per task; exact cents, positive payments.

    Allocate cents proportionally to midpoint base effort, using largest
    remainders for deterministic rounding and a minimum cent per stage.
    A uniform contingency/rate does not change the proportional effort weights.
    """
    if not tasks:raise ValueError('No delivery tasks are available for payment suggestions.')
    if total is None or Decimal(str(total))==0:
        return [{'title':t['title'],'amount_usd':None,'task_indices':[i]} for i,t in enumerate(tasks)]
    amount=Decimal(str(total))
    if not amount.is_finite() or amount<=0 or amount!=amount.quantize(Decimal('.01')):
        raise ValueError('Enter a positive project quote with at most two decimal places.')
    cents=int(amount*100)
    if cents<len(tasks):raise ValueError('The quote must allow at least USD 0.01 per milestone. Increase it or combine milestones.')
    weights=[(Decimal(str(t['hours_min']))+Decimal(str(t['hours_max'])))/2 for t in tasks]
    if any(not w.is_finite() or w<=0 for w in weights):raise ValueError('Task effort must be positive to suggest payments.')
    shares=[Decimal(cents)*w/sum(weights) for w in weights]
    allocated=[int(s.to_integral_value(rounding=ROUND_FLOOR)) for s in shares]
    order=sorted(range(len(tasks)),key=lambda i:shares[i]-int(shares[i]),reverse=True)
    for i in order[:cents-sum(allocated)]:allocated[i]+=1
    for i in range(len(tasks)):
        if allocated[i]==0:
            donor=max(range(len(tasks)),key=lambda j:allocated[j])
            allocated[donor]-=1;allocated[i]=1
    return [{'title':t['title'],'amount_usd':str((Decimal(c)/100).quantize(Decimal('.01'))),'task_indices':[i]}
        for i,(t,c) in enumerate(zip(tasks,allocated))]
