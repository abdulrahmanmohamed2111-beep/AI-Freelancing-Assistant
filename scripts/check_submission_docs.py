"""Offline handover checks; no database/model calls and no private-file scanning."""
import ast
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]


def inventory():
    result = []
    for source in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8-sig"))
        cases = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                cases.extend(
                    f"{node.name}.{method.name}"
                    for method in node.body
                    if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and method.name.startswith("test_")
                )
        result.append({"module": source.stem,
                       "file": source.relative_to(ROOT).as_posix(),
                       "count": len(cases), "cases": cases})
    return result


def constants(source):
    result = {}
    for node in ast.parse(source.read_text(encoding="utf-8-sig")).body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    result[target.id] = node.value.value
    return result


def main():
    errors = []
    required = ["README.md", "ARCHITECTURE.md", "EVALUATION.md", "docs/README.md",
                "docs/FINAL_DOCUMENTATION.md", "docs/AGENTS.md", "docs/FILE_GUIDE.md",
                "docs/TESTING.md", "docs/UI_GUIDE.md", "docs/PLAN_VS_DELIVERY.md",
                "docs/testing/MANUAL_CASES.md", "docs/archive/README.md",
                "docs/archive/AI_Freelancing_Initial_Documentation.docx"]
    errors.extend(f"Missing handover file: {name}" for name in required if not (ROOT / name).is_file())

    # Only active documentation: archived copies intentionally preserve old wording.
    documents = list(ROOT.glob("*.md"))
    documents += [p for p in (ROOT / "docs").rglob("*.md")
                  if "archive" not in p.relative_to(ROOT / "docs").parts]
    documents += list((ROOT / "fixtures").rglob("*.md"))
    checked_links = 0
    for document in documents:
        text = re.sub(r"(?ms)^```.*?^```[^\n]*", "", document.read_text(encoding="utf-8-sig"))
        for match in re.finditer(r"\[[^\]\n]+\]\(([^)\n]+)\)", text):
            target = match.group(1).strip().split(' "', 1)[0].strip("<>")
            parsed = urlparse(target)
            if parsed.scheme or target.startswith(("#", "//")):
                continue
            resolved = (document.parent / unquote(parsed.path)).resolve()
            if not resolved.is_relative_to(ROOT):
                errors.append(f"Link leaves repository: {document.relative_to(ROOT)} -> {target}")
            elif not resolved.exists():
                errors.append(f"Broken local link: {document.relative_to(ROOT)} -> {target}")
            checked_links += 1

    policy_files = {
        "requirement_units.py": ["UNITS_VERSION"], "priorities.py": ["VERSION"],
        "matching.py": ["RUBRIC_VERSION", "SCORING_VERSION"],
        "related_knowledge.py": ["POLICY_VERSION"], "estimation.py": ["ESTIMATOR_VERSION"],
        "proposal.py": ["VERSION"], "reviewer.py": ["VERSION"],
    }
    reference = (ROOT / "docs/AGENTS.md").read_text(encoding="utf-8")
    for filename, names in policy_files.items():
        values = constants(ROOT / "assistant_core" / filename)
        for name in names:
            if str(values[name]) not in reference:
                errors.append(f"Agent reference needs current {filename}:{name}")

    evidence_path = ROOT / "docs/testing/submission-checks-2026-12-11.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    current = inventory()
    if current != evidence["test_inventory"]:
        errors.append("Test methods changed; rerun the suite and update the dated evidence record.")
    if sum(item["count"] for item in current) != evidence["unit_ui"]["passed"]:
        errors.append("Stored unit-test total does not match its method inventory.")
    archive = ROOT / "docs/archive/AI_Freelancing_Initial_Documentation.docx"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest not in (ROOT / "docs/archive/README.md").read_text(encoding="utf-8"):
        errors.append("Original-plan archive hash differs from its recorded baseline.")

    if errors:
        for error in errors:
            print("FAIL:", error)
        return 1
    print(f"PASS: {len(documents)} current Markdown files, {checked_links} local links, "
          f"policy versions, {sum(item['count'] for item in current)} test identifiers and original-plan hash.")
    print("Offline structural checks only; not semantic, external-link or visual validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
