"""saved.py make <name> <reply.json> | check <name>...: the passages of an answer kept in Studio as citations with text."""
import os,sys,json,urllib.request,urllib.error; import m3_appx as m
F='<scratch>/r7/saved.json'; S=json.load(open(F)) if os.path.exists(F) else {}
csrf=json.loads(m.get('/api/session')[2])['csrf']
def post(p,b):
    try: r=m.op.open(urllib.request.Request(m.B+p,data=json.dumps(b).encode(),headers={'Content-Type':'application/json','X-CSRF-Token':csrf}),timeout=60); return r.status,json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code,e.read().decode()[:300]
strip=lambda bs:[{k:b.get(k) for k in('type','origin','doc_id','copy','page','text')} for b in bs]
if sys.argv[1]=='make':
    n,f=sys.argv[2:4]; r=json.load(open(f,encoding='utf-8')); E=r['evidence']+(r.get('further_provisions') or [])
    s,d=post('/api/studio/documents',{'title':n,'template':'blank'}); B=[]
    for e in E: B+=[{'type':'citation','doc_id':e['doc_id'],'copy':e['copy_sha256'][:12],'page':e['page']},{'type':'text','origin':'user','text':e['text']}]
    a=post(f"/api/studio/documents/{d['id']}/append",{'blocks':B})
    if a[0]!=200: print('append',a); sys.exit()
    g=json.loads(m.get(f"/api/studio/documents/{d['id']}")[2]); S[n]=[d['id'],strip(g['blocks'])]; json.dump(S,open(F,'w')); print('saved',n,'passages',len(E),'blocks',len(g['blocks']))
else:
    for n in S:
        st,_,t=m.get(f"/api/studio/documents/{S[n][0]}"); g=json.loads(t) if st==200 else {}; x=[strip(g.get('blocks',[]))==S[n][1]]
        e=m.get(f"/api/studio/documents/{S[n][0]}/export"); print('open',n,st,'same blocks',x[0],len(S[n][1]),'export',e[0],len(e[2]))
    w=json.load(open('<scratch>/night25/work.json')); print('note document listed',json.loads(w[1])['id'] in m.get('/api/studio/documents')[2])
