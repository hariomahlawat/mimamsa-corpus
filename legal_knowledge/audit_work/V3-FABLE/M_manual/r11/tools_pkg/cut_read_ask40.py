"""usage: MPORT=5411 PYTHONPATH=<miml> python ask40.py <out>  (the 40 development cases; resumes)"""
import json,sys,time,uuid,os,urllib.request
import m3_appx as m
Q=json.load(open('SCRATCH/cs-retrieval/a3check/qs.json',encoding='utf-8')); csrf=json.loads(m.get('/api/session')[2])['csrf']; D=sys.argv[1]; os.makedirs(D,exist_ok=True); t0=time.time()
for i in range(40):
    d=f'd{i:03d}'
    if os.path.exists(f'{D}/{d}.json') or time.time()-t0>50: continue
    r=urllib.request.Request(m.B+'/api/research/ask',data=json.dumps({'question':Q[d],'nonce':uuid.uuid4().hex}).encode(),headers={'Content-Type':'application/json','Accept':'application/json','X-CSRF-Token':csrf})
    open(f'{D}/{d}.json','w',encoding='utf-8').write(m.op.open(r,timeout=60).read().decode('utf-8')); time.sleep(.3)
print(len([f for f in os.listdir(D) if f.startswith('d')]))
