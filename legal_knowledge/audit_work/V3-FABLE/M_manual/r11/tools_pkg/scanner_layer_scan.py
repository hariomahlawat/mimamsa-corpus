import json,sys,glob,os,fitz,time,re
G=glob.glob(__import__('os').environ['SITE']+'/generations/*/')[0]; V=os.environ['SITE']+'/vault/sha256/'
i,n=int(sys.argv[1]),int(sys.argv[2]); t0=time.time(); out=f'o_{i}.jsonl'; done=set()
if os.path.exists(out): done={json.loads(l)['k'] for l in open(out,encoding='utf-8')}
fitz.TOOLS.mupdf_display_errors(False); w=open(out,'a',encoding='utf-8')
for k,l in enumerate(open(G+'records/derived_text.jsonl',encoding='utf-8')):
    if k%n!=i or k in done: continue
    if time.time()-t0>52: print(i,'time, at',k); break
    r=json.loads(l); s=r.get('source_copy_sha256') or r.get('source_sha256') or r.get('sha256'); P=[p['page'] for p in r['pages'] if p['method']=='pdf_text' and p['char_count']>200]
    o=dict(k=k,d=r['doc_id'],s=s,n=len(P),scan=[])
    try:
        f=fitz.open(stream=open(V+s[:2]+'/'+s,'rb').read(),filetype='pdf')
        for p in P:
            g=f[p-1]; a=abs(g.rect); c=max((abs(fitz.Rect(x['bbox'])&g.rect) for x in g.get_image_info()),default=0) if a else 0
            if c>.6*a: o['scan'].append(p)
    except Exception as e: o['err']=str(e)[:80]
    w.write(json.dumps(o)+'\n')
else: print(i,'finished')
