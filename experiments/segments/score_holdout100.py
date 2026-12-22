"""Offline evaluation only, no reranking or feedback to extractors."""
from pipeline_paths import DART_XML
from holdout100 import OUT,s,hashlib,csv,Path,Filing
from table_search50 import SCALES
from revenue_key50 import extract
from collections import Counter
from html import escape
import re
def write(name,data):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0]);w.writeheader();w.writerows(data)
def h(x):return escape(str(x)) if x is not None else '—'
def money(x):return f'{x:,}' if x is not None else '—'
def table(data):
    if not data:return ''
    return '<div class="scroll"><table><tr>'+''.join('<th>'+h(k)+'</th>' for k in data[0])+'</tr>'+''.join('<tr>'+''.join('<td>'+h(v)+'</td>' for v in row.values())+'</tr>' for row in data)+'</table></div>'
manifest=s.read(OUT/'manifest.json')
assert len(manifest)==100
assert all(hashlib.sha256((OUT/(c+'.json')).read_bytes()).hexdigest()==v for c,v in manifest.items())
sample=list(csv.reader((OUT/'sample.csv').read_text(encoding='utf-8-sig').splitlines()))
assert len(sample)==100 and set(manifest)=={x[0] for x in sample}
data=[];cells=[];cards=[];usage=Counter();refs=[];calls=Counter()
for c,name,n in sample:
    fn=c+'.json'
    a=s.read(OUT/fn)
    assert (c,name,n)==(a['code'],a['company'],a['receipt'])
    mem=OUT/'memory'/fn
    logs=s.read(mem)['trace'] if mem.exists() else []
    choice=OUT/'choices'/fn
    if choice.exists():logs.append(s.read(choice))
    assert len(logs)<=6
    calls[len(logs)]+=1
    for x in logs:
        u=x.get('usage')
        if not u:usage['missing']+=1;continue
        usage.update(dict(inp=u['input_tokens'],out=u['output_tokens'],write=u['input_tokens_details'].get('cache_write_tokens',0),cached=u['input_tokens_details'].get('cached_tokens',0)))
    referr=''
    try:
        keys={r[4]:r for r in extract(a)}
        for r in keys.values():refs.append(dict(zip('코드 회사 접수번호 범위 기간 매출액_원 원문행 원문단위 ACONTEXT'.split(),r)))
    except (ValueError,IndexError,KeyError,AssertionError) as e:
        raw=DART_XML.joinpath(c,n+'.xml').read_text(encoding='utf-8-sig')
        sec=raw.partition('AASSOCNOTE="D-0-3-2-0"')[2].partition('AASSOCNOTE="D-0-3-3-0"')[0]
        referr='연결재무제표 구간에 표 없음' if '<TABLE ' not in sec else '표준 연결 매출 태그 없음' if 'ACODE="ifrs-full_Revenue"' not in sec else '연결 매출 기간 또는 단위 확인 필요'
        keys={}
    period={'누적':'2026.01~09','당분기':'2026.07~09'}.get(a['period'],'2026.01~09')
    target=keys[period][5] if period in keys else None
    rows=a['extracted'];tid=a['table_id']
    total=sum(r['krw'] for r in rows) if rows else None
    tol=sum(SCALES[r['unit']] for r in rows)/2
    diff=total-target if rows and target is not None else None
    status='추출 실패' if not rows else '기준값 없음' if target is None else '정확 일치' if not diff else '반올림 범위' if abs(diff)<=tol else '불일치'
    brief=[];sources=[]
    if tid!='NONE':
        f=Filing(c,n)
        assert f.sha==a['sha']
        assert len({(r['table'],r['value']) for r in rows})==len(rows)
        for k in dict.fromkeys([tid]+[r.get('label_table',tid) for r in rows]):
            t=f.tables[k];grid=t.grid
            hits={r['value'] for r in rows if r['table']==k}|{r['label'] for r in rows if r.get('label_table',tid)==k}
            lines=''.join('<p>'+re.sub(r'(R\d+C\d+)=',lambda m:'<mark>'+m[1]+'</mark>=' if m[1] in hits else m[0],h(line))+'</p>' for line in grid)
            sources.append(f'<details><summary>{k}　{h(f.sections[t.section][0])}　{h(t.unit)}</summary>{h(t.pre)}<div class="raw">{lines}</div>{h(t.post)}</details>')
        for r in rows:
            ltid=r.get('label_table',tid)
            assert f.tables[ltid].cells[r['label']]==r['name'] and f.tables[tid].cells[r['value']]==r['raw']
            b=dict(구분=r['kind'],명칭=r['name'],금액_원=r['krw'],명칭셀=ltid+' '+r['label'],금액셀=tid+' '+r['value'],원문=r['raw'],단위=r['unit'])
            cells.append(dict(기업=name,코드=c,접수번호=n,**b))
            brief.append(dict(b,금액_원=money(r['krw'])))
    if a['error'].startswith('StopIteration'):a['error']='금액이 있는 첫 행을 찾지 못함'
    row=dict(기업=name,코드=c,평가=status,단계=a['stage'],선택=a.get('selected_id',tid),사용표=tid,형태=a['layout'],범위=a['scope'],기간=a['period'],추출합계=total,연결매출=target,차이=diff,허용차=tol,셀수=len(rows),오류=a['error'],기준값오류=referr,접수번호=n,선택이유=a['reason'],대체근거=a.get('fallback',''))
    data.append(row)
    cards.append(f'''<details data-name="{h(name)} {c}" data-status="{status}" data-scope="{a['scope']}"><summary><strong>{h(name)}</strong>　{status}　·　{tid}　·　{a['scope']}　·　{money(total)} 원</summary>
    <p><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={n}">DART {n}</a>　{h(a['stage'])}　{h(a['layout'])}　{h(a['period'])}</p>
    <p>선택 이유　{h(a['reason'])} {h(row['대체근거'])}</p><b>{h(a['error'])} {h(referr)}</b>
    {table([dict(추출합계=money(total),연결매출=money(target),차이=money(diff),허용차=money(tol))])}{table(brief)}{''.join(sources)}</details>''')
write('evaluation.csv',data);write('cells.csv',cells);write('reference.csv',refs)
stat=Counter(r['평가'] for r in data)
ok=stat['정확 일치']+stat['반올림 범위']
print(stat,Counter((r['평가'],r['범위']) for r in data))
print(calls,usage,(usage['inp']*.10+usage['write']*.025-usage['cached']*.09+usage['out']*.50)/1e6)
for r in data:
    if r['평가'] not in ('정확 일치','반올림 범위'):print(r['기업'],r['평가'],r['차이'],r['오류'][:40],r['기준값오류'][:30])
opts=''.join(f'<option value="{k}">{k} {v}</option>' for k,v in stat.items())
(OUT/'index.html').write_text('''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>사업부 매출 검증 · 신규 100개사</title>
<style>body{background:#f0f5f7;color:#143148;font:16px/1.65 "Malgun Gothic",sans-serif;max-width:1160px;margin:30px auto;padding:0 14px}details,article,input,select{border:1px solid #ccd9e4;background:white;border-radius:10px;padding:15px;margin:9px 0}article{background:#123448;color:white;padding:20px}summary{cursor:pointer}strong{font-size:20px}b{color:#923e18}a{color:#006e79}nav{position:sticky;top:0;background:#f0f5f7}input,select{font-size:16px}table{width:100%;border-collapse:collapse}th,td{padding:8px;text-align:left;white-space:nowrap;border-bottom:1px solid #dae4eb}th{background:#e7f2f6}.scroll{overflow:auto;margin:14px 0}.raw{font:14px/1.7 monospace;overflow:auto;max-height:500px}.raw p{border-bottom:1px solid #ddd}mark{background:#a4efda}</style>
<article>2026년 3분기　/　ETF 편입기업　/　시드 20261215<h1>사업부 매출 검증 · 신규 100개사</h1>'''+f'''추출 {100-stat['추출 실패']}건　·　비교 가능 {ok+stat['불일치']}건　·　금액 일치 {ok}건　·　불일치 {stat['불일치']}건</article>
<p>기존 50개사를 제외한 711개사 중 100개사를 무작위 추출했습니다. 최초 실행 결과를 고정한 후 연결 손익계산서의 같은 기간 매출과 대조했습니다. 단위는 원이며 반올림 허용차는 원문 금액 셀별 표시 단위의 절반을 합산했습니다.</p>
<p>범위 불명도 수치 비교에 포함합니다. 총액 일치만으로 사업부명이나 개별 금액의 정확성을 보장할 수 없습니다. 기준값 없음은 독립 비교 코드가 연결매출을 확보하지 못한 경우입니다.</p>
<nav><input id="q" placeholder="기업명 또는 코드"> <select id="filter"><option value="">전체 100개사</option>{opts}</select> <select id="scope"><option value="">모든 범위</option><option>연결</option><option>별도</option><option>불명</option></select>　<a href="evaluation.csv">평가</a>　<a href="cells.csv">금액 셀</a>　<a href="reference.csv">비교 기준</a></nav><main>'''+''.join(cards)+'''</main>
<script>document.oninput=()=>{const get=id=>document.querySelector(id).value;for(const d of document.querySelectorAll('main>details'))d.hidden=!d.dataset.name.toLowerCase().includes(get('#q').toLowerCase())||!!get('#filter')&&get('#filter')!==d.dataset.status||!!get('#scope')&&get('#scope')!==d.dataset.scope}</script></html>''',encoding='utf8')

