import json,re
T=json.load(open('<scratch>/r11-build18e/app/kbuild/config/text_corrections.json',encoding='utf-8'))['entries']
P={e['page']:e['corrected_text'] for e in T if e['doc_id']=='rules-entitlement-casualty-pensionary-awards-2008'}; print('corrected pages',sorted(P))
for p in sorted(P):
    if p>8: break
    for b in re.split(r'\n\s*\n',P[p]):
        b=b.strip()
        if re.match(r'\d{1,2}\.\s*[A-Z]',b): print(p,'HEADING ALONE' if len(b)<90 and '\n' not in b else 'with text',repr(b[:60]))
