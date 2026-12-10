from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field
from assistant_core.evidence import source_span
from assistant_core.requirement_units import normalize_requirements,UNITS_VERSION
from assistant_core.priorities import PriorityResult
from assistant_core.scope import preserve_exclusions,complete_obligations,delivery_role


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=1)
    kind: Literal["explicit", "inferred"]
    category: Literal["capability", "constraint"] = "capability"
    assessment_role: Literal['work','handover','delivery_term','scope_constraint'] = Field(default='work',
        description='work: actual skills, implementation, writing, testing or substantive outputs; handover: packaging/export/transfer of existing work; delivery_term: file format, feedback rounds or other delivery conditions; scope_constraint: exclusions/commercial/schedule conditions. Legacy entries default to work.')
    scope_effect: Literal['none','not_required','prohibited'] = Field(default='none',description='Server-managed scope strength; do not generate')
    evidence_quote: str = Field(description="Exact quote from the job supporting this item")
    unit_key: str = Field(default='',description='Server-managed comparison key; leave empty')


class Deliverable(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=1, max_length=1000)
    evidence_quote: str = Field(min_length=1, description="Exact job quote supporting this requested output")
    assessment_role: Literal['work','handover','delivery_term'] = Field(default='work',
        description='Substantive produced output/content is work; transfer/export existing files is handover; file format alone is a delivery_term. Names not requested by the client belong in suggested_files.')


class JobAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    requirements: list[Requirement]
    tasks: list[str]
    missing_information: list[str]
    budget: str | None
    deadline: str | None
    normalization_version: str = Field(default='',description='Server-managed normalization version; leave empty')
    priority_review: PriorityResult | None = Field(default=None,description='Server-managed priority review; return null')
    deliverables: list[Deliverable] = Field(default_factory=list,
        description="Concrete client-requested outputs, each supported by an original job quote; exclude out-of-scope work")
    suggested_files: list[str] = Field(default_factory=list,
        description="Optional suggested relative output file paths; never client requirements unless explicitly requested. Use [] when files are not useful for this job.")


class GeneratedRequirement(Requirement):
    # Saved legacy analyses keep their read defaults. NEW model output must
    # explicitly distinguish capabilities from constraints on either provider.
    category: Literal['capability', 'constraint'] = Field(description='capability: ALL requested work, tools, outputs and positive quality/format/quantity/revision conditions. constraint: ONLY excluded work and commercial/schedule/location/access terms.')


class AnalysisDraft(JobAnalysis):
    requirements: list[GeneratedRequirement]


def validate_analysis(raw: str, job_text: str) -> JobAnalysis:
    analysis = AnalysisDraft.model_validate_json(raw)
    for deliverable in analysis.deliverables:
        deliverable.evidence_quote = source_span(deliverable.evidence_quote, job_text)
        deliverable.assessment_role=delivery_role(deliverable.description,deliverable.evidence_quote,deliverable.assessment_role)
    for requirement in analysis.requirements:
        requirement.evidence_quote = source_span(requirement.evidence_quote, job_text)
        if 'assessment_role' in requirement.model_fields_set:
            requirement.category='constraint' if requirement.assessment_role=='scope_constraint' else 'capability'
    analysis.requirements=[Requirement.model_validate(item) for item in normalize_requirements(
        preserve_exclusions(complete_obligations([r.model_dump() for r in analysis.requirements],
            [d.model_dump() for d in analysis.deliverables],job_text),job_text),job_text)]
    analysis.normalization_version=UNITS_VERSION
    analysis.priority_review=None
    return analysis


def capability_requirements(analysis):
    return [r for r in analysis["requirements"] if r["kind"] == "explicit" and r.get("category","capability") == "capability"]


def experience_requirements(analysis):
    """Keep canonical capability indices stable for downstream task mappings."""
    return {i:r for i,r in enumerate(capability_requirements(analysis))
            if r.get('assessment_role','work')=='work'}
