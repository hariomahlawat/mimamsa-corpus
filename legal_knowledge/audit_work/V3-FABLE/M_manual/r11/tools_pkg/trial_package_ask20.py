import json,uuid,time,urllib.request,urllib.error,re,hashlib,m3_appx as m
E='<evidence>/r11-trial-1/'; A=json.load(open(E+'answers-r11-trial-1.json',encoding='utf-8-sig')); csrf=json.loads(m.get('/api/session')[2])['csrf']
def whole(b):
    for k in ('response_id','timings_ms','pack'):
        b,n=re.subn(rf'"{k}":(?:"[^"]*"|\{{[^{{}}]*\}}),?','',b); assert n==1,k
    return 'whole '+hashlib.sha256(b.encode()).hexdigest()[:16]
def ask(q):
    for _ in range(40):
        try: return m.op.open(urllib.request.Request(m.B+'/api/research/ask',data=json.dumps({'question':q,'nonce':uuid.uuid4().hex}).encode(),headers={'Content-Type':'application/json','Accept':'application/json','X-CSRF-Token':csrf}),timeout=300).read().decode()
        except urllib.error.HTTPError as e:
            if e.code!=429: raise
            time.sleep(4)
ok=rec=0
for a in A['answers']:
    b=ask(a['question']); w=whole(b); ok+=w==a['places'][0]
    f=open(E+f"check/replies/full/{a['id']}.json",'rb').read().decode(); rec+=whole(f)==a['places'][0]
    if w!=a['places'][0]:
        x,y=json.loads(b),json.loads(f); print(a['id'],'differs in',[k for k in x if k not in('response_id','timings_ms','pack') and x[k]!=y.get(k)])
print('own r9 run equals record',ok,'of',len(A['answers']),'; stored package replies equal record',rec)
