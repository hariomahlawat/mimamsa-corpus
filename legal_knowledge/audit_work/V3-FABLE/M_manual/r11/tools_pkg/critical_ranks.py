"""Where the critical provisions stand in the meaning search (whole question; and best of its sentences). Offline, candidate A's vectors."""
import json,struct,hashlib,re,collections,numpy as np,onnxruntime as ort
from tokenizers import Tokenizer
M='<scratch>/r1-pkg/pkg-r11-85708257/meaning/bge-m3/'; MS='a206e10e995aa2a833924bcd725ba5dd6c3425cd34bac3cf2b5677cd2a1c51d6'; MT=256
b=open('<scratch>/calib/pack_candA.mvs','rb').read(); d,n=struct.unpack('<iq',b[8:20]); a=np.frombuffer(b[20:20+n*(16+4*d)],dtype=np.dtype([('k','V16'),('v','<f4',(d,))])); V={x.tobytes()[::-1].hex():i for i,x in enumerate(a['k'])}
key=lambda t:hashlib.sha256(f'{MS}|{MT}|{t}'.encode()).digest()[:16][::-1].hex()
num=lambda s:re.sub(r'^\D*','',str(s)).upper().split('(')[0].strip()
U=[json.loads(l) for l in open('<scratch>/calib/units_candA_v3.jsonl',encoding='utf-8')]; by=collections.defaultdict(list)
sq=lambda t:re.sub(r'\W','',t.lower())
for i,u in enumerate(U): by[u['doc']].append((i,sq(u['text'])))
own=[]; row=[]; miss=lost=0; cur=collections.defaultdict(int)
for l in open('<scratch>/calib/l_candA.jsonl',encoding='utf-8'):
    x=json.loads(l); r=V.get(key(x['t']))
    if r is None: miss+=1; continue
    s=sq(x['t']); L=by[x['doc']]; c=cur[x['doc']]; hit=next((j for j in list(range(c,len(L)))+list(range(c)) if s[:40] in L[j][1] and s[-40:] in L[j][1]),None)
    if hit is None: hit=next((j for j in range(len(L)) if s[-60:] in L[j][1]),None)
    if hit is None: lost+=1; continue
    cur[x['doc']]=hit; own.append(L[hit][0]); row.append(r)
print('texts',len(own),'no vector',miss,'no unit',lost,'units with a vector',len(set(own)),'of',len(U)); X=a['v'][row]; own=np.array(own)
tk=Tokenizer.from_file(M+'tokenizer.json'); tk.no_padding(); tk.no_truncation(); so=ort.SessionOptions(); so.intra_op_num_threads=3; S=ort.InferenceSession(M+'onnx/model_int8.onnx',so,providers=['CPUExecutionProvider']); names=[i.name for i in S.get_inputs()]
def emb(t):
    i=np.array([[0]+tk.encode(re.sub(r'\s+',' ',t).strip(),add_special_tokens=False).ids[:510]+[2]],np.int64); o=S.run(None,{k:v for k,v in(('input_ids',i),('attention_mask',np.ones_like(i)),('token_type_ids',np.zeros_like(i))) if k in names})[0]; o=o[:,0] if o.ndim==3 else o; return o[0]/np.linalg.norm(o[0])
doc=np.array([u['doc'] for u in U]); other=np.array([bool(re.search('navy|air-force',u['doc'])) for u in U])
FAM={'army_act':'act-army-1950','army_rules':'rules-army-rules-1954','regs_vol1':'regulations-army-1987-vol-1','regs_vol2':'regulations-army-1987-vol-2','aft_act':'act-armed-forces-tribunal-2007','entitlement_rules_2008':'rules-entitlement-casualty-pensionary-awards-2008','crpc_1973':'act-crpc-1973-consolidated','evidence_act_1872':'act-evidence-1872','bnss_2023':'act-bnss-2023','bsa_2023':'act-bsa-2023'}
K=json.load(open('KEY.json')); P={p['id']:p['problem'] for p in json.load(open('PROBLEMS.json',encoding='utf-8'))}; R=[]
def order(q):
    s=np.full(len(U),-1.,np.float32); np.maximum.at(s,own,X@q); s[other]=-1; return s
for i,v in K.items():
    q=P[i]; sent=[t for t in re.split(r'(?<=[.?!])\s+',q) if len(t)>25] or [q]; w=order(emb(q)); m=np.max([order(emb(t)) for t in sent],0)
    for f,nn in v:
        ix=[j for j,u in enumerate(U) if u['doc']==FAM[f] and num(u['n'])==nn]
        rk=lambda s:min((int((s>s[j]).sum())+1 for j in ix),default=None); inn=min((int((w[doc==FAM[f]]>w[j]).sum())+1 for j in ix),default=None)
        R.append((i,f,nn,rk(w),rk(m),inn))
G=collections.defaultdict(list)
for r in R: G['old Acts' if r[1] in('crpc_1973','evidence_act_1872') else 'new codes' if r[1] in('bnss_2023','bsa_2023') else 'service law'].append(r)
for g,L in G.items():
    for nm,c in(('whole question',3),('best sentence',4),('within its own Act',5)):
        z=sorted(r[c] if r[c] else 9999 for r in L); print(g,len(L),nm,{k:sum(x<=k for x in z) for k in(3,10,30,100,300)},'median',z[len(z)//2])
print([r for r in R if r[1] in('crpc_1973','evidence_act_1872','bnss_2023','bsa_2023')]); json.dump(R,open('ranks.json','w'))
