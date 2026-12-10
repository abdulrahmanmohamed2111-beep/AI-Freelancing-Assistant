"""Let models select source excerpts; resolve their exact text in code."""
import copy
import json
import re


INSTRUCTIONS = '''
CITATION OUTPUT FORMAT: evidence entries contain ONLY excerpt_id, selected
from source_chunks[].excerpts. Each excerpt has its exact text and an ID.
Do not write chunk_id or quote yourself. Code resolves the selected ID to the
original chunk and exact source text. Use only excerpts belonging to this
requirement's allowed_chunk_ids. Empty evidence=[] is correct when unsupported.
An existing draft may show resolved chunk_id/quote; your NEW output still uses
excerpt_id. An excerpt's existence proves only those words, not your interpretation.
Read surrounding excerpts to preserve negation, training context and limitations.
Never attribute job wording, an unstated tool or an unstated activity to the CV.
For missing evidence, say the requested work is not documented; avoid invented
descriptions of other things the candidate supposedly did.
'''


def catalog(retrieval):
    found = {}
    for item in retrieval:
        for candidate in item['candidates']:
            chunk_id, content = candidate['chunk_id'], candidate['content']
            # Continuous original spans, retaining negation and nearby context.
            boundaries = [m.end() for m in re.finditer(r'(?<=[.!?;])\s+|\n+', content)] + [len(content)]
            start = 0
            for end in boundaries:
                if end - start < 120 and end != len(content):
                    continue
                text = content[start:end].strip()
                if text:
                    key = f'{chunk_id}:{start}'
                    found[key] = {'chunk_id': chunk_id, 'quote': text}
                start = end
    return found


def generation_request(payload, schema, retrieval):
    excerpts = catalog(retrieval)
    data = json.loads(payload)
    if 'unverified_requirements' in data:
        # Transfer review used to repeat 3 full CV chunks per requirement.
        # Send one shared catalog, retaining EACH requirement's allow-list.
        pool = {}
        for item in data['unverified_requirements']:
            for chunk in item.pop('source_chunks', []):
                pool[chunk['chunk_id']] = chunk
        data['source_chunks'] = list(pool.values())

    def annotate(value):
        if isinstance(value, list):
            return [annotate(v) for v in value]
        if not isinstance(value, dict):
            return value
        result = {key: annotate(v) for key, v in value.items()}
        if 'chunk_id' in value and 'content' in value:
            result.pop('content', None)
            result['excerpts'] = [{'excerpt_id': key, 'text': entry['quote']}
                                  for key, entry in excerpts.items() if entry['chunk_id'] == value['chunk_id']]
        return result

    schema = copy.deepcopy(schema)
    schema['$defs']['Evidence'] = {
        'type': 'object', 'additionalProperties': False,
        'properties': {'excerpt_id': {'type': 'string', 'enum': list(excerpts) or ['NO_SOURCE_AVAILABLE']}},
        'required': ['excerpt_id']}
    # Enforce status-dependent evidence contracts at generation time as well
    # as in the canonical validator. Positive claims cannot use empty evidence.
    definition = schema['$defs'].get('RequirementMatch')
    indices=[item['requirement_index'] for item in retrieval]
    list_field='requirements' if 'requirements' in schema.get('properties',{}) else 'decisions'
    schema['properties'][list_field].update(minItems=len(indices),maxItems=len(indices))
    if definition:
        variants = []
        for status in ('supported', 'partial', 'transferable', 'missing'):
            branch = copy.deepcopy(definition)
            props = branch['properties']
            props['requirement_index']['enum']=indices
            props['status'] = {'type': 'string', 'enum': [status]}
            props['explanation']['minLength'] = 1
            for field in ('gaps', 'covered_parts', 'transferable_parts'):
                props[field]['items']['minLength'] = 1
            if status == 'missing':
                props['evidence']['maxItems'] = 0
            else:
                props['evidence']['minItems'] = 1
            for field, active in [('covered_parts', status in {'supported', 'partial'}),
                                  ('transferable_parts', status == 'transferable'),
                                  ('gaps', status != 'supported')]:
                props[field]['minItems' if active else 'maxItems'] = 1 if active else 0
            branch['required'] = list(props)
            # Let the model articulate its evidence comparison before committing
            # to a status token. Canonical validation and stored fields stay the same.
            order=('requirement_index','explanation','covered_parts','transferable_parts','gaps','evidence','status')
            branch['properties']={key:props[key] for key in order}
            variants.append(branch)
        schema['$defs']['RequirementMatch'] = {'anyOf': variants}
    definition = schema['$defs'].get('TransferDecision')
    if definition:
        variants = []
        for relation in ('related', 'none'):
            branch = copy.deepcopy(definition)
            props = branch['properties']
            props['requirement_index']['enum']=indices
            props['relation'] = {'type': 'string', 'enum': [relation]}
            props['basis'] = {'type': 'string', 'enum': ['project', 'self_reported'] if relation == 'related' else ['none']}
            for field in ('capabilities', 'evidence'):
                props[field]['minItems' if relation == 'related' else 'maxItems'] = 1 if relation == 'related' else 0
            if relation == 'related':
                props['gaps']['minItems'] = 1
            for field in ('capabilities', 'gaps'):
                props[field]['items']['minLength'] = 1
            branch['required'] = list(props)
            order=('requirement_index','explanation','capabilities','gaps','evidence','basis','relation')
            branch['properties']={key:props[key] for key in order}
            variants.append(branch)
        schema['$defs']['TransferDecision'] = {'anyOf': variants}
    return json.dumps(annotate(data)), schema, excerpts


def resolve(raw, excerpts):
    data = json.loads(raw)
    if not isinstance(data, dict):
        return raw  # Normal schema validation will reject this.
    items = data.get('requirements', data.get('decisions', []))
    if not isinstance(items, list):
        return raw
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get('evidence'), list):
            continue
        resolved = []
        for entry in item['evidence']:
            if isinstance(entry, dict) and 'excerpt_id' in entry:
                if set(entry) != {'excerpt_id'} or not isinstance(entry['excerpt_id'], str) or entry['excerpt_id'] not in excerpts:
                    raise ValueError('Select a valid excerpt_id from the supplied source excerpts; do not invent or combine IDs.')
                resolved.append(dict(excerpts[entry['excerpt_id']]))
            else:
                # Backward compatible canonical responses still undergo exact
                # quote and per-requirement chunk validation by the caller.
                resolved.append(entry)
        item['evidence'] = resolved
    return json.dumps(data)
