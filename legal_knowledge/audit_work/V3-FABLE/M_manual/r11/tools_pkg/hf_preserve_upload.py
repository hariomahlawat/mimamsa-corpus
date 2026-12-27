import zipfile,hashlib,json,os,glob,sys,collections
from huggingface_hub import HfApi,CommitOperationAdd
S=sys.argv[1]; B='<data>/fable-preserved/'; Q='<scratch>/fable-qual/acq4/'
H=lambda b:hashlib.sha256(b).hexdigest()
def members(v):
    zf=zipfile.ZipFile(B+v+'/fable_vision_transcription_work.zip'); return {i.filename:H(zf.read(i)) for i in zf.infolist() if not i.is_dir()},zf
c,_=members('vision-2026-12-18c'); have=set(c.values())
extra=os.path.join(S,'vision_18_and_18b_only.zip'); n=0
with zipfile.ZipFile(extra,'w',zipfile.ZIP_DEFLATED) as o:
    for v in ('vision-2026-12-18','vision-2026-12-18b'):
        m,zf=members(v)
        for k,h in m.items():
            if h not in have: have.add(h); o.writestr(v+'/'+k,zf.read(k)); n+=1
print('only in the older two:',n,'files',os.path.getsize(extra))
P='derived/fable-preserved-2026-12-27/'; rows=json.load(open(S+'/rows.json')); ops=[];man=[]
def add(path,src,extra=None):
    h=hashlib.sha256()
    with open(src,'rb') as f:
        for b in iter(lambda:f.read(1<<22),b''): h.update(b)
    man.append(dict(path=P+path,bytes=os.path.getsize(src),sha256=h.hexdigest(),**(extra or {}))); ops.append(CommitOperationAdd(P+path,src))
for r in rows:
    assert r['log'] and r['head']=='%PDF-'
    l=r['log']; add('acquired-2026-12-16/'+r['file'],Q+r['file'],dict(source_url=l[2],retrieved_at=l[0],http_status=l[3]))
for v in ('vision-2026-12-18','vision-2026-12-18b','vision-2026-12-18c'): add('vision/'+v+'/MANIFEST.json',B+v+'/MANIFEST.json')
add('vision/vision-2026-12-18c/fable_vision_transcription_work.zip',B+'vision-2026-12-18c/fable_vision_transcription_work.zip')
add('vision/older_versions_only.zip',extra)
doc=dict(made='2026-12-27',note='Preserved working material and public source PDFs, uploaded before local removal. Not part of the published corpus; not authenticated; no legal approval.',files=man)
mp=S+'/MANIFEST_FABLE_PRESERVED_2026-12-27.json'; json.dump(doc,open(mp,'w',newline='\n'),indent=1)
ops.append(CommitOperationAdd(P+'MANIFEST.json',mp)); print(len(ops),sum(x['bytes'] for x in man)/1e6,'MB')
print([os.listdir(B+v) for v in os.listdir(B)])
if '--go' in sys.argv:
    api=HfApi(); assert api.repo_info('hariomahlawat/mimamsa-corpus',repo_type='dataset').private
    r=api.create_commit('hariomahlawat/mimamsa-corpus',ops,repo_type='dataset',commit_message='Preserve reviewer working material and 39 public source PDFs before local clean-up'); print(r.oid); open(S+'/oid.txt','w').write(r.oid)
