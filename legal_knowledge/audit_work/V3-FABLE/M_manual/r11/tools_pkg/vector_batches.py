import json,struct,hashlib,re,random,time,numpy as np,onnxruntime as ort
from tokenizers import Tokenizer
M='<model package>/meaning/bge-m3/'; C='<calibration>/'
MS='a206e10e995aa2a833924bcd725ba5dd6c3425cd34bac3cf2b5677cd2a1c51d6'
K=json.load(open(C+'recipe_keys.json')); T=json.load(open(C+'recipe_texts.json',encoding='utf-8'))
b=open('<vectors>/meaning-r16-exp18g.mvs','rb').read(); d,=struct.unpack('<i',b[8:12]); n,=struct.unpack('<q',b[12:20])
a=np.frombuffer(b[20:20+n*(16+4*d)],dtype=np.dtype([('k','V16'),('v','<f4',(d,))])); V={x.tobytes()[::-1].hex():a['v'][i] for i,x in enumerate(a['k'])}
key=lambda t,m:hashlib.sha256(f'{MS}|{m}|{t}'.encode()).digest()[:16][::-1].hex()
mt=[m for m in(128,256,384,512,1024) if key(T[0][0],m)==K[0][0]]; print('ort',ort.__version__,'max tokens',mt)
ok=sum(key(t,mt[0])==k for x,y in zip(T,K) for t,k in zip(x,y)) if mt else 0; al=[k for y in K for k in y]; print('keys that follow from the texts',ok,'of',len(al),'distinct',len(set(al)),'in the vector file',sum(k in V for k in set(al)),'of',len(V)); MT=mt[0] if mt else 512
tk=Tokenizer.from_file(M+'tokenizer.json'); tk.no_padding(); tk.no_truncation()
def enc(t):
    i=tk.encode(re.sub(r'\s+',' ',t).strip(),add_special_tokens=False).ids[:MT-2]; return [0]+i+[2]
so=ort.SessionOptions(); so.intra_op_num_threads=3; S=ort.InferenceSession(M+'onnx/model_int8.onnx',so,providers=['CPUExecutionProvider']); names=[i.name for i in S.get_inputs()]
def emb(ts):
    e=[enc(t) for t in ts]; L=max(map(len,e)); I=np.full((len(e),L),1,np.int64); A=np.zeros((len(e),L),np.int64)
    for r,x in enumerate(e): I[r,:len(x)]=x; A[r,:len(x)]=1
    o=S.run(None,{k:v for k,v in(('input_ids',I),('attention_mask',A),('token_type_ids',np.zeros_like(I))) if k in names})[0]; o=o[:,0] if o.ndim==3 else o; return o/np.linalg.norm(o,axis=1,keepdims=True)
