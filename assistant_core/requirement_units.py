"""Conservative normalization of unambiguous English requirement templates.

Unknown wording/qualifications stay intact. No corpus or profile data is used.
Normalization runs only on NEW validated analyses, never on saved run reads.
"""
from hashlib import sha256
import re
from assistant_core.scope import instruction_clauses

UNITS_VERSION='requirement-units-2026-12-10.3'
LANGUAGES={'python':'Python','javascript':'JavaScript','typescript':'TypeScript',
           'java':'Java','c#':'C#','go':'Go','ruby':'Ruby','php':'PHP'}
FRAMEWORKS={'fastapi':'FastAPI','flask':'Flask','django':'Django','express':'Express',
            'nestjs':'NestJS','spring boot':'Spring Boot','laravel':'Laravel','rails':'Rails'}
TOOLS={**LANGUAGES,**FRAMEWORKS,'sqlite':'SQLite','postgresql':'PostgreSQL','mysql':'MySQL',
       'sql':'SQL','react':'React','vue':'Vue','angular':'Angular','excel':'Excel','pandas':'pandas'}
GUARDED=re.compile(r'\b(?:not|without|except|unless|either|or|years?|senior|advanced|strong|expert|must|only)\b',re.I)


def units(requirement):
    quote=re.sub(r'\s+',' ',requirement['evidence_quote']).strip().rstrip('.!')
    description=requirement['description']
    if GUARDED.search(quote) or GUARDED.search(description):
        return []
    # A framework-specific API is one functional unit. Do not count a generic
    # REST API and the same framework separately just because a model split them.
    api=re.fullmatch(r'(?:Build|Create|Develop|Implement) (?:a |an )?(?P<size>small |simple |lightweight )?REST API using (?P<language>[\w+#]+) and (?P<framework>[\w .]+)',quote,re.I)
    if api and api['language'].lower() in LANGUAGES and api['framework'].lower() in FRAMEWORKS:
        lang=LANGUAGES[api['language'].lower()]
        framework=FRAMEWORKS[api['framework'].lower()]
        return [(f'language.{lang.lower()}',f'Use {lang} as the programming language',1),
                (f'framework.{framework.lower()}',f'Build a {api["size"] or ""}REST API using {framework}',2)]
    endpoints=re.fullmatch(r'(?:Create|Build|Implement) endpoints? to add and list (?P<object>[\w -]{1,80})',quote,re.I)
    if endpoints:
        obj=endpoints['object']
        if not re.search(r'\b(?:with|where|including|that|which|using)\b',obj,re.I):
            return [(f'endpoint.add.{obj.lower()}',f'Create an endpoint to add {obj}',1),
                    (f'endpoint.list.{obj.lower()}',f'Create an endpoint to list {obj}',1)]
    handover=re.fullmatch(r'Include automated tests and setup documentation',quote,re.I)
    if handover:
        return [('quality.automated_tests','Include automated tests',1),
                ('handover.setup_documentation','Include setup documentation',1)]
    singles={'include automated tests':('quality.automated_tests','Include automated tests'),
             'include setup documentation':('handover.setup_documentation','Include setup documentation')}
    if quote.lower() in singles:
        key,label=singles[quote.lower()]
        return [(key,label,1)]
    tool=re.fullmatch(r'Use (?P<name>[\w+# .]+?)(?P<suffix> as (?:the |a )?(?:programming language|framework)| for storage)?',quote,re.I)
    if tool and tool['name'].lower() in TOOLS:
        name=TOOLS[tool['name'].lower()]
        prefix='language' if name.lower() in LANGUAGES else 'framework' if name.lower() in FRAMEWORKS else 'technology'
        return [(f'{prefix}.{name.lower()}',f'Use {name}{tool["suffix"] or ""}',1)]
    return []


def normalize_requirements(requirements,job_text):
    # Audit recognized, standalone positive source statements independently of
    # the model's list. Normalizing a list alone cannot detect an omitted line.
    requirements=list(requirements)
    for sentence in instruction_clauses(job_text):
        candidate={'description':sentence,'evidence_quote':sentence,
                   'kind':'explicit','category':'capability'}
        if units(candidate):
            requirements.append(candidate)
    normalized={}
    for ordinal,requirement in enumerate(requirements):
        parts=units(requirement) if requirement['kind']=='explicit' and requirement.get('category','capability')=='capability' else []
        if not parts:
            fingerprint=re.sub(r'\s+',' ',requirement['kind']+'|'+requirement.get('category','capability')+'|'+requirement['description']+'|'+requirement['evidence_quote']).casefold()
            parts=[('source.'+sha256(fingerprint.encode()).hexdigest()[:16],requirement['description'],0)]
        start=job_text.find(requirement['evidence_quote'])
        for offset,(key,label,rank) in enumerate(parts):
            item={**requirement,'description':label,'unit_key':key}
            order=(start if start>=0 else len(job_text),ordinal,offset)
            if key not in normalized:
                normalized[key]=(order,rank,item)
            elif rank>normalized[key][1]:
                normalized[key]=(normalized[key][0],rank,item)
    return [entry[2] for entry in sorted(normalized.values(),key=lambda entry:entry[0])]
