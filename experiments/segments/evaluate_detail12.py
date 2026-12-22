"""Read-only review of fixed DART outputs against the separate evaluation display."""
from pathlib import Path
import json
from hashlib import sha256
from html import escape as e
from decimal import Decimal
from collections import Counter
base=Path(__file__).resolve().parent/'results'
digest='0b953b60d616bf4686e738a28ec8d84a2ac268b13bffd19d7b90e68c69476cf9'
f,=(base/'all_table_candidates/detail_pilot').glob('plan-*/resolved/frozen-'+digest+'.json')
assert sha256(f.read_bytes()).hexdigest()==digest
rows=json.loads(f.read_bytes())['results']
ev=base/'evaluation_only'
template=(ev/'level33-667378e86bfc/index.html').read_text(encoding='utf8')
prefix,tail=template.split('const all=',1)
items,end=json.JSONDecoder().raw_decode(tail)
refs={v['code']:v for v in items}
data=[]
def fmt(a):
    return f'{Decimal(a)/1000000:,f}'
def cell(c):
    return e(c['table']+' '+c['value'])
errors={'invalid child':'상위 항목 반복 또는 부적합한 하위 항목','generic sales type only':'제품·상품·기타 등 일반 구분만 있음','ambiguous or absent label':'품목 셀 확정 불가'}
for r in rows:
    x=refs[r['code']]
    assert x['tid']==r['table'] and x['level']=='SEGMENT'
    extra={v['parent']['value']:v for v in r['details']}
    counts=Counter(v['status'] for v in r['details'])
    x['group']='확보' if counts['일치']+counts['부분'] else '미확보'
    x['summary']=f"{r['scope']} · 일치 {counts['일치']} / 부분 {counts['부분']} / 검토 {counts['검토']} / 미확보 {counts['미확보']}"
    output='<table class="breakdown"><tr><th>사업부 / 하위 항목</th><th>백만원</th><th>근거 셀</th><th>판정</th></tr>'
    for p in r['parents']:
        v=extra.get(p['value'],{})
        status=v.get('status','조정' if p['adjustment'] else '비양수')
        output+=f'<tr class="parent"><td>{e(p["name"])}</td><td>{fmt(p["krw"])}</td><td>{cell(p)}</td><td>{status}</td></tr>'
        groups={}
        for c in v.get('children',[]):
            g=groups.setdefault(c['name'],[0,[]])
            g[0]+=c['krw']
            g[1].append(cell(c))
        for name,(a,cells) in groups.items():
            output+=f'<tr><td>↳ {e(name)}</td><td>{fmt(a)}</td><td colspan=2>{" · ".join(cells)}</td></tr>'
        if status=='부분':
            output+=f'<tr><td>↳ 미세분화 잔액</td><td>{fmt(v["unallocated"])}</td><td colspan=2>차액 계산</td></tr>'
        if status=='검토':
            output+='<tr><td colspan=4>'+e(errors.get(v['error'],v['error']))+'</td></tr>'
    output+=f'</table><p>전사 {fmt(r["total"])}백만원 · 사업부 합계 차이 {r["gap"]:+,}원 · 반올림 범위 이내</p>'
    x['detail']=output
    data.append(x)
prefix=prefix.replace('새 4분류 · 33개사','세부매출 · 12개사').replace('33개사 · DART','세부매출 · DART')
prefix=prefix[:prefix.index('<select id="filter">')]+'<select id="filter"><option value="">전체 12</option><option>확보</option><option>미확보</option>'+prefix[prefix.index('</select>'):]
prefix=prefix.replace('이전 → 새 4분류 · 모두 예시 없음','사업부 금액과 하위 금액은 중복 합산 금지 · 일치는 금액 검산 기준').replace('<div class="dual">','<article id="detail"></article><div class="dual">')
prefix=prefix.replace('</style>','.breakdown td{white-space:normal}.breakdown td:nth-child(2){text-align:right}.parent{background:#ecf4ff;font-weight:bold}#detail{overflow:auto}#tag{display:inline-block}</style>')
js=tail[end:]
js=js[:js.index("$('tag').textContent")]+"$('tag').textContent=x.summary;$('detail').innerHTML=x.detail;"+js[js.index("$('label').textContent"):]
js=js[:js.index('list=all.filter')]+'list=all.filter(x=>!v||x.group===v);'+js[js.index("$('pick').replaceChildren"):]
js=js.replace("x.company+' · '+x.level","x.company+' · '+x.group")
out=ev/('detail12-'+digest[:12])
out.mkdir(exist_ok=True)
(out/'index.html').write_text(prefix+'const all='+json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')+js,encoding='utf8')
print(out,Counter(x['group'] for x in data))
