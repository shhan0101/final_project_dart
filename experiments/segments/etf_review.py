"""Offline report. The key never influences the chosen plans."""
from etf_universe import ROOT,s,Counter,csv
from html import escape
import hashlib,re
def cost():
    t=Counter()
    for k in ['choices','memory','agent3']:
        for p in (ROOT/k).glob('*.json'):
            a=s.read(p)
            for x in a['trace'] if k=='memory' else [a]:
                u=x.get('usage')
                if not u:continue
                t['input']+=u['input_tokens'];t['output']+=u['output_tokens']
                t['write']+=u['input_tokens_details'].get('cache_write_tokens',0) or 0
                t['cached']+=u['input_tokens_details']['cached_tokens']
    return (t['input']*.1+t['output']*.5+t['write']*.025-t['cached']*.09)/1e6
def match(v,t):return abs(v-t)*1000<=abs(t)
def fmt(v):return f'{v:,}' if type(v)==int else escape(str(v if v!=None else '—'))
def link(n,label):return f'<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={n}" target="_blank">{label} ↗</a>' if n else ''
u=s.read(ROOT/'universe.json');manifest=s.read(ROOT/'manifest.json')
assert set(manifest)=={c for c,d in u.items() if 'q3' in d}
data=[];cards=[];items=[]
for c,d in sorted(u.items(),key=lambda e:e[1]['name']):
    fn=c+'.json';p=ROOT/'final'/fn
    if c in manifest:
        assert hashlib.sha256(p.read_bytes()).hexdigest()==manifest[c]
        a=s.read(p);b=s.read(ROOT/'python'/fn)
        assert a['receipt']==d['q3'] and a['code']==c
    else:a=b=dict(rows=[],state='대상 XML 없음')
    h=s.read(ROOT/'hk'/fn);t=h.get('target');v=a.get('amount')
    stage=a.get('reason',a['state']);plan=a.get('plan','')
    route='보류' if plan=='HOLD' else '유지' if plan=='KEEP' else '복수표' if plan.startswith('MERGE') else '대체표' if plan else '미호출'
    status='평가 제외' if t is None else '미확정' if v is None else '합계 일치' if match(v,t) else '금액 차이'
    rows=a['rows'];hk=h.get('rows',[])
    flags=', '.join(a.get('flags',[]));gap=v-t if t!=None and v!=None else None
    detail='비교 불가'
    if status=='합계 일치' and hk and all(x[1]!=None for x in hk):
        detail='행 수 다름' if len(rows)!=len(hk) else '행 금액 일치' if all(match(i,j) for i,j in zip(sorted(r['krw'] for r in rows),sorted(r[1] for r in hk))) else '행 금액 차이'
    note=''
    if c=='123890' and plan=='HOLD' and d.get('q3')=='20261116000815':
        note='직접 검토 · 연결 손익계산서 영업수익 1~5번에 환입액 포함. T41은 T37의 대리사무와 기타 합계에 이미 포함. T37·43·45·47·49 합산 188,969,151,000원. 수익 유형 분류로 별도 표시하며 자동 성공 건수에서 제외.'
    group='신규' if (ROOT/'choices'/fn).exists() else '기존' if c in manifest else '미대상'
    st=a.get('statement',{})
    rec=dict(기업=d['name'],코드=c,표본=group,한경판정=status,행비교=detail,단계=stage,Agent3=route,최초표=a.get('first',''),Python표=b.get('table',''),최종표=a.get('table',''),추출원=v,한경원=t,차이원=gap,한경제외사유=h['reason'],확인사항=flags,범위=st.get('scope',''),공시누적원=st.get('TQA'),공시단독원=st.get('TQQ'),판정근거=a.get('review',''),직접검토=note,신호=bool(a.get('notes') or a.get('explicit') or a.get('mixed')),당기=d.get('q3',''),반기=d.get('half',''),일분기=d.get('q1',''),전년=d.get('annual',''))
    data.append(rec)
    period=' · '.join(link(d[k],l) for k,l in [('q3','3분기'),('half','반기'),('q1','1분기'),('annual','전년 사업보고서')] if k in d)
    left=''
    for r in rows:
        ref=r.get('table',a['table'])+' '+r['value']
        if r.get('prior'):ref+=' + 반기 '+r['prior']['table']+' '+r['prior']['value']
        items.append(dict(기업=d['name'],코드=c,항목=r['name'],매출원=r['krw'],출처=ref,검토=flags,한경판정=status))
        left+=f"<tr><td>{fmt(r['name'])}</td><td>{fmt(r['krw'])}</td><td>{fmt(ref)}</td></tr>"
    right=''.join(f'<tr><td>{fmt(n)}</td><td>{fmt(x)}</td><td>FS-Q {j}행</td></tr>' for n,x,j in hk)
    checks=[f"복수표 교차검산 · {r['table']} {r['value']} {r['name']} {r['krw']:,}원 / 손익계산서 누적 {r['statement_krw']:,}원" for r in a.get('merge_check',[])]
    reasons=[note,*checks,flags,a.get('method'),('Agent 3 최초 의견 · '+a['review']) if a.get('review') else '',h['reason'],a.get('notice'),d.get('other') if not period else '']
    traces=''.join('<li>'+fmt(k)+' · '+fmt(vv)+'</li>' for k,vv in a.get('trace',[])+a.get('notes',[]))
    cards.append(f"""<details data-k="{status}|{route}|{rec['신호']}|{group}|{bool(flags)}"><summary><strong>{fmt(d['name'])} <small>{c}</small></strong><b>{status}</b><span>{fmt(v)}</span><span>{fmt(t)}</span><span>{stage}</span><span>{route}</span></summary>
<section>{period}<p>{fmt(rec['범위'])} 누적 {fmt(st.get('TQA'))}원 · 3개월 {fmt(st.get('TQQ'))}원 · 한경과 차이 {fmt(gap)}원 · {detail}</p>
<p>최초 {fmt(a.get('first'))} → Python {fmt(b.get('table'))} → 최종 {fmt(a.get('table'))} · {group}</p>
{''.join('<p>'+fmt(z)+'</p>' for z in reasons if z)}
<div><article>공시 추출 내역<table>{left}</table></article><article>한경 FS-Q {' + '.join(h.get('cols',[]))}<table>{right}</table></article></div><ul>{traces}</ul></section></details>""")
for file,records in [('review',data),('rows',items),('key',[r for r in data if r['한경원']!=None])]:
    with (ROOT/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        if file=='key':records=[{k:r[k] for k in ['기업','코드','한경원']} for r in records]
        w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
for k in ('한경판정','단계','Agent3','행비교','표본','신호'):print(k,Counter(r[k] for r in data))
print('신규',Counter(r['한경판정'] for r in data if r['표본']=='신규'))
print('차이',[r['기업'] for r in data if r['한경판정']=='금액 차이'])
print('usage USD',cost())
counts=Counter(r['한경판정'] for r in data)
page=(ROOT.parent.parent/'etf_review.html').read_text(encoding='utf8')
(ROOT/'index.html').write_text(page.replace('CARDS',''.join(cards)).replace('STATS',' · '.join(k+' '+str(counts[k]) for k in ['합계 일치','금액 차이','미확정','평가 제외'])),encoding='utf8')

