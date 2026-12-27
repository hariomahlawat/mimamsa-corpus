import json,sys,hashlib,os,shutil
from huggingface_hub import hf_hub_download
S=sys.argv[1]; oid=open(S+'/oid.txt').read().strip(); m=json.load(open(S+'/MANIFEST_FABLE_PRESERVED_2026-12-27.json')); d=S+'/hfver'; bad=0
for f in m['files']+[dict(path='derived/fable-preserved-2026-12-27/MANIFEST.json',sha256=hashlib.sha256(open(S+'/MANIFEST_FABLE_PRESERVED_2026-12-27.json','rb').read()).hexdigest())]:
    for t in range(4):
        try: p=hf_hub_download('hariomahlawat/mimamsa-corpus',f['path'],repo_type='dataset',revision=oid,local_dir=d,force_download=True); break
        except Exception as e: err=e; p=None
    h=hashlib.sha256()
    if p:
        with open(p,'rb') as g:
            for b in iter(lambda:g.read(1<<22),b''): h.update(b)
    ok=p and h.hexdigest()==f['sha256']; bad+=not ok
    if not ok: print('BAD',f['path'])
print('files',len(m['files'])+1,'bad',bad); shutil.rmtree(d)
