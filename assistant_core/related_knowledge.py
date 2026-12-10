"""Declared, narrow knowledge relationships; never evidence of tool delivery."""
import re

POLICY_VERSION='related-knowledge-2026-12-07.1'
# Only simple, normalized storage/tool requirements qualify. Unknown or
# qualified requirements keep their model assessment.
SQL_TARGETS={'technology.sqlite':'SQLite','technology.postgresql':'PostgreSQL',
             'technology.mysql':'MySQL'}
SKILL_LINE=re.compile(r'^\s*(?:[-•]\s*)?(?:skills|technical skills|data|databases|database skills)\s*:\s*(.+?)\s*$',re.I)


def listed_sql_quote(content):
    for line in content.splitlines():
        match=SKILL_LINE.fullmatch(line)
        if match and any(item.strip().casefold()=='sql'
                         for item in re.split(r'[,;|•]',match[1])):
            return line.strip()
    return None


def related_sql_knowledge(requirement,candidates):
    target=SQL_TARGETS.get(requirement.get('unit_key'))
    if target is None:
        return None
    for candidate in candidates:
        quote=listed_sql_quote(candidate['content'])
        if quote:
            return {'status':'transferable','covered_parts':[],
                'transferable_parts':['Self-reported SQL knowledge'],
                'explanation':f'SQL is explicitly listed in the profile. The declared knowledge policy treats SQL as related to {target}; this does not demonstrate using {target} or delivering database storage.',
                'gaps':[f'{target} usage and storage implementation remain unverified.'],
                'evidence':[{'chunk_id':candidate['chunk_id'],'quote':quote}]}
    return None
