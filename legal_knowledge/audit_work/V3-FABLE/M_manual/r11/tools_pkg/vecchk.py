import struct,hashlib,collections,csv
D='<scratch>/sem-eval/vectors/'
def rd(p):
    b=open(p,'rb').read(); dim,n=struct.unpack('<iq',b[8:20]); s=16+4*dim; assert len(b)>=20+n*s,(len(b),dim,n); return hashlib.sha256(b).hexdigest(),dim,n,{b[20+i*s:36+i*s]:b[36+i*s:20+(i+1)*s] for i in range(n)},len(b)-20-n*s,b[20+n*s:][:32]
a=rd(D+'meaning-r16-exp18g.mvs'); b=rd(D+'meaning-r16-exp18g-split.mvs')
for x in(a,b): print(x[0],'dim',x[1],'n',x[2],'unique',len(x[3]),'tail',x[4])
print('kept identical',sum(b[3].get(k)==v for k,v in a[3].items()),'changed',sum(k in b[3] and b[3][k]!=v for k,v in a[3].items()),'missing',sum(k not in b[3] for k in a[3]),'new',len(set(b[3])-set(a[3])))
bad=0
for k in set(b[3])-set(a[3]):
    v=struct.unpack(f'<{b[1]}f',b[3][k]); n=sum(x*x for x in v)**.5; bad+=not .99<n<1.01
print('new vectors not of unit length',bad)
print(collections.Counter(r['state'] for r in csv.DictReader(open('<scratch>/successor/handover_split_vector_keys.csv'))))
U=list(csv.DictReader(open('<scratch>/successor/handover_split_units.csv',encoding='utf-8-sig'))); print(collections.Counter(r['state'] for r in U)); print({d:dict(collections.Counter(r['state'] for r in U if r['doc']==d)) for d in {r['doc'] for r in U if r['state']!='same'}})
