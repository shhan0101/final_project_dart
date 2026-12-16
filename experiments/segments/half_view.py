"""Build a portable HTML report from a frozen run. No server or external JS."""
from code765_key import verify,read,root
from collections import defaultdict
import csv,json,sys
from pathlib import Path
w=root/sys.argv[1]
man=verify(w)
def load(p):
    with (w/p).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
audit={d['코드']:d for d in load('segment_audit.csv')}
hk=read(w/'fsq.json')
sales=defaultdict(list)
for r in load('paths/sales.csv'):
    sales[r['코드']].append([r[k] for k in ['표시명','금액원','표','금액셀','사업부문','매출유형','품목','판매구분','조정']])
strict=w/'external/strict.json'
ext=read(strict) if strict.exists() else {}
anchor=read(w/'anchor/result.json') if (w/'anchor/detail.csv').exists() else {}
items=[]
scan='segment_scan' if (w/'segment_scan/summary.json').exists() else 'subsegments'
child_file=w/scan/'result.json'
universe=read(root/'universe.json')
children=read(child_file) if child_file.exists() else {}
if anchor and (w/'anchor/review.json').exists():
    for code,opts in read(w/'anchor/review.json').items():
        for opt in opts:
            parent=next(r for r in anchor[code] if r['parent']==opt['parent'] and r['amount']==opt['amount'])
            assert parent['state']=='미확정'
            parent.update(state='전체 표 후보',split=opt)
for d in load('companies.csv'):
    c=d['코드'];a=audit[c];p=c+'.json';o=read(w/'output'/p)
    assert len(sales[c])==len(o['rows'])==int(d['추출행'])
    tables=read(w/'path_sources'/p) if sales[c] else {}
    for r,b in zip(sales[c],o['rows']):
        assert r[3] in tables[r[2]]['cells'] and r[3]==b['value'] and int(r[1])==b['krw']
    d.update({k:a[k] for k in ['검토','상위명수','한경조정제외명수','부문']})
    d.update(s=sales[c],h=[[n,str(v) if v!=None else '',j] for n,v,j in hk[c].get('rows',[])],cols=hk[c].get('cols',[]),tables=tables,unit=o.get('unit',''),hits=o.get('hit_count'))
    d['children']=children.get(c,[])
    d['population']='기존 표본' if c in universe else '신규 편입'
    for z in d['children']:
        if z['status']=='판매경로·지역 제외':z.pop('control',None)
    d['childTables']={}
    if any(z.get('children') for z in d['children']):
        grids=read(w/scan/'grids'/p)['grids']
        for z in d['children']:
            if not z.get('children'):continue
            for tid in {z['table'],z.get('control',z['table']).split(':')[0]}:
                g=grids[tid]
                d['childTables'][tid]={k:g[k] for k in ['cells','spans','height','unit','section']}
    if ext:d['ext']=ext.get(c)
    if anchor:d['anchor']=anchor.get(c,[])
    items.append(d)
assert len(items)==len(man) and {x['코드'] for x in items}==set(man)
from segment_match import audit
audit(items,w)
html=Path(__file__).with_suffix('.html').read_text(encoding='utf8')
html=html.replace('<!--CHILD_VIEW-->',Path(__file__).with_name('child_view.html').read_text(encoding='utf8'))
if scan=='segment_scan':
    scope=read(w/'universe.json')
    assert all(not d['접수번호'] or d['접수번호']==scope[d['코드']]['q3'] for d in items)
    for old,new in [('2026년 반기','코스피 2026년 3분기 누적'),('2026 반기','코스피 2026년 3분기'),('2026년 1–6월','코스피 2026년 1–9월'),('한경 1·2분기 합계','한경 1~3분기 합계'),('반기 매출','3분기 누적 매출'),('1~6월','1~9월'),('4~6월','7~9월'),('1분기와 2분기','1~3분기'),('반기매출_','코스피_3분기누적_'),('3분기 누적보고서','3분기보고서')]:html=html.replace(old,new)
    html=html.replace('/*STAT*/null',json.dumps(read(w/scan/'summary.json'),ensure_ascii=False))
if ext:
    html=html.replace('</html>',Path(__file__).with_name('external_view.html').read_text(encoding='utf8')+'</html>')
    html=html.replace('<h1>기업별 추출 사업부</h1>',"""<h1>기존 추출 · 내부거래 포함 가능</h1><button onclick="location.hash='external'">외부매출 보기</button>""")
if anchor:
    html=html.replace('</html>',Path(__file__).with_name('anchor_view.html').read_text(encoding='utf8')+'</html>')
    html=html.replace("const on=['','#external']", "const on=['#external']").replace('<div id="exStats">',"""<button onclick="location.hash='anchor'">사업부별 세분화</button><div id="exStats">""")
html=html.replace('/*DATA*/',json.dumps(items,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
(w/'dashboard.html').write_text(html,encoding='utf8')
print(len(items),sum(len(x['s']) for x in items))

