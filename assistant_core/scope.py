"""Source-preserving handling of standalone English exclusions.

Mixed/conditional statements remain for the model to interpret. This module
does not infer a positive skill from a negative statement.
"""
import re


def delivery_role(description, quote, proposed='work'):
    """Narrow English handover/format templates; unknown wording keeps its role.

    Never classify by 'deliver' alone: a cleaned dataset/report is actual work.
    """
    text=re.sub(r'\s+',' ',description).strip().rstrip('.;')
    source=re.sub(r'\s+',' ',quote).strip().rstrip('.;')
    if re.fullmatch(r'(?:Deliver|Provide|Submit|Return) (?:an? |the )?(?:editable )?(?:Word|PDF|PNG|JPEG|JPG)(?: document| file| format| export)?s?',source,re.I):
        return 'delivery_term'
    if re.fullmatch(r'(?:Include|Provide|Allow|Offer) (?:one|1|a single) (?:client |feedback )?(?:revision|feedback round)',text,re.I):
        return 'delivery_term'
    if (text==source and not re.search(r'\b(?:no|not|never|without|avoid|excluded?|out of scope)\b',source,re.I)
        and re.match(r'(?:Verify|Build|Create|Develop|Design|Implement|Write|Translate|Test|Validate|Extract|Report|Document)\b',source,re.I)):
        return 'work'
    if re.search(r'\b(?:deliver|provide|export|hand over|submit|return|send|package)\b',source,re.I):
        if not re.search(r'\b(?:and|with|including|containing)\b',text,re.I):
            if re.search(r'\bsource (?:files|code)\b',text,re.I) or re.search(r'\bexported\b.*\bworkflow\b',text,re.I):
                return 'handover'
    return proposed


def complete_obligations(requirements, deliverables, job):
    """Recover clearly imperative clauses and quoted outputs, without paraphrase.

    This is a conservative completeness fallback, not a semantic coverage score.
    Conditional/narrative scope remains for the extractor to interpret.
    """
    result=[]
    for item in requirements:
        item=dict(item)
        previous_role=item.get('assessment_role','work')
        item['assessment_role']=delivery_role(item['description'],item['evidence_quote'],previous_role)
        if item['assessment_role']!=previous_role:
            item['category']='constraint' if item['assessment_role']=='scope_constraint' else 'capability'
        # A client revision allowance is separate from the actual work/verification.
        quote=item['evidence_quote']
        revision=re.search(r'\s+and\s+(include (?:one|1|a single) (?:client |feedback )?(?:revision|feedback round))[.!;]?$',quote,re.I)
        if revision and item['kind']=='explicit' and item.get('category')!='constraint':
            prefix=quote[:revision.start()].strip()
            suffix=quote[revision.start(1):].strip()
            result.append({**item,'description':prefix,'evidence_quote':prefix,
                'assessment_role':delivery_role(prefix,prefix,item['assessment_role'])})
            result.append({**item,'description':suffix,'evidence_quote':suffix,'assessment_role':'delivery_term'})
        else:
            result.append(item)
    covered=[r['evidence_quote'] for r in result if r['kind']=='explicit']
    output_quotes=[d['evidence_quote'] for d in deliverables]
    for clause in instruction_clauses(job):
        if any(q in clause or clause in q for q in covered):
            continue
        if re.search(r'\b(?:if|unless|except|provided that)\b',clause,re.I):
            continue
        if re.match(r'(?:Build|Create|Develop|Design|Implement|Use|Include|Ensure|Provide|Deliver|Write|Translate|Verify|Test|Validate|Extract|Report|Preserve|Optimize)\b',clause,re.I):
            if re.match(r'(?:Deliver|Provide)\b',clause,re.I) and any(q in clause or clause in q for q in output_quotes):
                continue  # Restore each described output below, with its own role.
            result.append(dict(description=clause,evidence_quote=clause,kind='explicit',category='capability',
                               assessment_role=delivery_role(clause,clause)))
            covered.append(clause)
    for output in deliverables:
        if not any(q in output['evidence_quote'] or output['evidence_quote'] in q for q in covered):
            result.append(dict(description=output['description'],evidence_quote=output['evidence_quote'],
                kind='explicit',category='capability',assessment_role=delivery_role(output['description'],output['evidence_quote'],output.get('assessment_role','work'))))
    return result


def instruction_clauses(text):
    """Fallback recovery must not promote optional/examples/code into scope."""
    allowed=True
    fenced=False
    for line in text.splitlines():
        stripped=line.strip()
        if stripped.startswith(('```','~~~')):
            fenced=not fenced
            continue
        if fenced or stripped.startswith(('>', '"', "'", '“', '‘')):
            continue
        for clause in source_clauses(line):
            label=re.sub(r'^[#*\-\s]+','',clause).strip()
            if re.match(r'(?:Optional|Examples?|Background|References?|Suggested(?: implementation)?|Nice.to.have|Out of scope|Excluded(?: scope| features)?|Previous (?:project|implementation)|Current (?:implementation|code))\s*(?::|$)',label,re.I):
                allowed=False
                continue
            if re.match(r'(?:Requirements|Deliverables|Acceptance criteria|Requested tasks|Tasks|Scope)\s*:',label,re.I):
                allowed=True
                # A labeled instruction can be left to the model; never strip
                # a label and manufacture a different source span here.
                continue
            if stripped.startswith('#') or label.endswith(':'):
                allowed=True
            if allowed:
                yield clause


def source_clauses(text):
    return [part.strip() for part in re.split(r'(?<=[.!?;])\s+|[\r\n]+', text) if part.strip()]


def is_exclusion(text):
    text = re.sub(r'\s+', ' ', text).strip().rstrip('.!;')
    # Never discard a positive/conditional part of a mixed instruction.
    if re.search(r'\b(?:but|however|unless|except|if|until|although|instead)\b|[;.!?]', text, re.I):
        return False
    # A comma may join positive work to an exclusion, not just enumerate
    # excluded nouns. Leave unlabeled lists/mixed wording to model semantics.
    if ',' in text and not re.match(r'Excluded scope:', text, re.I):
        return False
    return bool(
        re.fullmatch(r'.+?\s+(?:is|are)\s+(?:not (?:included|required|needed)|excluded|out of scope)', text, re.I)
        or re.fullmatch(r'(?:Exclude|Excluded scope:)\s+.+', text, re.I)
    )


def preserve_exclusions(requirements, job_text):
    result = [dict(item) for item in requirements]
    for item in result:
        quote=re.sub(r'\s+',' ',item['evidence_quote']).strip()
        conditional=re.search(r'\b(?:but|however|unless|except|if|until|although|instead)\b',quote,re.I)
        not_required=(not conditional and (
            re.fullmatch(r'No\s+.+?\s+(?:is|are)\s+(?:required|needed)[.!;]?',quote,re.I)
            or is_exclusion(quote) and re.search(r'\bnot (?:required|needed|included)\b',quote,re.I)))
        if not_required:
            # Keep original modality intact, even when a draft strengthens
            # "not required" into "not allowed" or splits one exclusion list.
            item.update(description=item['evidence_quote'],kind='explicit',category='constraint',
                        assessment_role='scope_constraint',scope_effect='not_required')
        if is_exclusion(item['evidence_quote']):
            item.update(kind='explicit', category='constraint',assessment_role='scope_constraint')
        if item.get('assessment_role')=='scope_constraint' and not not_required and not conditional and re.match(r'(?:Do not|Must not|Never|Exclude)\b',quote,re.I):
            item.update(description=item['evidence_quote'],scope_effect='prohibited')
    for clause in source_clauses(job_text):
        if not is_exclusion(clause):
            continue
        if any(item['category'] == 'constraint' and clause.rstrip('.!;') in item['evidence_quote'] for item in result):
            continue
        result.append(dict(description=clause, kind='explicit', category='constraint',assessment_role='scope_constraint', evidence_quote=clause))
    return result
