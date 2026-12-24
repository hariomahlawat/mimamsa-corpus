"""Independent list of provisions that should open (mark 1), from the held text's own contents list or printed headings. Made before the candidate is seen."""
import re,sys,json,hashlib; sys.path.insert(0,'trunc'); from wrongprov2 import pages,S
cp={}; [cp.setdefault(k[0],k[1]) for k in S if isinstance(k,tuple)]
def H(P,rng):
    o={}
    for p in rng:
        for m in re.finditer(r'(?m)^[^\w\n]{0,6}(?:\d{1,2}\[)?[\[\(]?\s?(\d{1,3})\s?([A-Z]{0,2})\s?[.,]\s*[—–-]*\s*([\[A-Z“"(].{3,90})',P.get(p,'')): o.setdefault(m[1]+m[2],(p,m[3]))
    return o
num=lambda s:(int(re.match(r'\d+',s)[0]),s)
D={'act-crpc-1973-consolidated':(range(1,19),range(19,224),484),'act-evidence-1872':(range(1,9),range(9,62),167),'act-bns-2023':(None,None,358),'act-bsa-2023':(None,None,170),'regulations-pension-army-part-ii-2008':(None,None,105)}
try: import glob; ppr=[d for d in cp if 'dispos' in d or 'private-prop' in d]; print('PPR ids',ppr)
except Exception as e: print(e)
O={}
for d,(c,b,n) in D.items():
    P=pages(d,cp[d]); c=c or range(0); b=b or range(1,len(P)+1); a,z=H(P,c),H(P,b)
    letters=sorted({k for k in (a.keys()|z.keys()) if re.search('[A-Z]',k) and num(k)[0]<=n},key=num)
    both=[k for k in letters if k in z]; miss=[i for i in range(1,n+1) if str(i) not in z and str(i) not in a]
    O[d]={'whole':n,'lettered_in_body':both,'lettered_contents_only':[k for k in letters if k not in z],'plain_not_seen':miss}
    print(d,'pages',len(P),'expected plain',n,'not seen by my pattern',miss[:30],'| lettered in body',len(both),both[:60],'| contents only',O[d]['lettered_contents_only'])
json.dump(O,open('split_oracle.json','w'),indent=1)
