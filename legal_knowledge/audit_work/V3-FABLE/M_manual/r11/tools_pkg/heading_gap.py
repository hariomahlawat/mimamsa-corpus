import sys,json,glob,os,re
sys.argv=['x']; sys.path.insert(0,'<scratch>/pr237')
from fincmp import al,HD,W
S=[('b7_80','pr237/f80'),('svc2/n_r7','pr237/f18'),('svc2/s_r7','pr237/f48'),('b7_wh','pr237/f_wh')]+[('b7_nc_'+x,'pr237/f_nc_'+x) for x in 'case ctl fc fn g_long g_num g_small h_and h_far h_num k_com k_non'.split()]
for j in(0,1):
    print(['r7','new'][j])
    for s in S:
        for f in sorted(glob.glob(s[1]+'/*.json')):
            i=os.path.basename(f)
            if i[0]=='_': continue
            for l,e in al(json.load(open(s[j]+'/'+i,encoding='utf-8'))):
                o=e.get('opening')
                if o and HD.match(W(o['text'])): print('  ',s[1][6:],i,e['ref'],e['doc_id'][:32],'open p%s %s-%s gap %s'%(o['page'],o['start'],o['end'],o.get('gap')),'| passage p%s %s'%(e['page'],e['start']),'|',W(o['text'])[-40:],'|',W(e['text'])[:50])
