"""cmp7.py <base> <new> ...: replies of r7 against stored ones, and marks 4 (withheld pages), 8 and 9 (block) on the reply."""
import json,glob,os,sys,csv,re
F='<repo>/legal_knowledge/audit_work/V3-FABLE/M_manual/r11/records/judgment_text_defects/'
def held():
    s=set()
    for f in glob.glob(F+'*.txt'):
        for l in open(f,encoding='utf-8-sig'):
            if m:=re.match(r'(\S+)\s+\[([\d, ]+)\]',l): s|={(m[1],int(p)) for p in m[2].split(',')}
    return s
X=held(); P=lambda r,l:[(e['doc_id'],e['page'],e['text']) for e in r.get(l) or []]
CH={'judgments_apart','pack'}; IGN=re.compile(r'id$|_at$|elapsed|ms$|^run|^at$')
def main(a,b):
    n=same=0; block=named=0; let=[0,0]
    for f in sorted(glob.glob(b+'/*.json')):
        i=os.path.basename(f)[:-5]; r=json.load(open(f,encoding='utf-8'))
        if not isinstance(r,dict) or 'evidence' not in r: continue
        n+=1; o=json.load(open(f'{a}/{i}.json',encoding='utf-8')) if os.path.exists(f'{a}/{i}.json') else None
        if o is None: print('  no base',i); continue
        d=[l for l in('evidence','further_provisions') if P(o,l)!=P(r,l)]; k=[x for x in set(o)|set(r) if o.get(x)!=r.get(x) and x not in CH and not IGN.search(x) and x not in('evidence','further_provisions')]
        if d: print('  passages differ',i,d,'gone',[(x[0][:44],x[1],(x[0],x[1]) in X) for x in P(o,'evidence') if x not in P(r,'evidence')],'new',[(x[0][:44],x[1]) for x in P(r,'evidence') if x not in P(o,'evidence')])
        elif k: print('  other fields',i,k)
        else: same+=1
        w=[(x[0],x[1]) for l in('evidence','further_provisions') for x in P(r,l) if (x[0],x[1]) in X]
        if w: print('  WITHHELD PAGE QUOTED',i,w)
        ap=set(r.get('judgments_apart') or []); J={e['ref'] for e in r['evidence'] if e.get('doc_type')=='judgment' and e.get('role')!='contrary'}
        nm='names a judgment held here' in json.dumps(r); block+=bool(ap); named+=nm
        if nm and ap: print('  MARK 9 FAILS',i)
        if ap and ap!=J: print('  block is not all judgments',i,ap^J)
        if J and not ap: print('  no block, judgments open',i,'| named' if nm else '| NOT NAMED')
        t=sum(len(e['text']) for e in r['evidence']); let[0]+=t; let[1]+=sum(len(e['text']) for e in r['evidence'] if e['ref'] not in ap)
    print(b,'answers',n,'same',same,'block',block,'named',named,'letters',let,f'{100*(1-let[1]/max(1,let[0])):.1f} % less')
if __name__=='__main__':
    print('withheld pages in list',len(X)); a=sys.argv[1:]
    for x,y in zip(a[::2],a[1::2]): main(x,y)
