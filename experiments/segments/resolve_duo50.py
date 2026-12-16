"""Resolve model label formatting against shown XML only. Preserve original responses."""
from table_duo50 import OUT, LOG, Filing, materialize, save, re, json
from pathlib import Path
import hashlib

def coords(k):
    return tuple(map(int,re.fullmatch(r'R(\d+)C(\d+)',k).groups()))

def resolve(a,pages):
    f=Filing(a['code'],a['receipt'])
    assert f.sha==a['sha']
    seen={(i,key) for i,t in pages.items() for key in re.findall(r'(R\d+C\d+)=',' '.join(t['rows']))}
    rows=[]
    for r in a['rows']:
        i=r['table']
        t=f.tables[i]
        _=t.grid
        refs=re.findall(r'R\d+C\d+',r['label'])
        if not refs:
            y,x=coords(r['value'])
            hits=[k for k,s in t.cells.items() if (i,k) in seen and s.strip()==r['label'].strip()
                and coords(k)[0]<=y and coords(k)[1]<=x]
            if len(hits)!=1:raise ValueError('명칭 좌표 모호 '+r['label'])
            refs=hits
        if not all((i,k) in seen for k in refs):raise ValueError('원문 좌표 없음 '+r['label'])
        rows.append(dict(r,label=refs[0]))
    cells=materialize(f,dict(a,rows=rows),seen)
    for r,cell in zip(a['rows'],cells):
        if r['label']!=cell['label']:cell['model_label']=r['label']
    return cells

if __name__=='__main__':
    files=sorted(OUT.glob('[0-9]*.json'))
    assert len(files)==50
    frozen=OUT/'resolved'
    frozen.mkdir(exist_ok=True)
    for path in files:
        a=json.loads(path.read_text(encoding='utf8'))
        if a['error'].startswith('미열람 셀'):
            try:
                a['extracted']=resolve(a,json.loads((LOG/path.name).read_text(encoding='utf8'))['selection_input']['pages'])
                a['status']=a['trace'][-1]['response']['status']
                a['raw_error']=a['error']
                a['error']=''
            except (ValueError,KeyError,ArithmeticError) as exc:
                print(a['company'],str(exc))
                a['error']=str(exc)
        save(frozen/path.name,a)
    save(frozen/'manifest.json',{p.name:hashlib.sha256((frozen/p.name).read_bytes()).hexdigest() for p in files})

