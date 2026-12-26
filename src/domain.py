import re


def prepare(context, config):
    report = context['input']['report'].replace('\r\n', '\n').strip()
    matches = list(re.finditer(r'^(' + '|'.join(map(re.escape, config['sections'])) + r'):[ \t]*$', report, re.M))
    if [match[1] for match in matches] != config['sections']:
        raise ValueError('Reconciliation sections are missing, duplicated or out of order')
    context['input']['report'] = report
    context['metadata']['sections'] = {match[1]: report[match.end(): matches[i+1].start() if i+1 < len(matches) else len(report)].strip() for i, match in enumerate(matches)}
    return context


def protect(context, config):
    blocks = context['metadata']['sections']
    proposed = context['stages']['identify']['candidates']
    items = context['stages'].get('verify', {}).get('confirmed', [])
    accepted = []
    seen = set()
    for item in items:
        claim, evidence = item['claim'], item['evidence']
        if not any(p['claim'] == claim and p['category'] == item['category'] for p in proposed):
            continue
        if claim not in blocks['SUMMARY'].splitlines() or evidence not in blocks['LEDGER'].splitlines():
            continue
        scope = config['scope_fields']
        def fields(line):
            pairs = re.findall(r'(?<!\S)([a-z]+)=([^\s;]+)', line)
            return {k: [v for key,v in pairs if key == k] for k in scope}
        scope_left, scope_right = fields(claim), fields(evidence)
        if scope_left != scope_right or any(len(v) != 1 for v in scope_left.values()):
            continue
        key = (item['category'], claim, evidence)
        if key not in seen:
            accepted.append(item)
            seen.add(key)
    context.update(accepted=accepted, rejected_count=len(items)-len(accepted), has_confirmed=bool(accepted))
    return context


def finalize(context, config):
    accepted = context['accepted']
    score = max((config['severity_weights'][row['severity']] for row in accepted), default=0)
    judge = context['stages'].get('judge')
    decision = 'clear' if not accepted else ('review' if judge is None or judge['route']=='review' or score>=config['escalation_threshold'] else 'monitor')
    result = {'confirmed': accepted, 'rejected_count': context['rejected_count'], 'severity_score': score,
              'confirmed_count': len(accepted), 'review_required': int(decision=='review'), 'decision': decision, 'judge': judge}
    if context['reference'] is not None:
        result['decision_match'] = int(decision == context['reference']['decision'])
    context['result'] = result
    return context


operations = {'prepare':prepare, 'protect':protect, 'finalize':finalize}
