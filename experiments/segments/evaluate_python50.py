"""Offline comparison only, after a complete sample is frozen."""
from select_only50 import OUT,read
from table_search50 import Filing,SCALES
from html import escape
from pathlib import Path
from collections import Counter,defaultdict
import csv,hashlib,re

def csvrows(path):
    with open(path,encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def show(s):
    if s is None:return '—'
    return f'{s:,}' if isinstance(s,int) else escape(str(s))
def table(rows):
    if not rows:return ''
    return '<div class="scroll"><table><tr>'+''.join('<th>'+show(k)+'</th>' for k in rows[0])+'</tr>'+''.join('<tr>'+''.join('<td>'+show(v)+'</td>' for v in row.values())+'</tr>' for row in rows)+'</table></div>'
manifest=read(OUT/'manifest.json')
assert len(manifest)==50
for fn,h in manifest.items():assert hashlib.sha256((OUT/fn).read_bytes()).hexdigest()==h
records=[read(OUT/fn) for fn in manifest]
assert len(set(r['code'] for r in records))==50
keys={(r['종목코드'],r['접수번호'],r['기간']):int(r['매출액_원']) for r in csvrows('results/revenue_key50.csv')}
old={r['코드']:r for r in csvrows('results/table_duo50/resolved/evaluation.csv')}
summary=[];cells=[];segments=[];details=[];usage=Counter()
for a in records:
    c,n,name,tid=a['code'],a['receipt'],a['company'],a['table_id']
    assert old[c]['접수번호']==n
    u=a['usage']
    usage.update(dict(inp=u['input_tokens'],out=u['output_tokens'],write=u['input_tokens_details'].get('cache_write_tokens',0),cached=u['input_tokens_details'].get('cached_tokens',0)))
    f=Filing(c,n)
    assert f.sha==a['sha']
    t=f.tables.get(tid)
    grid=t.grid if t else []
    rows=a['extracted']
    selected=a.get('selected_id',tid)
    labels=f.tables[rows[0].get('label_table',tid)] if rows else t
    labelgrid=labels.grid if labels else []
    assert all(t.cells[r['value']]==r['raw'] and labels.cells[r['label']]==r['name'] for r in rows)
    assert len(set(r['value'] for r in rows))==len(rows)
    period={'누적':'2026.01~09','당분기':'2026.07~09'}.get(a['period'])
    total=sum(r['krw'] for r in rows) if rows else None
    target=keys[c,n,period] if period else None
    diff=total-target if total is not None and target is not None else None
    tol=sum(SCALES[r['unit']] for r in rows)/2
    result='비교 불가' if diff is None else '정확 일치' if not diff else '반올림 범위' if abs(diff)<=tol else '불일치'
    scope=a['scope']
    status=result if scope=='연결' else '범위 미확인' if rows else '추출 제외'
    if status not in ('정확 일치','반올림 범위'):print(name,status,result,diff)
    # Structural screen only, not independently annotated table labels.
    structure='미선택' if not t else '지역·고객' if re.search(r'=(?:지역|국가별|주요고객)(?: |$)',' '.join(grid[:5])) else '매출 후보'
    group=defaultdict(list)
    for r in rows:
        group[r['kind'],labels.id+' '+r['label'],r['name']].append(r)
        cells.append(dict(기업=name,코드=c,표=tid,구분=r['kind'],사업부=r['name'],명칭셀=r['label'],금액셀=r['value'],원문=r['raw'],단위=r['unit'],금액_원=r['krw'],접수번호=n))
    brief=[dict(구분=k,명칭=s,금액_원=sum(r['krw'] for r in rs),명칭셀=l,금액셀=' · '.join(r['value'] for r in rs)) for (k,l,s),rs in group.items()]
    segments.extend(dict(기업=name,코드=c,표=tid,기간=a['period'],범위=scope,**r) for r in brief)
    record=dict(기업=name,코드=c,표=tid,표구조=structure,형태=a['layout'],기간=a['period'],범위=scope,기준=a['basis'],추출합계=total,연결매출=target,차이=diff,평가=status,숫자비교=result,이전평가=old[c]['평가'],접수번호=n,선택이유=a['reason'],제외사유=a['error'])
    for cell in cells[len(cells)-len(rows):]:cell['명칭표']=labels.id
    record.update(최초선택=selected,대체근거=a.get('fallback',''),표시단위=t.unit if t else '',허용차_원=tol)
    summary.append(record)
    hits={r['value'] for r in rows}
    if labels==t:hits.update(r['label'] for r in rows)
    source=''.join('<p>'+re.sub(r'(R\d+C\d+)=',lambda m:('<mark>'+m[1]+'</mark>' if m[1] in hits else m[1])+'=',show(line))+'</p>' for line in grid)
    if labels!=t:
        source='<h4>'+labels.id+' 사업부명 근거</h4>'+show(f.sections[labels.section][1][:80])+'<p>'+show(' / '.join(labelgrid))+'</p><h4>'+tid+' 매출 근거</h4>'+source+show(t.post)
    details.append(f'''<details data-status="{status}" data-name="{show(name)} {c}"><summary><b>{show(name)}</b>　{tid}　{status}　·　{show(total)} 원</summary>
    <p><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={n}">DART {n}</a>　{show(f.sections[t.section][0] if t else '')}　{a['layout']}</p>
    <p>Agent 2 최초 선택 {selected}　{show(a['reason'])}</p><strong>{show(a.get('fallback',a['error']))}</strong>
    <p>표시 단위 {show(t.unit if t else '')}　·　반올림 허용차 ±{tol:,.1f}원</p>
    {table([{k:record[k] for k in ['기간','범위','기준','추출합계','연결매출','차이','숫자비교','이전평가']}])}
    {table(brief)}<details><summary>선택 원표와 사용한 셀</summary><div class="raw">{show(t.pre if t else '')}{source}</div></details></details>''')
for fn,data in [('evaluation.csv',summary),('cells.csv',cells),('segments.csv',segments)]:write(fn,data)
count=Counter(x['평가'] for x in summary)
num=Counter(x['숫자비교'] for x in summary)
ok=count['정확 일치']+count['반올림 범위']
allok=num['정확 일치']+num['반올림 범위']
print(count,num,Counter(x['표구조'] for x in summary),len(segments),len(cells))
print(usage,(usage['inp']*.1+usage['write']*.025-usage['cached']*.09+usage['out']*.5)/1e6)
options=''.join(f'<option value="{k}">{k} {v}</option>' for k,v in count.items())
(OUT/'index.html').write_text('''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>사업부별 매출 추출 실험</title>
<style>body{background:#f1f5f8;color:#183449;font:16px/1.65 "Malgun Gothic",sans-serif;max-width:1160px;margin:36px auto;padding:0 14px}details,article,input,select{border:1px solid #ccd9e4;background:white;border-radius:10px;padding:15px;margin:9px 0}article{background:#123448;color:white;padding:20px}summary{cursor:pointer}b{font-size:20px}a,strong{color:#006e79}nav{position:sticky;top:0;background:#f1f5f8}input,select{font-size:16px}table{width:100%;border-collapse:collapse}th,td{padding:8px;text-align:left;white-space:nowrap;border-bottom:1px solid #dae4eb}th{background:#e7f2f6}.scroll{overflow:auto;margin:14px 0}.raw{font:14px/1.7 monospace;white-space:pre-wrap}.raw p{border-bottom:1px solid #ddd}mark{background:#a4efda}</style>
<article>2026년 3분기　/　50개사　/　원 단위<h1>사업부별 매출 추출</h1>'''+f'''표 ID 반환 50건　·　Python 추출 {sum(bool(a['extracted']) for a in records)}건　·　연결 범위 확인 및 금액 일치 {ok}건　·　범위 미확인 포함 금액 일치 {allok}건</article>
<p>동일한 탐색 후보에서 표 하나를 선택하고 XML 원문에서 금액을 읽었습니다. 사업의 내용에서 명확한 기간 구분 없이 연간 수치와 함께 제시한 3분기 금액은 누적으로 가정했습니다. 합계 비교에는 품목·서비스 표가 포함됩니다. 총액 일치는 사업부별 명칭과 금액의 정확성을 보장하지 않습니다.</p>
<p>범위 미확인은 연결 여부가 명시되지 않은 표입니다. 차이는 추출합계에서 연결매출을 뺀 금액이며 반올림 허용치는 사용한 각 셀의 표시 단위 절반을 더했습니다.</p>
<nav><input id="q" placeholder="기업명 또는 코드"> <select id="filter"><option value="">전체 50개사</option>{options}</select>　<a href="evaluation.csv">기업별 평가</a>　<a href="segments.csv">사업부별 매출</a>　<a href="cells.csv">원문 셀</a></nav><main>'''+''.join(details)+'''</main>
<script>document.oninput=()=>{for(let d of document.querySelectorAll('main>details'))d.hidden=!d.dataset.name.toLowerCase().includes(document.querySelector('#q').value.toLowerCase())||!!document.querySelector('#filter').value&&d.dataset.status!==document.querySelector('#filter').value}</script></html>''',encoding='utf8')

