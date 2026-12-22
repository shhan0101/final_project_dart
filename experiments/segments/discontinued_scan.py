"""Independent discontinued-operations search. Run in experiments/segments, offline."""
from etf_tag_scan import (OUT, ROOT, PERIOD, SEG, CON, SC, CODES, TABLES, Table, Grid,
    ProcessPoolExecutor, SCALES, clean, flat, sha, parse, pos, won, jobs)
from etf_tag_tables import company, split, cross, address, near, value, CONT, ok, load
import json, re
from pathlib import Path
from collections import Counter
from table_search50 import reporting_unit,currency_of

BASE=OUT/'discontinued'
DIRECT=re.compile(r'중단\s*(?:영업|사업)|영업\s*중단')
HINT=re.compile(r'매각\s*예정|사업(?:부문)?\s*(?:양도|매각|철수)|영업\s*양도')
PROFIT='ifrs-full_ProfitLossFromDiscontinuedOperations'
def stop(d):
    return any(v=='DiscontinuedOperationsMember' or v.startswith('DiscontinuedOperationsReconciling') for v in d.values())

def collect(a, *, probe=True):
    scope,ref,fs=company(a)
    groups=(split(fs,ref) or cross(fs,ref)) if probe else []
    g=groups[0] if groups else None
    result=dict(stock=a['stock'],name=a['name'],receipt=a['receipt'],sha=a.get('sha'),scope=scope,
                total=ref and ref['won'],ref=ref and address(ref),selected=g and g['table'],
                gap=g and g['gap'],passed=bool(g and g['passed']),applied=[],notes=[],tables=[],cells=[],probes=[])
    if not a.get('sha'):return result
    b=(ROOT/'main'/a['stock']/(a['receipt']+'.xml')).read_bytes()
    if sha(b)!=a['sha']:raise ValueError(a['stock'])
    xml=b.decode('utf-8-sig')
    if g:
        for kind in ('parts','adjustments','excluded'):
            for f in g[kind]:
                if stop(f['dims']):
                    result['applied'].append([kind,address(f),f['won']])
    for h in groups:
        if h['gap'] is None:continue
        used=h['parts']+h['adjustments']+h['extra']
        result['probes'].append(dict(table=h['table'],code=h['code'],gap=h['gap'],passed=h['passed'],
            tol=sum(f['scale'] for f in used)+ref['scale'],includes=any(stop(f['dims']) for f in used),
            aggregate=all('AggregateContinuingAndDiscontinued' in f['ctx'] for f in h['parts'])))
    sections=list(re.finditer(r'AASSOCNOTE="D-0-3-(\d+)-0"',xml))
    target=('2','3') if scope=='연결' else ('4','5')
    def section(offset):
        return next((m[1] for m in reversed(sections) if m.start()<=offset),'')
    for m in re.finditer(r'<(?:P|TITLE)\b[^>]*>(.*?)</(?:P|TITLE)>',xml,re.S):
        if '중단' not in m[1] and '양도' not in m[1] and '매각' not in m[1] and '철수' not in m[1]:continue
        sec=section(m.start())
        if sec not in target:continue
        text=clean(m[1])
        hit=DIRECT.search(text) or HINT.search(text)
        if hit and len(text)>12:
            result['notes'].append(dict(offset=m.start(),direct=bool(DIRECT.search(text)),
                text=text[max(0,hit.start()-170):hit.end()+230]))
    for i,m in enumerate(TABLES.finditer(xml),1):
        raw=m[0]
        if section(m.start()) not in target:continue
        pre=clean(xml[max(0,m.start()-1600):m.start()])[-170:]
        if 'Discontinued' not in raw and not DIRECT.search(raw) and not DIRECT.search(pre):continue
        t=Table(i,raw,'',pre,'')
        t.unit=reporting_unit(t)
        if ref and t.unit and currency_of(t.unit)!=currency_of(ref['unit']):continue
        if not t.grid:continue
        grid=Grid(t)
        if DIRECT.search(pre+t.text) and re.search('매출|영업수익|수익|중단영업손익',t.text):
            result['tables'].append(dict(table=t.id,pre=pre,preview=t.text[:360],unit=t.unit,period=t.ctx))
        for k,meta in t.meta.items():
            ctx=meta.get('ACONTEXT','')
            if not ctx.startswith(PERIOD+'_'):continue
            code=meta.get('ACODE','')
            try:_,pairs=parse(ctx)
            except ValueError:continue
            if [v for _,ax,_,v in pairs if ax==CON]!=[{'연결':'ConsolidatedMember','별도':'SeparateMember'}.get(scope)]:continue
            d={ax:v for _,ax,_,v in pairs if ax!=CON}
            y,x=pos(k)
            paths=[t.cells[j] for j in grid.left(y,x)+grid.path(grid.at(z,x) for z in range(1,y))]
            labels=' / '.join(paths)
            if not (stop(d) or 'DiscontinuedOperation' in code or DIRECT.search(labels)):continue
            if code in CODES:kind='매출'
            elif re.search('Revenue|Sales',code,re.I) and re.search('매출액|영업수익|^수익',labels):kind='매출후보'
            elif 'ProfitLoss' in code and ('Discontinued' in code or stop(d)):kind='손익'
            else:continue
            try:amount=won(t,k,t.unit)
            except (ValueError,KeyError,ArithmeticError):amount=None
            f=dict(table=t.id,cell=k,code=code,ctx=ctx,dims=d,labels=labels,unit=t.unit,
                  dec=meta.get('ADECIMAL'),scale=SCALES.get(t.unit),neg=meta.get('ANEGATED',''),
                  raw=t.cells[k],won=amount,kind=kind,pre=pre)
            result['cells'].append(f)
    return result

def write_once(path,b):
    if not path.exists():
        with path.open('xb') as fp:fp.write(b)
    if sha(path.read_bytes())!=sha(b):raise ValueError(path)
    return path

def encode(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()

def run():
    BASE.mkdir(exist_ok=True)
    inputs=load()
    assert [(a['stock'],a['receipt'],a.get('index_sha')) for a in inputs]==[(a['stock'],a['receipt'],a.get('index_sha')) for a in jobs()]
    prior=OUT/'frozen-0b854298a02d3c19a31f68e1742a51c43c4db483df796e22c7c2a11e6839cd4d.json'
    manifest=json.loads(prior.read_bytes())
    for name,digest in manifest.items():
        if name=='tables.json':continue
        if sha((Path(name) if name.endswith('.py') else OUT/name).read_bytes())!=digest:raise ValueError(name)
    cfg=dict(source='ETF_202609, DART main XML',period=PERIOD,retries=0,scan=sha(Path(__file__).read_bytes()),
             rounding='half display unit per input cell',inputs=manifest,model=None)
    with ProcessPoolExecutor(8) as pool:rows=list(pool.map(collect,inputs))
    raw=encode(dict(config=cfg,rows=rows))
    print(write_once(BASE/('source-'+sha(raw)+'.json'),raw))

if __name__=='__main__':run()
