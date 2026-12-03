"""Client-facing proposal contracts. No LLM calls, file export or DB writes."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator,field_validator

from assistant_core.estimation import EstimateInputs, EstimatePlan, calculate, validate_plan
from assistant_core.evidence import source_span
from assistant_core.schemas import capability_requirements
from assistant_core.access import validate_workspace_id,require_workspace


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class StageReferences(Contract):
    workspace_id: str
    job_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    job_version: int = Field(ge=1)
    profile_revision: int = Field(ge=1)
    analysis_revision: int = Field(ge=1)
    matching_revision: int = Field(ge=1)
    estimation_revision: int = Field(ge=1)

    @field_validator('workspace_id')
    @classmethod
    def valid_workspace(cls,value):
        validate_workspace_id(value)
        return value


class ClientTaskCopy(Contract):
    task_index: int = Field(ge=0)
    title: str = Field(min_length=1,max_length=160)
    description: str = Field(min_length=1,max_length=2000)
    deliverables: list[str] = Field(min_length=1)


class ClientSelection(Contract):
    """Explicit client copy; never auto-populated from private estimate prose."""
    title: str = Field(min_length=1,max_length=160)
    objective: str = Field(min_length=1,max_length=3000)
    tasks: list[ClientTaskCopy] = Field(min_length=1,max_length=25)
    assumptions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    questions_for_client: list[str] = Field(default_factory=list)


class PaymentMilestone(Contract):
    title: str = Field(min_length=1,max_length=160)
    amount_usd: Decimal = Field(gt=0,max_digits=12,decimal_places=2)
    task_indices: list[int] = Field(min_length=1)


class ProjectPricing(Contract):
    method: Literal["unpriced", "fixed", "milestones"] = "unpriced"
    currency: Literal["USD"] = "USD"
    total_usd: Decimal | None = Field(default=None,gt=0,max_digits=12,decimal_places=2)
    milestones: list[PaymentMilestone] = Field(default_factory=list)

    @model_validator(mode="after")
    def amounts(self):
        if self.method=="unpriced":
            if self.total_usd is not None or self.milestones:
                raise ValueError("Unpriced proposals cannot contain quoted amounts.")
        elif self.total_usd is None:
            raise ValueError("A priced proposal needs a project total.")
        if self.method=="milestones" and not self.milestones:
            raise ValueError("Milestone pricing needs at least one milestone.")
        if self.milestones and sum((m.amount_usd for m in self.milestones),Decimal(0))!=self.total_usd:
            raise ValueError("Milestone amounts must equal the project total exactly.")
        return self


class SourceFact(Contract):
    id: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class ClientTask(ClientTaskCopy):
    requirement_indices: list[int]
    hours_min: float = Field(gt=0)
    hours_max: float = Field(gt=0)
    depends_on_task_indices: list[int]


class ClientRequirement(Contract):
    requirement_index: int = Field(ge=0)
    description: str = Field(min_length=1)


class HourRange(Contract):
    min: float = Field(gt=0)
    max: float = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.max<self.min:
            raise ValueError("Range maximum must not be below minimum.")
        return self


class ProposalContext(Contract):
    contract_version: Literal["proposal-context-v1"] = "proposal-context-v1"
    language: Literal["en"] = "en"
    references: StageReferences
    title: str
    objective: str
    requirements: list[ClientRequirement]
    tasks: list[ClientTask]
    total_hours: HourRange
    calendar_weeks: HourRange | None
    pricing: ProjectPricing
    assumptions: list[str]
    exclusions: list[str]
    questions_for_client: list[str]
    selected_experience_facts: list[SourceFact]


def prepare_proposal_context(references, analysis, estimation, selection, pricing, *, selected_facts=(), retrieval=()):
    """Create an allowlisted client context; the DB caller must verify run freshness.

    Client copy is an explicit input, not a dump of the estimate's free text.
    Matching scores/gaps, private notes, CV contents and raw model responses have
    no fields in this contract. Numbers are recalculated from the source estimate.
    Source quote validation establishes traceability, not semantic truth of claims.
    """
    refs=StageReferences.model_validate(references)
    require_workspace(refs.workspace_id)
    if estimation.get("contract_version")!="delivery-estimate-v2":
        raise ValueError("Review and save a delivery-only estimate before preparing a client proposal.")
    client=ClientSelection.model_validate(selection)
    quote=ProjectPricing.model_validate(pricing)
    plan=validate_plan(EstimatePlan.model_validate(estimation["plan"]),analysis)
    inputs=EstimateInputs.model_validate(estimation["inputs"])
    amounts=calculate(plan,inputs)  # Never trust a stale/tampered cached calculation.
    expected=set(range(len(plan.tasks)))
    if len(client.tasks)!=len(expected) or {t.task_index for t in client.tasks}!=expected:
        raise ValueError("Client task copy must cover every estimate task exactly once.")
    for task in client.tasks:
        if any(not text.strip() for text in task.deliverables):
            raise ValueError("Client deliverables must not be blank.")
    for milestone in quote.milestones:
        if not set(milestone.task_indices)<=expected or len(set(milestone.task_indices))!=len(milestone.task_indices):
            raise ValueError("A payment milestone references an invalid task.")
    pool={}
    for item in retrieval:
        for candidate in item["candidates"]:
            if candidate["chunk_id"] in pool and pool[candidate["chunk_id"]]!=candidate:
                # Similarity can legitimately differ between requirement queries.
                previous=pool[candidate["chunk_id"]]
                if previous["content"]!=candidate["content"] or previous["metadata"]!=candidate["metadata"]:
                    raise ValueError("Conflicting evidence chunks.")
            pool[candidate["chunk_id"]]=candidate
    facts=[]
    for value in selected_facts:
        fact=SourceFact.model_validate(value).model_copy(deep=True)
        candidate=pool.get(fact.chunk_id)
        if candidate is None:
            raise ValueError("Selected experience cites unavailable evidence.")
        metadata=candidate["metadata"]
        if metadata.get("profile_revision")!=refs.profile_revision or metadata.get("synthetic")!=(refs.workspace_id=="demo"):
            raise ValueError("Selected evidence does not match the profile version or workspace.")
        fact.quote=source_span(fact.quote,candidate["content"])
        facts.append(fact)
    if len({f.id for f in facts})!=len(facts):
        raise ValueError("Selected experience fact IDs must be unique.")
    tasks=[]
    for copy in sorted(client.tasks,key=lambda t:t.task_index):
        task=plan.tasks[copy.task_index]
        tasks.append(ClientTask(**copy.model_dump(),requirement_indices=task.requirement_indices,
                    hours_min=task.hours_min,hours_max=task.hours_max,
                    depends_on_task_indices=task.depends_on_task_indices))
    return ProposalContext(references=refs,title=client.title,objective=client.objective,
        requirements=[ClientRequirement(requirement_index=i,description=r["description"])
                      for i,r in enumerate(capability_requirements(analysis))],
        tasks=tasks,total_hours=amounts["total_hours"],calendar_weeks=amounts["calendar_weeks"],
        pricing=quote,assumptions=client.assumptions,exclusions=client.exclusions,
        questions_for_client=client.questions_for_client,selected_experience_facts=facts)


class ExperienceClaim(Contract):
    text: str = Field(min_length=1)
    source_fact_ids: list[str] = Field(min_length=1)


class ProposalDraft(Contract):
    contract_version: Literal["proposal-draft-v1"] = "proposal-draft-v1"
    language: Literal["en"] = "en"
    references: StageReferences
    technical_text: str = Field(min_length=1,max_length=30000)
    financial_details: ProjectPricing
    experience_claims: list[ExperienceClaim] = Field(default_factory=list)
    approval_status: Literal["draft"] = "draft"


def validate_proposal_draft(raw, context):
    """Structural gate for a future generator; final factual review is separate."""
    context=ProposalContext.model_validate(context)
    draft=ProposalDraft.model_validate(raw)
    if draft.references!=context.references:
        raise ValueError("Proposal source revisions do not match its client context.")
    if draft.financial_details!=context.pricing:
        raise ValueError("The model cannot change the selected project price or payment schedule.")
    known={f.id for f in context.selected_experience_facts}
    for claim in draft.experience_claims:
        if not set(claim.source_fact_ids)<=known:
            raise ValueError("An experience claim cites an unavailable source fact.")
    return draft
