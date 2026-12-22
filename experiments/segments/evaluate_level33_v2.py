"""Evaluation only. Reuse the reference view after verifying both frozen runs."""
from pathlib import Path
from hashlib import sha256
import json
base=Path(__file__).resolve().parent/'results'
def read(p,h):
    raw=p.read_bytes()
    assert sha256(raw).hexdigest()==h
    return json.loads(raw)

def load_run(key,digest):
    path=base/'all_table_candidates'/'level33'/('inputs-'+key)
    packet=read(path.with_suffix('.json'),key)
    run=read(path/f'levels-{digest}.json',digest)
    assert run['inputs']==path.name+'.json'
    rows=run['results']
    assert len({r['id'] for r in rows})==len(rows)==33
    for j,r in zip(packet['jobs'],rows,strict=True):
        assert r['status']=='completed' and packet['route'][r['level']]==r['route']
        assert all(r[k]==j[k] for k in ('code','table','sha','receipt'))
    return packet['jobs'],rows

oldkey='b717f1ef0e4bf30d8d9f3e29c5c9b5378f9953186839dc1de009f02d962feaca'
oldhash='3a51004efcf595368d3c59697348b224aa321ef848224566c1f8a79f01bb1791'
key='50d2e0e8e87f571d74b1fa746bd3c97336139d74720c28dd65487e0183d249fe'
digest='667378e86bfcdc024b04562b757ec9f1aef2f45be50ba9bcaf4b0b35ed04945f'
jobs,old=load_run(oldkey,oldhash)
current,rows=load_run(key,digest)
assert current==jobs
ev=base/'evaluation_only'
source=(ev/'level33-c3fa140ff82d/index.html').read_text(encoding='utf8')
data,_=json.JSONDecoder().raw_decode(source.split('const all=',1)[1])
for x,r,n in zip(data,old,rows,strict=True):
    assert x['code']==r['code'] and x['tid']==r['table']
    x.update(old=r['level'],before=r['route'],level=n['level'],route=n['route'])
template=Path(__file__).with_name('level33_review.html').read_text(encoding='utf8')
display=Path(__file__).with_name('level33_display.js').read_text(encoding='utf8')
template=template.replace('function show(n){',display+'\nfunction show(n){')
template=template.replace('33개사 원본 비교','새 4분류 · 33개사').replace('2026년 1~9월 누적','이전 → 새 4분류 · 모두 예시 없음 · 2026년 1~9월 누적')
template=template.replace('<option>OTHER</option>','<option>SEGMENT_PRODUCT</option><option>OTHER</option><option value="changed">분류 변경 8</option><option value="route">처리 변경 7</option>')
template=template.replace('!v||x.level===v','!v||(v==="changed"&&x.old!==x.level)||(v==="route"&&x.before!==x.route)||x.level===v')
template=template.replace("$('tag').textContent=x.level+' · '+x.route","$('tag').textContent=x.old+' ('+x.before+') → '+x.level+' ('+x.route+')'")
template=template.replace('</script>',"""function jump(){if(location.hash){$('filter').value='';reset();show(list.findIndex(x=>x.code===location.hash.slice(1)))}}window.onhashchange=jump;jump();</script>""")
out=ev/('level33-'+digest[:12])
out.mkdir(exist_ok=True)
(out/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
