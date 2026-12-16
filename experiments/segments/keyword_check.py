"""Evaluate only after extraction. Hold out every known child table in the company."""
from segment_keywords import *
from code765 import xml,sha
from table_search50 import clean,Table
from extract_selected import Grid
from verify_selected import pos
from concurrent.futures import ProcessPoolExecutor

def match(term,txt):
    q=norm(term)
    if q.isascii() and len(q)<=3:
        return bool(re.search(r'(?<![a-z0-9])'+re.escape(q)+r'(?![a-z0-9])',txt))
    return q in txt
def check(args):
    w,c,rs,ts,checks=args
    d=w/'keywords';src=read(d/'cache'/(c+'.json'))
    path=xml/c/(src['receipt']+'.xml')
    assert sha(path)==read(w/'output'/(c+'.json'))['sha']
    targets={r['split']['table'] for r in checks if r['state']in ('기존 검산','추가 검산')}
    hold=extract(rs,{k:b for k,b in src['tabs'].items()if k not in targets}) if targets else []
    assert len(rs)==len(ts)==len(checks)
    need=targets|{x['table']for r in ts for x in r['terms']}
    tables={};text={}
    if need:
        for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',path.read_text(encoding='utf-8-sig'),re.S),1):
            tid='T'+str(i)
            if tid not in need:continue
            t=Table(i,m[0],'','','');_=t.grid;tables[tid]=t
            text[tid]='|'.join(norm(v) for v in t.cells.values())
            if len(tables)==len(need):break
    detail=[];counts=Counter()
    for j,(p,r,a) in enumerate(zip(rs,ts,checks)):
        assert p['parent']==r['parent']==a['parent']
        for x in r['terms']:
            tab=tables[x['table']]
            assert tab.cells[x['cell']]==x['source'] and norm(x['word']) in norm(x['source'])
            assert key(tab.cells[x['parentCell']])==key(r['parent'].split(' / ')[-1])
            counts['trace']+=1
        if r['terms']:
            counts['covered']+=1
            if any(x['field']=='품목'for x in r['terms']):counts['item']+=1
            if any(x['table'] in r['references']for x in r['terms']):counts['self']+=1
        if a['state'] not in ('기존 검산','추가 검산'):continue
        tid=a['split']['table'];t=text[tid]
        assert all(x['table'] not in targets for x in hold[j]['terms'])
        products=[x['word'] for x in hold[j]['terms'] if x['field']=='품목' and match(x['word'],t)]
        hits=[x['word'] for x in hold[j]['terms']if match(x['word'],t)]
        base=key(r['parent'].split(' / ')[-1])
        named=bool(len(base)>=2 and not r['misc'] and match(base,t))
        g=Grid(tables[tid]); labels=set()
        for child in a['split']['children']:
            # Use only raw source labels, without synthesized child names.
            for ref in child['cells']:
                table,cell=ref.split(':')
                assert table==tid
                y,x=pos(cell)
                labels.update(norm(g.val(l)) for l in g.left(y,x))
                labels.update(norm(g.val(g.at(i,x)))for i in range(1,min(6,y))if not re.search('[0-9],',g.val(g.at(i,x))))
        nearby='|'.join(sorted(labels))
        local=[word for word in hits if match(word,nearby)]
        nearname=named and match(base,nearby)
        counts['local_word']+=int(bool(local));counts['local_name']+=int(nearname);counts['local_any']+=int(nearname or bool(local))
        counts['n']+=1;counts['held']+=int(bool(hold[j]['terms']))
        counts['words']+=bool(hits);counts['name']+=named;counts['either']+=named or bool(hits)
        counts['misc']+=r['misc']
        detail.append([c,r['parent'],tid,len(hold[j]['terms']),int(named),int(bool(hits)),' | '.join(hits),int(nearname),int(bool(local)),' | '.join(local),int(tid not in r['references']),int(bool(products))])
    return counts,detail
if __name__=='__main__':
    w=root/sys.argv[1];d=w/'keywords';terms=read(d/'terms.json')
    ps=read(w/'anchor/parents.json');checks=read(w/'anchor/result.json')
    stats=Counter();detail=[]
    with ProcessPoolExecutor(5)as pool:
        for cnt,rows in pool.map(check,[(w,c,r,terms[c],checks[c])for c,r in ps.items()],chunksize=4):
            stats.update(cnt);stats['companies']+=int(cnt['covered']>0);detail.extend(rows)
    dump(d/'check.csv','코드 사업부 검증표 독립키워드수 사업부명포함 키워드포함 일치단어 인접사업부명 인접키워드 인접단어 다른표 품목포함',detail)
    save(d/'check.json',stats);print(stats)
