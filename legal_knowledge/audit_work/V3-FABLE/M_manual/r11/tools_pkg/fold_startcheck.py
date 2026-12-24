"""Does the passage really stand in the provision named for its fold or its 'goes on' line? Looks from that provision's own heading to the END of the shown words
for any other number heading, a number alone on its line included, and lists numbers that follow on (own+1..own+3) apart. usage: startcheck.py <answers dir>"""
import sys,re,json,glob,collections; from cut_passages_wrong_provision import pages,norm,find
H=re.compile(r'(?m)^[ \t“"\[*]*(\d{1,4})[ \t]?([A-Z]{0,2})[ \t]*(?:[.,:)\-–—][ \t]*|\n)')
def check(folder):
    C=collections.Counter(); out={}
    for g in sorted(glob.glob(folder+'/[disap]*.json')):
        r=json.load(open(g,encoding='utf-8'))
        for e in r['evidence']+(r.get('further_provisions') or []):
            for kind,x in (('fold',e.get('provision_rest')),('goes_on',e.get('goes_on'))):
                if not x or not x.get('label') or e['doc_type'] in('judgment','order'): continue
                C[kind]+=1; m=re.search(r'(\d+)\s*([A-Z]{0,2})$',x['label']); own=int(m[1]) if m else None; P=pages(e['doc_id'],e['copy_sha256'])
                last=e.get('rest') or e; lp=last.get('page') or e['page']; z=find(P[lp],norm(last['text'])[-10:])
                if not z or own is None: C[kind,'not placed']+=1; continue
                t=''; 
                for p in range(max(1,lp-6),lp): t+=P.get(p,'')+'\n'
                t+=P[lp][:z.end()]; hs=[(h.start(),int(h[1]),h[2],t[h.end():h.end()+50].replace('\n',' ')) for h in H.finditer(t)]
                mine=[k for k,h in enumerate(hs) if h[1]==own]
                if not mine: C[kind,'own heading not found']+=1; out.setdefault((kind,'NO HEADING',e['doc_id'],x['label'],lp),[]).append(e['text'][:70]); continue
                later=[h for h in hs[mine[-1]+1:] if own<h[1]<=own+3]
                C[kind,'next number between']+=bool(later)
                if later: out.setdefault((kind,'LATER HEADING',e['doc_id'],x['label'],lp),[]).append((later[-1][1:],last['text'][:80]))
    return C,out
if __name__=='__main__':
    for d in sys.argv[1:]:
        C,o=check(d); print('==',d,dict(C)); [print(k,len(v),v[0]) for k,v in sorted(o.items())]
