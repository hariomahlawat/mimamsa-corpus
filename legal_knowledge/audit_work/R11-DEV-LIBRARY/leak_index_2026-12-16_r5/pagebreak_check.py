"""Read-only: do the S4 findings in the two Regulations PDFs come only from phrases crossing a page break? Counts only."""
import sys,re,glob,json
sys.path.insert(0,'<REPO>/tools/legal_audit')
import miml_leak_guard as G, miml_disclosure_check as D, miml_release_gate as R
S='<DATA>/miml-store/'
fps,k12,n12=G.load_fingerprints(__import__('pathlib').Path(S+'fingerprints.json')); grams,k9=D.load_index(__import__('pathlib').Path(S+'disclosure_index.json'))
for v,sha in(('1','78e58832'),('2','a723ded8')):
    segs=[t for _,s,t in R.extract_pdf(open(glob.glob(f'{sys.argv[1]}/S4.partial/tree/originals/{sha}*.pdf')[0],'rb').read())['segments'] if s=='text']
    pdf='\n'.join(segs); der=open(f'<DATA>/regs-army-derived/regulations-army-1987-vol-{v}.txt',encoding='utf8').read()
    nomark=re.sub(r'\[\[page \d+\]\]','\n',der)
    a,b=G._tokens_with_lines(pdf)[0],G._tokens_with_lines(nomark)[0]
    f=lambda t:{x for x in G.shingle_fps(t,k12,n12) if x in fps}
    def g(t):
        w,_=G._tokens_with_lines(t); pos=[i for i in range(len(w)-D.N+1) if D.gram_key(k9,w,i) in grams]
        rs=D.runs(pos); return pos,max([e-s for s,e in rs],default=0),{D.gram_key(k9,w,i) for i in pos}
    pp,lp,gp=g(pdf); pd,ld,gd=g(der); pn,ln,gn=g(nomark)
    print('vol',v,'pages',len(segs),'words pdf/derived',len(a),len(b),'identical word sequence',a==b)
    print('  12-word hits: pdf',len(f(pdf)),'derived with markers',len(f(der)),'derived without markers',len(f(nomark)),'same set',f(pdf)==f(nomark))
    print('  9-word hits: pdf',len(pp),'with markers',len(pd),'without',len(pn),'longest run',lp,ld,ln,'pdf hits all in text without markers',gp<=gn)
