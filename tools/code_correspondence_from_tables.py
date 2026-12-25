"""Development-time reading of the three comparison tables by their ruled columns. Writes code_correspondence.v1.json; the program only reads that file.
usage: build.py <folder with bnss.pdf bns.pdf bsa.pdf> <out.json>"""
import fitz,json,re,sys,hashlib,os
src,out=sys.argv[1:3]
sp=lambda c:re.sub(r'\s+',' ',(c or '').replace('\xad','')).strip()
T=[('bns','ref-bprd-comparison-bns-ipc',358),('bnss','ref-bprd-comparison-bnss-crpc',531),('bsa','ref-bprd-comparison-bsa-iea',170)]
def tables(p,f,n):
    if f=='bns' and n==1: return explicit(p)
    return sorted(p.find_tables().tables,key=lambda t:t.bbox[1])
class X:
    def __init__(s,rows,b): s.rows,s.bbox=rows,b
    def extract(s): return s.rows
def explicit(p):
    """First page of the penal table: the coloured heading hides the column lines from the finder, so the lines are read directly."""
    H=set();V=set();top=[]
    for d in p.get_drawings():
        r=d['rect']
        if r.height<1.5 and r.width>20: H.add(round(r.y0))
        if r.width<1.5 and r.height>8: V.add(round(r.x0)); top.append(r.y0)
    mg=lambda S:[x for i,x in enumerate(sorted(S)) if i==0 or x-sorted(S)[i-1]>3]
    H,V=mg({y for y in H if y>=min(top)-2}),mg(V); assert len(V)==5,(V,H)
    rows=[]
    W=p.get_text('words',sort=True)   # a word belongs to the cell its middle stands in
    for a,b in zip(H,H[1:]): rows.append([' '.join(w[4] for w in W if a<(w[1]+w[3])/2<b and x<(w[0]+w[2])/2<y) for x,y in zip(V,V[1:])])
    return [X(rows,(V[0],H[0],V[-1],H[-1]))]
def old_bases(o):
    """Every old section named in the cell; ranges written out ("230 to 232"), sub-sections, paragraphs and clauses left out."""
    o=re.sub(r'\(\s*\w+\s*\)','',o); o=re.sub(r',\s*para\s*\d+|Clause-\s*\d+|Interpret.*|Explanat.*|IEA|IPC|CrPC','',o)
    B=[]
    for m in re.finditer(r'(\d{1,3})(?:-?([A-Z]{1,2}))?(?:\s+to\s+(\d{1,3}))?',o):
        B+= [str(k) for k in range(int(m[1]),int(m[3])+1)] if m[3] else [m[1]+(m[2] or '')]
    return list(dict.fromkeys(B))
doc={'format':'mimamsa-code-correspondence/1','note':'Read at development time from the ruled columns of the held comparison tables of the Bureau of Police Research and Development (secondary sources). Candidates only. "none" means that the old-section column shows only a dash.','tables':[]}
for f,did,mx in T:
    raw=open(os.path.join(src,f+'.pdf'),'rb').read(); D=fitz.open(stream=raw); M=[]
    for n,p in enumerate(D,1):
        for t in tables(p,f,n):
            for r in t.extract():
                r=[sp(c) for c in r]
                if len(r)>4: r=r[:3]+[' '.join(x for x in r[3:] if x)]
                if f=='bsa': r=[r[0],r[2],r[1],r[3]]
                if not any(r) or 'Section' in r[0] and not re.search(r'\d',r[0]): continue
                if not r[0] and not r[2]:
                    M[-1][2]=sp(M[-1][2]+' '+r[1]); M[-1][4]=sp(M[-1][4]+' '+r[3]); continue
                M.append([n]+r)
    rows=[]
    for n,new,sub,old,summ in M:
        b=re.search(r'(?:section\s+)?(\d{1,3})',new,re.I) if not re.match(r'\d',new) else re.match(r'(\d{1,3})',new)
        o=old.rstrip(']').strip()
        kind='new' if re.match(r'new\b',o,re.I) else 'none' if re.fullmatch(r'[-–—]?',o) else 'old'
        if o=='' : kind='blank'
        B=old_bases(o) if kind=='old' else []
        assert b and (kind!='old' or B),(f,n,new,old)
        rows.append({'page':n,'new':re.sub(r'\s*(\(|\))\s*',r'\1',new) if re.match(r'\d',new) else new,'base':b[1],'subject':sub,'old':o,'old_bases':B,'kind':kind,'summary':summ[:300]})
    assert not set(range(1,mx+1))-{int(r['base']) for r in rows}; assert [int(r['base']) for r in rows]==sorted(int(r['base']) for r in rows)
    doc['tables'].append({'doc_id':did,'pdf_sha256':hashlib.sha256(raw).hexdigest(),'rows':rows})
    import collections; print(did,len(rows),collections.Counter(r['kind'] for r in rows),[(r['new'],r['subject'][:30],r['old']) for r in rows if r['kind']=='blank'],[(r['old'],r['old_bases']) for r in rows if len(r['old_bases'])>3][:4])
json.dump(doc,open(out,'w',encoding='utf-8',newline='\n'),ensure_ascii=False,indent=0)
for r in doc['tables'][0]['rows'][:9]: print(r['new'],r['subject'][:40],'|',r['old'],r['kind'])
