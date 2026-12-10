"""Generated job citations select original clauses, never rewrite them."""
import copy
import json
from assistant_core.scope import source_clauses


INSTRUCTIONS = '''
SOURCE REFERENCES: Each requirement and deliverable uses source_index from the
source_catalog. Select the entry supporting that item; code copies its exact
original text. Do not generate evidence_quote or abbreviate source wording.
One entry may support several distinct obligations. Extract ALL of them,
including named tools and languages. Read every catalog entry before returning.
Positive quality, format, quantity, accessibility, verification and revision
requirements belong to capability, even if described as project constraints.
Use category=constraint ONLY for exclusions or non-capability commercial,
schedule, access, location and availability terms. Never drop a requested
deliverable because its format/quantity is a limitation.
Every requirement MUST include assessment_role. Classify the actual obligation,
not its first verb: a cleaned dataset, a report, tests, an interface or written
instructions are work even when phrased 'deliver'. handover means only packaging,
exporting or transferring already-created work/source files. delivery_term means
editable format, a feedback revision allowance or similar delivery conditions;
these are planned obligations, not proof that prior CVs mention handing over a
file or performing a revision. scope_constraint covers exclusions/commercial
conditions. Core document authoring remains work; Word format alone is a term.
Not required/not included is NOT a prohibition. Preserve that wording and do not
invent 'only', forbidden tools, forms or additional outputs from ordinary scope.
Negative quality conditions (do not accept invalid records) are work, not scope
exclusions. Unknown cleaning/removal policies belong in missing_information.
'''


def prepare(job, schema):
    sources = source_clauses(job)
    schema = copy.deepcopy(schema)
    for field in ('normalization_version', 'priority_review'):
        schema['properties'].pop(field, None)
        schema['required'] = [key for key in schema['required'] if key != field]
    definitions = schema.get('$defs', {})
    for name in ('Requirement', 'GeneratedRequirement', 'Deliverable'):
        definition = definitions.get(name)
        if not definition:
            continue
        definition['properties'].pop('evidence_quote', None)
        definition['properties'].pop('unit_key', None)
        definition['properties'].pop('scope_effect', None)
        definition['properties']['source_index'] = {'type': 'integer', 'enum': list(range(len(sources)))}
        definition['required'] = [key for key in definition.get('required', []) if key not in {'evidence_quote', 'unit_key','scope_effect'}] + ['source_index']
        if name != 'Deliverable' and 'assessment_role' not in definition['required']:
            definition['required'].append('assessment_role')
    used = set()

    def referenced(value):
        if isinstance(value, dict):
            if '$ref' in value:
                name = value['$ref'].rsplit('/', 1)[-1]
                if name not in used:
                    used.add(name)
                    referenced(definitions[name])
            for key, part in value.items():
                if key != '$defs':
                    referenced(part)
        elif isinstance(value, list):
            for part in value:
                referenced(part)

    referenced(schema)
    schema['$defs'] = {key: definition for key, definition in definitions.items() if key in used}
    payload = {'source_catalog': [{'source_index': i, 'text': text} for i, text in enumerate(sources)]}
    return payload, schema, sources


def resolve(raw, sources):
    data = json.loads(raw)
    if not isinstance(data, dict):
        return raw
    for field in ('requirements', 'deliverables'):
        if not isinstance(data.get(field), list):
            continue
        for item in data[field]:
            if field=='requirements' and isinstance(item,dict) and 'assessment_role' not in item:
                raise ValueError('Every generated requirement needs an explicit assessment_role.')
            if not isinstance(item, dict) or 'source_index' not in item:
                continue  # Canonical compatible-provider output is still source-validated.
            index = item.pop('source_index')
            if 'evidence_quote' in item or type(index) is not int or not 0 <= index < len(sources):
                raise ValueError('Invalid original job source index.')
            item['evidence_quote'] = sources[index]
    return json.dumps(data)
