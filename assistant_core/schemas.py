from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field
from assistant_core.evidence import source_span


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=1)
    kind: Literal["explicit", "inferred"]
    category: Literal["capability", "constraint"] = "capability"
    evidence_quote: str = Field(description="Exact quote from the job supporting this item")


class Deliverable(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=1, max_length=1000)
    evidence_quote: str = Field(min_length=1, description="Exact job quote supporting this requested output")


class JobAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    requirements: list[Requirement]
    tasks: list[str]
    missing_information: list[str]
    budget: str | None
    deadline: str | None
    deliverables: list[Deliverable] = Field(default_factory=list,
        description="Concrete client-requested outputs, each supported by an original job quote; exclude out-of-scope work")
    suggested_files: list[str] = Field(default_factory=list,
        description="Optional suggested relative output file paths; never client requirements unless explicitly requested. Use [] when files are not useful for this job.")


def validate_analysis(raw: str, job_text: str) -> JobAnalysis:
    analysis = JobAnalysis.model_validate_json(raw)
    for deliverable in analysis.deliverables:
        deliverable.evidence_quote = source_span(deliverable.evidence_quote, job_text)
    for requirement in analysis.requirements:
        requirement.evidence_quote = source_span(requirement.evidence_quote, job_text)
        # Narrow normalization of a verified, standalone English scope statement.
        # Do not rewrite mixed clauses or infer a positive skill from an exclusion.
        quote = re.sub(r"\s+", " ", requirement.evidence_quote).strip()
        if re.fullmatch(r"[\w][\w /&+()'-]*?\s+(?:(?:is|are) not (?:included|required)|(?:is|are) (?:excluded|out of scope))[.!]?",quote,re.I):
            requirement.kind = "explicit"
            requirement.category = "constraint"
    return analysis


def capability_requirements(analysis):
    return [r for r in analysis["requirements"] if r["kind"] == "explicit" and r.get("category","capability") == "capability"]
