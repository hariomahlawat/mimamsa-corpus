"""Folds that may run into a following provision: any line in the fold (or between quote and fold) that is only a number, with or without a stop, or a number in brackets,
equal to own+1..own+3; the bare number at the head of a page is listed apart. usage: barecheck.py <answers dir>"""
import sys,re,json,glob,collections
B=re.compile(r'(?m)^[ \t“"\[*]*(\d{1,4})[ \t]?([A-Z]{0,2})[ \t]*[.,:)\]]?[ \t]*$|^[ \t“"\[*]*(\d{1,4})[ \t]?([A-Z]{0,2})[ \t]*[.,:)\-–—][ \t]*(?=[A-Z(\[“"])|^[ \t]*(\d{1,4})[ \t]+(?=[A-Z][a-z]+)')
for d in sys.argv[1:]:
    C=collections.Counter(); S={}
    for g in sorted(glob.glob(d+'/[disap]*.json')):
        r=json.load(open(g,encoding='utf-8'))
        for e in r['evidence']+(r.get('further_provisions') or []):
            x=e.get('provision_rest')
            if not x: continue
            C['folds']+=1; own=int(re.search(r'(\d+)\s*[A-Z]{0,2}$',x['label'])[1])
            for q in x['parts']:
                for m in B.finditer(q['text']):
                    n=int(next(v for v in(m[1],m[3],m[5]) if v))
                    if own<n<=own+3: S.setdefault((e['doc_id'],x['label'],q['page'],n,'head' if m.start()<4 and q['start']<40 else 'inside'),q['text'][max(0,m.start()-60):m.end()+90].replace('\n',' / '))
    print('==',d,dict(C),'to read',len(S)); [print(k,'|',v) for k,v in S.items()]
