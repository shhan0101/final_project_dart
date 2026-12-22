"""Read frozen decisions first, then render a separate evaluation-only viewer."""
from pathlib import Path
from hashlib import sha256
import json,re,io
from html import escape
from decimal import Decimal
import openpyxl
from evaluate_table_only50 import table
from all_table_candidates import ROOT,TABLES

base=Path(__file__).resolve().parent/'results'
key='69e80cbfd128a01cb21a99f348e5e8575f2e2373b646586edb2aee1612a60d1a'
digest='c3fa140ff82de3c11c83624abb89c843cd44c9f07c771143f075caef626ff8cb'
folder=base/'all_table_candidates'/'level33'/('inputs-'+key)
def read(path,h):
    data=path.read_bytes()
    assert sha256(data).hexdigest()==h
    return json.loads(data)

run=read(folder/f'levels-{digest}.json',digest)
assert run['inputs']==folder.name+'.json'
jobs=read(folder.with_suffix('.json'),key)['jobs']
assert len(jobs)==len(run['results'])==33
out=base/'evaluation_only'/('level33-'+digest[:12])
out.mkdir(exist_ok=True,parents=True)
data=[]
for j,r in zip(jobs,run['results'],strict=True):
    assert all(j[k]==r[k] for k in ('code','receipt','sha','table','line'))
    code=r['code']
    src=ROOT/code/(r['receipt']+'.xml')
    raw=src.read_bytes()
    assert sha256(raw).hexdigest()==j['sha']
    xml=raw.decode('utf-8-sig')
    hit=list(TABLES.finditer(xml))[int(j['table'][1:])-1]
    assert xml.count('\n',0,hit.start())+1==j['line']
    view=table(re.sub(r'<([가-힣][가-힣 ]*)>',r'&lt;\1&gt;',hit[0]))
    preceding=xml[:hit.start()].rstrip()
    unit=''
    if preceding.endswith('</TABLE>'):
        caption=preceding[preceding.rfind('<TABLE '):]
        units=re.findall(r'단위\s*[:：]\s*(백만원|천원|억원|원)',caption)
        if len(caption)<2500 and len(units)==1:
            unit=units[0]
    path,=base.glob('epic_excel*/'+code+'.xlsx')
    buf=path.read_bytes()
    wb=openpyxl.load_workbook(io.BytesIO(buf),read_only=True,data_only=True)
    assert str(wb['Cover']['D9'].value).removeprefix('A')==code
    q=list(wb['FS-Q'].iter_rows(max_row=90,max_col=58,values_only=True))
    wb.close()
    assert '백만원' in q[6][1] and [str(x)[:7] for x in q[6][55:58]]==['2026-03','2026-06','2026-09']
    assert q[8][1] in ('매출액','영업수익')
    rows=[]
    for n,row in enumerate(q[8:],9):
        if row[1]=='매출총이익': break
        if n==10 or not row[1]: continue
        vals=row[55:58]
        def fmt(v):
            if v is None: return '—'
            if type(v) in (int,float,Decimal): return format(Decimal(str(v)),',f')
            return escape(str(v))
        total=sum(Decimal(str(v)) for v in vals) if all(type(v) in (int,float) for v in vals) else None
        rows.append(f'<tr><td>{n}</td><td>{escape(str(row[1]))}</td>'+''.join('<td>'+fmt(v)+'</td>' for v in (*vals,total))+'</tr>')
    else: raise ValueError(code)
    print(code,r['company'],len(rows),flush=True)
    data.append(dict(company=r['company'],code=code,tid=j['table'],level=r['level'],route=r['route'],
        dart=view,src=src.as_uri(),head=j['payload']['목차'],context=j['payload']['표 직전 문구'],unit=unit,
        overview=j['payload']['사업의 개요'],book=path.as_uri(),hash=sha256(buf).hexdigest(),
        ref=''.join(rows),missing=len(rows)<=2))
template=Path(__file__).with_name('level33_review.html').read_text(encoding='utf8')
template=template.replace('function show(n){',Path(__file__).with_name('level33_display.js').read_text(encoding='utf8')+'\nfunction show(n){')
(out/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
print(out)
