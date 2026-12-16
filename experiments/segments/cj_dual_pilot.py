"""Offline CJ 2026 Q3 pilot. Reviewed XML selectors are filing-specific.
Use stored Luna proposals as leads, never as a source of amounts or ground truth.
"""
import csv, html, json, re, sqlite3, zipfile
from collections import Counter
from cj_cd import source, clean, Table, read, w, dest, code

OUT=dest.parent/'dual'
M=1_000_000
def require(ok,msg):
    if not ok: raise ValueError(msg)

def verdict(rows,field,target):
    vals=[r[field] for r in rows if r[field] is not None]
    diff=sum(vals)-target if vals else None
    if not rows or len(vals)!=len(rows): return '근거 부족'
    if abs(diff)*2>(len(vals)+1)*M or abs(diff)*1000>target: return '불일치'
    if any(r['scope']!='CJ그룹' or not r['assigned'] for r in rows): return '범위 확인 필요'
    return '일치' if not diff else '반올림 범위'

def run():
    OUT.mkdir(parents=True,exist_ok=True)
    _,tables=source()  # verifies receipt and SHA
    selected=read(w/'sales_pair/revenue_pairs.json')[code]
    original=read(w/'output'/(code+'.json'))
    leads=read(dest.parent/'explore/all.json')['items']
    paired=[]; cells={}
    for i,t in enumerate(tables,1):
        text=re.sub(r'\s','',clean(t[0]))
        if '내부매출액' in text and '총매출액' in text and '2025년3분기' not in text[:15] and '2024년3분기' not in text[:15]:
            paired.append(i)
        if i in (6,8,11,20,22,26,32,34,41,128,191,199,213,273,692):
            b=Table(i,t[0],'','','')
            _=b.grid
            cells[i]=b.cells
    require({191,199,213}<=set(paired),'Check dual tables')
    def val(i,k):
        v=cells[i][k].strip().replace(',','')
        if v in ('-','—',''):return None
        if v.startswith('(') and v.endswith(')'):v='-'+v[1:-1]
        return int(v)*M
    def verify_pair(i,g,a,n):
        gross,adj,net=[val(i,k) for k in (g,a,n)]
        require(gross is not None and net is not None and
                (gross==net if adj is None else abs(gross+adj-net)<=M),f'T{i} {g} {n}')
        return gross,net
    parents=[];children=[];seen=set()
    require(selected['table']=='T191' and len(selected['parts'])==5,'unexpected parent selection')
    for j,p in enumerate(selected['parts']):
        g,a,n=[p[x][0] for x in ('gross','internal','direct')]
        gross,net=verify_pair(191,g,a,n)
        require((gross,net)==(p['gross_won'],p['external_won']),'stale parent')
        require(net==val(6,f'R{3+j}C3') and abs(gross-val(692,f'R{3+j}C8'))<=M,'parent crosscheck')
        parents.append(dict(segment=p['name'],external_revenue=net,gross_revenue=gross,
                            removal=gross-net,refs=f'T191:{g},{a},{n} / T6:R{3+j}C3 / T692:R{3+j}C8'))
    total=sum(p['external_revenue'] for p in parents)
    require(abs(total-original['statement']['TQA'])*2<=M and total==val(191,'R2C8')==val(692,'R9C8'),'group total')
    require(sum(p['gross_revenue'] for p in parents)+val(191,'R2C7')==total,'group bridge')
    def add(j,entity,part,tid,keys,note,*,triples=None,pre=False,assigned=True):
        refs=[];gross=net=raw=None
        if triples:
            pairs=[verify_pair(tid,*tr) for tr in triples]
            gross=sum(x for x,y in pairs);net=sum(y for x,y in pairs)
            keys=[k for tr in triples for k in tr]
        else:
            raw=sum(val(tid,k) for k in keys)
            if pre:gross=raw
        for k in keys:
            ref=f'T{tid}:{k}'
            require(ref not in seen,'cell reused '+ref)
            seen.add(ref);refs.append(ref)
        require(not any(x['segment']==parents[j]['segment'] and x['entity']==entity for x in children),'duplicate company')
        children.append(dict(segment=parents[j]['segment'],entity=entity,part=part,scope=entity,
                             external_revenue=net,gross_revenue=gross,unclassified_revenue=None if pre else raw,
                             assigned=int(assigned),group_verified=0,refs=' '.join(refs),note=note))
    # T8 associates business lines with group segments. Company-level eliminations
    # are not interchangeable with parent-level eliminations.
    require('건설부문' in cells[8]['R10C3'] and '커머스' in cells[8]['R6C3'],'mapping changed')
    def cheil(i):return [f'R{r}C2' for r in (i,i+1,i+2)]
    def logistics(i):return [f'R{r}C{i}' for r in (2,3,4)]
    for j in range(3):
        require(val(199,cheil(5+j*7)[2])==val(128,f'R{j+2}C4'),'T128')
    add(0,'CJ제일제당','라이프스타일식품',199,[],'T128과 대조',triples=[cheil(5)])
    for tid,last,col in [(20,5,2),(26,6,4),(32,5,2)]:
        require(val(tid,f'R{last}C{col}')==sum(val(tid,f'R{r}C{col}') for r in range(2 if tid==20 else 3,last)),'company total')
    add(0,'CJ프레시웨이','회사 합계',20,['R5C2'],'T22 품목별 중복 제외')
    add(0,'CJ푸드빌','회사 합계',26,['R6C4'],'외식·프랜차이즈·기타 합계')
    add(1,'CJ제일제당','기술소재·핵심소재',199,[],'두 소재 부문 합산',triples=[cheil(12),cheil(19)])
    add(2,'CJ대한통운','CL·택배·글로벌',213,[],'건설 제외 · T199 물류 중복 위험으로 제외',triples=[logistics(i) for i in (2,3,4)])
    add(2,'CJ올리브영','회사 합계',32,['R5C2'],'회사 연결 기준')
    for i in range(3,7):require(val(34,f'R{i}C8')==val(11,f'R{i}C2'),'ENM YTD')
    add(2,'CJ ENM','커머스',34,['R6C8'],'T11과 대조')
    add(3,'CJ ENM','미디어플랫폼·영화드라마·음악',34,['R3C8','R4C8','R5C8'],'커머스 및 중복 가능 종속기업 제외')
    require('조정' in cells[41]['R9C1'] and sum(val(41,f'R{i}C3') for i in range(3,10))==val(41,'R10C3'),'CGV bridge')
    add(3,'CJ CGV','멀티플렉스·기술특별관',41,[f'R{i}C3' for i in range(3,8)],'IT 제외 · T41 내부조정 전',pre=True)
    add(4,'CJ대한통운','건설',213,[],'T8 시너지·인프라와 기타의 대응 미확정',triples=[logistics(5)],assigned=False)
    add(4,'CJ올리브네트웍스','회사 누적',273,['R10C8'],'CGV IT와 중복 가능 · 기타 귀속 미확정',assigned=False)
    for p in parents:
        subset=[r for r in children if r['segment']==p['segment']]
        p['candidates']=len(subset)
        for field in ('external_revenue','gross_revenue'):
            vals=[r[field] for r in subset if r['assigned'] and r[field] is not None]
            p[field+'_count']=len(vals)
            p[field+'_subtotal']=sum(vals) if vals else None
            p[field+'_delta']=sum(vals)-p[field] if len(vals)==len(subset) else None
            p[field+'_status']=verdict(subset,field,p[field]) if all(r['assigned'] for r in subset) else '귀속 보류'
    # Hankyung is loaded only after all extraction and reconciliation decisions.
    hk=read(w/'fsq.json')[code]['rows']
    for p,alias in zip(parents,['식품 및 식품서비스','생명공학','신유통','엔터테인먼트 및 미디어','시너지 및 인프라'],strict=True):
        p['hk_name']=alias
        value=next((v for n,v,k in hk if n==alias),None)
        p['hk_amount']=value
        p['hk_minus_external']=value-p['external_revenue'] if value is not None else None
        p['hk_minus_gross']=value-p['gross_revenue'] if value is not None else None
    review=[]
    for x in leads:
        j=x['parent']
        norm=lambda s:re.sub(r'\(주\)|\s','',s).replace('씨지브이','CGV')
        matches=[r for r in children if r['segment']==parents[j]['segment'] and norm(x['name']).startswith(norm(r['entity']))]
        hit=matches[0] if len(matches)==1 and x['status']=='합산' else None
        reason='금액 미확보' if not x['refs'] else '중복·귀속 미확정 제외'
        if hit:
            vals=[hit[k] for k in ('external_revenue','gross_revenue','unclassified_revenue')]
            reason='공시 재추출 일치' if x['amount']*M in vals else '범위 수정 · 원래 제안 제외'
        review.append(dict(segment=parents[j]['segment'],proposal=x['name'],decision=reason,
                           original_refs=str(x['refs']),selected_refs=hit['refs'] if hit else ''))
    audit=dict(receipt=original['receipt'],unit='KRW',tables=len(tables),dual_tables=paired,
               review_counts=dict(Counter(x['decision'] for x in review)),
               previous_luna_proposals=len(leads),group_statement=original['statement']['TQA'],
               group_net=total,scope_map='T8',excluded=['T22 duplicates T20','T199 logistics overlaps T213',
               'T273 subsidiaries may overlap group candidates','T41 IT not attributed to media'])
    persist(parents,children,audit,review)
    print(audit)
    for p in parents:print(p['segment'],p['external_revenue_status'],p['gross_revenue_status'])

def persist(parents,children,audit,review):
    tables={'segments':parents,'children':children,'review':review}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
    db=sqlite3.connect(OUT/'cj_q3.sqlite')
    with db:
        for name,rows in tables.items():
            cols=list(rows[0])
            with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=cols);writer.writeheader();writer.writerows(rows)
            schema=','.join(k+(' INTEGER' if any(isinstance(r[k],int) for r in rows) else ' TEXT') for k in cols)
            db.execute(f'CREATE TABLE IF NOT EXISTS {name} ({schema})')
            db.execute(f'DELETE FROM {name}')
            db.executemany(f'INSERT INTO {name} ({",".join(cols)}) VALUES ({",".join("?" for _ in cols)})',[[r[k] for k in cols] for r in rows])
    db.close()
    report(parents,children,audit)

def report(parents,children,audit):
    def fmt(x):
        return '—' if x is None else f'{x//M:,}'
    esc=html.escape
    page=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>CJ | 사업부별 세부 매출 검산</title>
    <style>body{margin:auto;max-width:1180px;background:#f3f6f9;color:#162f45;font:16px/1.6 "Malgun Gothic",sans-serif;padding:3vw}
    header,section{background:white;border-radius:14px;padding:22px;margin-bottom:20px;overflow:auto}
    header{background:#123448;color:white}h1,h2{margin:4px 0 12px}small{color:#546f81}
    table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;white-space:nowrap}
    td,th{padding:10px;text-align:right;border-bottom:1px solid #dfe7eb;font-size:14px}
    th{background:#edf3f6}td:first-child,th:first-child{text-align:left}a{color:#076d68}header a{color:#8cf4d8}
    b{color:#086b67}p{max-width:920px}details{font-size:13px;color:#456}summary{cursor:pointer}code{color:#00645e}</style>
    <header>CJ　001040　 /　2026년 1~9월 누적　 /　단위 백만원
    <h1>사업부별 세부 매출 검산</h1>
    <a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261116001265">CJ 분기보고서 ↗</a>　T번호는 XML 표 순번입니다.</header>
    <section><h2>01　CJ그룹 기준</h2>
    <p>5개 사업부의 외부매출 합계는 연결재무제표보다 145,000원 큽니다. 표시 단위의 반올림 범위에 들어갑니다. 한경은 판정 후 비교에만 사용했습니다.</p>
    <table><tr><th>사업부</th><th>외부매출</th><th>총매출</th><th>내부 차감액</th><th>한경</th><th>한경 − 외부</th><th>한경 − 총액</th></tr>''']
    for j,p in enumerate(parents):
        page.append(f'<tr><td><a href="#s{j}">{esc(p["segment"])}</a></td>'+''.join('<td>'+fmt(p[k])+'</td>' for k in ('external_revenue','gross_revenue','removal','hk_amount','hk_minus_external','hk_minus_gross'))+'</tr>')
    page.append('''<tr><th>CJ 합계</th><th>34,621,217</th><th>41,413,651</th><th>6,792,434</th><th colspan="3">한경 조정 전 행과 비교</th></tr></table>
    <small>기타는 한경 시너지 및 인프라와 잠정 대응합니다. T692의 기타 금액은 T191보다 1백만원 작습니다.</small></section>
    <section><h2>02　하위 회사 기준</h2>
    <p>아래 두 금액은 각 하위 회사가 공시한 범위에서의 순매출과 총매출입니다. CJ그룹 고객 기준으로 확정된 세부 배분은 없습니다. 대시는 미확인입니다. 구분이 어려운 금액은 미분류에만 두었습니다.</p>
    <p>회사별 내부거래 제거 범위가 달라 두 기준을 섞어 더하지 않습니다. 모든 후보의 해당 금액이 있을 때만 후보 합계와 상위 금액의 차이를 표시합니다.</p></section>''')
    for j,p in enumerate(parents):
        page.append(f'<section id="s{j}"><h2>{esc(p["segment"])}</h2>')
        for k,label in [('external_revenue','외부'),('gross_revenue','총매출')]:
            d=p[k+'_delta']
            page.append(f'<b>{label} {fmt(p[k])}</b>　{p[k+"_status"]}　({p[k+"_count"]}/{p["candidates"]}건) '+('　후보 합계 − 기준 '+fmt(d) if d is not None else '')+'<br>')
        page.append('<table><tr><th>회사 · 귀속 범위</th><th>회사 기준 순매출</th><th>회사 기준 총매출</th><th>미분류</th><th>원문 표</th></tr>')
        for r in children:
            if r['segment']!=p['segment']:continue
            page.append('<tr><td>'+esc(r['entity']+' · '+r['part'])+'<br><small>'+esc(r['note'])+'</small></td>'+''.join('<td>'+fmt(r[k])+'</td>' for k in ('external_revenue','gross_revenue','unclassified_revenue'))+'<td><details><summary>'+r['refs'].split(':')[0]+'</summary>'+r['refs'].replace(' ','<br>')+'</details></td></tr>')
        page.append('</table><small>상위 근거　'+p['refs']+'</small></section>')
    (OUT/'index.html').write_text(''.join(page)+'</html>',encoding='utf8')
    with zipfile.ZipFile(OUT/'CJ_dual.zip','w',zipfile.ZIP_DEFLATED) as z:
        for path in ['index.html','segments.csv','children.csv','review.csv','audit.json','cj_q3.sqlite']:
            z.write(OUT/path,path)

if __name__=='__main__':run()
