"""Read-only: repeat the S4 PDF text scan on named originals with the current indexes. Counts only."""
import sys,glob,pathlib
sys.path.insert(0,'<REPO>/tools/legal_audit')
import miml_leak_guard as G, miml_disclosure_check as D, miml_release_gate as R
S=pathlib.Path('<DATA>/miml-store'); fps,k12,n12=G.load_fingerprints(S/'fingerprints.json'); gr,k9=D.load_index(S/'disclosure_index.json')
for s in sys.argv[2:]:
    for f in glob.glob(f'{sys.argv[1]}/S4.partial/tree/originals/{s}*.pdf'):
        t='\n'.join(x for _,st,x in R.extract_pdf(open(f,'rb').read())['segments'] if st=='text'); r=D.scan_text('x',t,gr,k9)
        print(s,'12-word hits',sum(x in fps for x in G.shingle_fps(t,k12,n12)),'longest 9-gram run',r and r['longest_run'])
