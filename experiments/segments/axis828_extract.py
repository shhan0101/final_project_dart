"""2026 Q3 KOSPI offline audit. Run from experiments/segments."""
from pipeline_paths import DART_ARCHIVE
import csv, hashlib, json, os, re, sys, time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

ROOT = DART_ARCHIVE
MEMBERS = Path('results/kospi_members.csv').resolve()
INDEX = ROOT/'xml_index.csv'
OUT = Path('results/q3_828_axis_audit').resolve()
OUT.mkdir(exist_ok=True)
RESULTS = OUT.parent
def guard(event, args):
    if event in ('socket.connect','socket.getaddrinfo'):
        raise PermissionError('offline')
    if event != 'open' or not isinstance(args[0],str):
        return
    p = Path(os.path.abspath(args[0]))
    if p in (MEMBERS, INDEX) or p.is_relative_to(OUT):
        return
    if p.is_relative_to(ROOT/'main') and p.suffix=='.xml':
        return
    if p.is_relative_to(RESULTS) or p.suffix.lower() in {'.xlsx','.xls','.db','.sqlite','.csv','.xml','.xbrl','.tsv','.jsonl','.env'}:
        raise PermissionError(p)
sys.addaudithook(guard)

from period_gate import statement
from q3_detail import supplement, choose, detail
from revenue_rescue import recover, Filing
from table_search50 import Table, clean, SCALES, flat
from extract_selected import Grid

def readcsv(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def universe():
    u={r['code']:r['name'] for r in readcsv(MEMBERS)}
    assert len(u)==828
    fi={}
    for r in readcsv(INDEX):
        c=r['종목코드']
        if c in u and (r['결산기'],r['종류'],r['구분'])==('2026.09','분기','본문') and (ROOT/r['경로']).is_file():
            if c not in fi or r['접수번호']>fi[c]['접수번호']:
                fi[c]=r
    return [(c,u[c],fi.get(c)) for c in sorted(u)]

def extract(job):
    c,name,r=job
    result=dict(code=c,name=name,receipt='',facts=[],options=[],warnings=[])
    if not r:return result
    n=r['접수번호']
    p=ROOT/'main'/c/(n+'.xml')
    assert p==(ROOT/r['경로']).resolve()
    b=p.read_bytes()
    sha=hashlib.sha256(b).hexdigest()
    if sha!=r['SHA256']:
        result.update(receipt=n,sha=sha,index_sha=r['SHA256'],status='hash_mismatch')
        return result
    s=b.decode('utf-8-sig')
    st=supplement(c,n,statement(c,n),ROOT/'main')
    result.update(receipt=n,sha=sha,st=st)
    result['axis_seen']={axis:bool(re.search(r'ACONTEXT="[^"]*_'+axis+r'_',s))
                         for axis in ('SegmentsAxis','ProductsAndServicesAxis')}
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
        raw=m[0]
        if 'CFY2026dTQA' not in raw or 'Axis' not in raw:continue
        if not re.search(r'(?:Segment|Product|Service|Good|Business|Division|Operating|Revenue|GoodsAndServices)[A-Za-z0-9]*Axis',raw,re.I):continue
        t=Table(i,raw,'',clean(s[max(0,m.start()-1200):m.start()])[-320:],'')
        _=t.grid
        for k,meta in t.meta.items():
            ctx=meta.get('ACONTEXT','')
            if not ctx.startswith('CFY2026dTQA_') or not re.search('Axis_',ctx):continue
            code=meta.get('ACODE','')
            if not re.search('Revenue|Sales|Income|Turnover',code,re.I):continue
            parts=ctx.split('_')
            if len(parts)<8:continue
            result['facts'].append([t.id,k,t.unit,meta.get('ADECIMAL',''),meta.get('ANEGATED',''),code,ctx,t.cells[k][:70]])
    if st.get('TQA',0)>0:
        try:
            f=Filing(c,n,extra_revenue=True)
            opts=recover(dict(code=c,company=name,receipt=n,sha=sha,statement=st))['options']
            best=choose(f,st,opts)
            if not best or len(best['rows'])<=1:
                more=detail(f,st)
                if more and (not best or len(more['rows'])>1):opts.append(more)
            seen=set()
            grids={}
            for o in opts:
                rows=o['rows']
                ids=tuple((a.get('table',o['table']),a['value'],a['name']) for a in rows)
                if ids in seen:continue
                seen.add(ids)
                t=f.tables[o['table'].split('+')[0]]
                info=[]
                for a in rows:
                    tab=f.tables[a.get('table',t.id)]
                    _=tab.grid
                    m=tab.meta.get(a['value'],{})
                    label=a.get('label','')
                    header=''
                    if re.fullmatch(r'R\d+C\d+',label):
                        if tab.id not in grids:grids[tab.id]=Grid(tab)
                        g=grids[tab.id]
                        y,x=map(int,re.findall(r'\d+',label))
                        header=' '.join(g.val(g.at(i,x)) for i in range(1,min(4,y)))[:100]
                    info.append([m.get('ACODE',''),m.get('ACONTEXT',''),header])
                result['options'].append(dict(table=o['table'],scope=o['scope'],method=o['method'],unit=o['unit'],metadata=info,
                    before=flat(t.pre[-145:]),header=flat(t.text[:135]),rows=rows))
        except (ValueError,IndexError,KeyError,TypeError,ArithmeticError,AttributeError,StopIteration) as e:
            result['warnings'].append(str(type(e).__name__)+': '+str(e)[:100])
    return result

if __name__=='__main__':
    jobs=universe()
    print('N',len(jobs),flush=True)
    start=time.time()
    out=OUT/'evidence.jsonl'
    with ProcessPoolExecutor(8) as pool, out.with_suffix('.tmp').open('w',encoding='utf8') as fp:
        for i,r in enumerate(pool.map(extract,jobs),1):
            fp.write(json.dumps(r,ensure_ascii=False)+'\n')
            if i%50==0:print(i,round(time.time()-start,1),flush=True)
    out.with_suffix('.tmp').replace(out)
    inputs=[MEMBERS,INDEX,out,Path(__file__)]+[Path(n+'.py') for n in ('table_search50','period_gate','revenue_rescue','q3_detail','verify_selected','extract_selected')]
    (OUT/'manifest.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},indent=2),encoding='utf8')
