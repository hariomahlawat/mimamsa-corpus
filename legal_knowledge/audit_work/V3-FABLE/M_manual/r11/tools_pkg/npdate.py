"""Dated and ordinary sentences round a named provision; written before the date repair was seen. ok = named provision first, no notice. Last four must still be refused."""
import sys; sys.argv=['x','2']; s=open('npB.py',encoding='utf-8').read(); exec(s.split('A=[]')[0]); exec(s[s.index('def ask'):s.index('def one')])
N=[('act-army-1950','section 63 of the Army Act 1950',63),('rules-army-rules-1954','rule 180 of the Army Rules 1954',180),('act-army-1950','section 120 of the Army Act',120),('regulations-army-1987-vol-1','para 443 of the DSR',443),('act-armed-forces-tribunal-2007','section 21 of the AFT Act 2007',21)]
T=['He was dealt with under {} on 14 August 2025. Was it lawful?','Orders were passed under {} in 2024 against a havildar. What can he do?','An officer relied on {} in March 2026. Was that correct?','Under {} on 07.11.2025 my unit acted against a jawan. Is that valid?','Proceedings under {} from 2 May 2025 to 9 June 2025 are challenged. On what ground?','Was {} still applicable in 2023?','Action was taken under {} before 1 July 2024. Does that matter?','The case under {} of a naik absent since 2025 is with me. What next?']
C=collections.Counter()
for d,x,n in N:
    k=sq((lambda p:p['text'] if isinstance(p['text'],str) else '\n'.join(p['text']))(prov(d,n)))[:30]
    for t in T:
        r=ask(t.format(x)); E=[e for z in('evidence','further_provisions') for e in r.get(z) or []]; f=bool(E) and E[0]['doc_id']==d and sq(E[0]['text']).startswith(k); g=not r.get('named_missing'); C[f,g]+=1
        if not(f and g): print('  ',t.format(x),'| first',f,'|',str(r.get('named_missing'))[:160])
print('(first, no false notice)',dict(C))
for q in('section 13 of the Army Act 1911','regulation 82 of the Pension Regulations for the Army Part I 2008 in 2025','rule 13 of the Army Rules 1937 on 3 March 1940','regulation 53 of the Pension Regulations for the Army 1961 in 1998'):
    r=ask(q); E=r.get('evidence') or []; print('must refuse:',q,'| notice',bool(r.get('named_missing')),'| first',(E[0]['doc_id'][:36],E[0]['text'][:50]) if E else None)
