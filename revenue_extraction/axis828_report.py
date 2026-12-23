"""Summarize the frozen local filing scan without network or model calls."""
from pipeline_paths import PROJECT_ROOT, RESULTS
import csv, json, hashlib, re
from collections import Counter, defaultdict
from pathlib import Path

OUT=(RESULTS / 'q3_828_axis_audit')
DOC=PROJECT_ROOT / 'docs/archive/experiment_828'
SEG='SegmentsAxis'
PROD='ProductsAndServicesAxis'
SC='SegmentConsolidationItemsAxis'
CON='ConsolidatedAndSeparateFinancialStatementsAxis'
AXES={SEG:'사업부',PROD:'제품'}
SCALE={'원':1,'천원':1000,'백만원':10**6,'억원':10**8}
CODES={'ifrs-full_Revenue','ifrs-full_RevenueFromContractsWithCustomers'}
ADJ={'MaterialReconcilingItemsMember','EliminationOfIntersegmentAmountsMember','UnallocatedAmountsMember'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def tags(d):
    st=d.get('st',{})
    scope='ConsolidatedMember' if st.get('scope')=='연결' else 'SeparateMember'
    facts=[]
    for table,cell,unit,dec,neg,code,ctx,value in d['facts']:
        if code not in CODES:continue
        if not ctx.startswith('CFY2026dTQA_ifrs-full_'+CON+'_ifrs-full_'+scope+'_'):continue
        pairs=re.findall(r'_(?:ifrs-full|dart|entity\d+)_([A-Za-z0-9]+Axis)_(?:ifrs-full|dart|entity\d+)_([^_]+)',ctx)
        dims={a:b for a,b in pairs if a!=CON}
        if not set(dims)&{SEG,PROD,SC}:continue
        if unit not in SCALE or not re.fullmatch(r'-?[0-9,]+|\([0-9,]+\)',value):continue
        num=int(value.replace(',','').replace('(','-').replace(')',''))*SCALE[unit]
        facts.append(dict(table=table,cell=cell,scale=SCALE[unit],code=code,ctx=ctx,dims=dims,won=num))
    return facts

def audit(d,axis,fs):
    target=d.get('st',{}).get('TQA')
    hits=[f for f in fs if axis in f['dims'] and f['won']>0 and f['dims'].get(SC) not in ADJ]
    groups=defaultdict(list)
    for f in fs:
        dims=f['dims']
        if not set(dims)<={axis,SC}:continue
        if axis not in dims:continue
        if dims.get(SC) in ADJ:continue
        groups[f['table'],f['code'],SC in dims].append(f)
    checks=[]
    if target and target>0:
        for (table,code,has_sc),rows in groups.items():
            if sum(r['won']>0 for r in rows)<2:continue
            if has_sc and any(r['dims'][SC]!='OperatingSegmentsMember' for r in rows):continue
            if len({r['dims'][axis] for r in rows})!=len(rows):continue
            adjustments=[f for f in fs if has_sc and f['table']==table and f['code']==code
                and set(f['dims'])=={SC} and f['dims'][SC] in ADJ]
            if len({r['ctx'] for r in adjustments})!=len(adjustments):continue
            used=rows+adjustments
            if len({r['scale'] for r in used})>1:continue
            total=sum(f['won'] for f in used)
            diff=total-target
            checks.append(dict(table=table,code=code,total=total,diff=diff,
                exact=abs(diff)*2<=sum(f['scale'] for f in used),ok=abs(diff)*100<target,
                cells=[(f['cell'],f['won']) for f in used]))
    if not hits:status='미검출'
    elif not target or target<=0:status='전사액 미확보'
    elif not checks:status='검산 묶음 없음'
    elif any(g['ok'] for g in checks):status='통과'
    else:status='검토'
    return dict(status=status,hits=len(hits),checks=checks,exact=any(g['exact'] for g in checks),
        mixed=any(g['ok'] for g in checks) and any(not g['ok'] for g in checks),
        refs=[f["table"]+':'+f["cell"] for f in hits])

def fallback(d):
    target=d.get('st',{}).get('TQA')
    valid=[]
    for o in d['options']:
        h=o['header'];pre=o['before'];rows=o['rows']
        if o['unit'] not in SCALE or not target or target<=0:continue
        if abs(sum(r['krw'] for r in rows)-target)*2>len(rows)*SCALE[o['unit']]:continue
        if len({(r.get('table',o['table']),r['value']) for r in rows})!=len(rows):continue
        if any(a or b for a,b,_ in o['metadata']):continue
        if re.search('지역별|판매경로별|주요고객|수익인식시점|고객별|국가별|지리적|매출유형별매출실적',pre[-38:]+h[:60]):continue
        if d['st']['scope']=='연결' and re.search('별도기준|별도재무제표|개별기준',pre[-65:]+h[:60]):continue
        labels={re.sub(r'\s','',r['name']) for r in rows if r['krw']>0}
        labels={l for l in labels if not re.search('합계|소계|조정|제거|^기타$|^내수$|^수출$|^국내$|^해외$|^제품$|^상품$|^제ㆍ상품$|^제품매출|^상품매출|^용역매출|^매출액$|고객과의계약|^보고부문$|기타매출',l)}
        if len(labels)<2:continue
        if any(re.search('내사업|국내부문|해외부문|^(?:한국|중국|미국|아시아|유럽|베트남|일본)(?:사업|부문|지역)',l) for l in labels):continue
        if o['scope']=='사업부' and (re.search('사업부|영업부문|보고부문|^부문|사업구분',h) or sum('부문' in l or '사업' in l for l in labels)>=2):
            axis=SEG
        elif o['scope']=='품목·수익유형' and len({re.sub(r'\s','',r['name']) for r,m in zip(rows,o['metadata'])
             if re.sub(r'\s','',r['name']) in labels and re.search('품목|제품명|주요제품|제품군|주요상품',m[2])})>=2:
            axis=PROD
        else:continue
        valid.append((axis,o))
    return valid

def compute(d):
    fs=tags(d)
    result={a:audit(d,a,fs) for a in AXES}
    extra=fallback(d)
    return dict(code=d['code'],name=d['name'],receipt=d['receipt'],st=d.get('st',{}),
        state='본문 없음' if not d['receipt'] else '해시 불일치' if d.get('status') else '확인',
        sha=d.get('sha',''),axes=result,seen=d.get('axis_seen',{}),
        both=any(f['won']>0 and {SEG,PROD}<=f['dims'].keys() for f in fs),
        xml={a:[o for axis,o in extra if axis==a] for a in AXES})

def run():
    src=OUT/'evidence.jsonl'
    assert digest(src)==json.loads((OUT/'manifest.json').read_text())[src.name]
    rows=[json.loads(l) for l in src.read_text(encoding='utf8').splitlines()]
    assert len(rows)==len({r['code'] for r in rows})==828
    assert not any(r['warnings'] for r in rows)
    data=[compute(r) for r in rows]
    (OUT/'checks.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    return data

if __name__=='__main__':
    data=run()
    for a in AXES:
        print(a,Counter(r['axes'][a]['status'] for r in data if r['state']=='확인'),sum(r['axes'][a]['exact'] for r in data),sum(r['axes'][a]['mixed'] for r in data))
        print('xml',sum(bool(r['xml'][a]) for r in data),sum(bool(r['xml'][a]) and not r['axes'][a]['hits'] for r in data))

def publish(data):
    good=[d for d in data if d['state']=='확인']
    def n(test):return sum(bool(test(d)) for d in good)
    def pct(count,total):return f'{count/total:.1%}' if total else '—'
    def rate(k,m):return f'{k}/{m} ({pct(k,m)})'
    def hit(d,a):return d['axes'][a]['hits']>0
    def ok(d,a):return d['axes'][a]['status']=='통과'
    def noaxis(d,a):return not d['seen'][a] and d['xml'][a]
    def extra(d,a):return not hit(d,a) and d['xml'][a]
    def anyhit(d):return any(hit(d,a) for a in AXES)
    def anyxml(d):return any(d['xml'].values())
    def untagged(d):return not any(d['seen'].values())
    def either(d,fn):return any(fn(d,a) for a in AXES)
    def clean(x):return str(x).replace('|','／').replace('\n',' ')
    def fmt(d,a):
        r=d['axes'][a]
        if d['state']!='확인':return '—'
        if r['mixed']:return '혼재'
        if r['status']=='미검출':return '축만' if d['seen'][a] else '축 없음'
        return r['status']
    appendix=['# 828개사별 공시 점검표','',
        '[집계와 판정 방법](./dart-828-coverage.md) · 회사명은 DART 원문 링크다. 표 번호 T와 셀 R행C열은 해당 XML 기준이다.',
        '', '‘축만’은 해당 축은 있으나 이번 조건의 매출 금액이 없다는 뜻이다. ‘혼재’는 통과와 불일치가 함께 발견된 경우다. 태그 칸의 주소는 검산한 표 한 개의 첫 금액 셀 또는 첫 검출 셀이다. XML 칸은 일반 표 후보 한 개의 첫 양수 셀이다. XML 후보는 태그와 중복될 수 있다.','',
        '|코드|회사|원문·범위|사업부 태그|제품 태그|일반 XML 사업부|일반 XML 제품|',
        '|---|---|---|---|---|---|---|']
    for d in data:
        name=clean(d['name'])
        if d['receipt']:name=f"[{name}](https://dart.fss.or.kr/dsaf001/main.do?rcpNo={d['receipt']})"
        values=[d['code'],name,d['st'].get('scope',d['state'])]
        for a in AXES:
            v=d['axes'][a]
            ref=next(iter(v['refs']),'')
            group=next((g for g in v['checks'] if g['ok']),next(iter(v['checks']),None))
            if group:ref=group['table']+':'+group['cells'][0][0]
            values.append(fmt(d,a)+(' '+ref if ref else ''))
        for a in AXES:
            options=d['xml'][a]
            if not options:values.append('—');continue
            row=next(r for r in options[0]['rows'] if r['krw']>0)
            values.append(row.get('table',options[0]['table'])+':'+row['value'])
        appendix.append('| '+' | '.join(values)+' |')
    (DOC/'dart-828-companies.md').write_text('\n'.join(appendix)+'\n',encoding='utf8')
    counts=Counter(d['state'] for d in data)
    N=len(data)
    M=len(good)
    tested=n(lambda d:any(v['checks'] for v in d['axes'].values()))
    passed=n(lambda d:either(d,ok))
    absents=n(untagged)
    hidden=n(lambda d:untagged(d) and anyxml(d))
    found=n(anyhit)
    nohit=n(lambda d:not anyhit(d))
    notag=n(lambda d:anyxml(d) and not anyhit(d))
    hiddenaxis=n(lambda d:either(d,noaxis))
    more=n(lambda d:either(d,extra))
    confirm=n(lambda d:ok(d,SEG) and noaxis(d,PROD))
    table=[]
    for a,label in AXES.items():
        h=n(lambda d:hit(d,a))
        t=n(lambda d:d['axes'][a]['checks'])
        k=n(lambda d:ok(d,a))
        table.append(f'| {label} | {n(lambda d:d["seen"][a])} | {h} | {pct(h,N)} | {pct(h,M)} | {t} | {rate(k,t)} |')
    def two(fn):
        return ' | '.join(str(n(lambda d:fn(d,a))) for a in AXES)
    def state_counts(status):
        return two(lambda d,a:d['axes'][a]['status']==status)
    def chart(k):return '█'*round(30*k/N)+'░'*(30-round(30*k/N))
    a1=n(lambda d:hit(d,SEG))
    a2=n(lambda d:hit(d,PROD))
    assert found==a1+a2-n(lambda d:all(hit(d,a) for a in AXES))
    assert passed<=tested<=found<=M<=N
    q=[d for d in data if d['state']=='해시 불일치']
    report=f"""# 코스피 828개사에서 사업부·제품 매출을 어디까지 읽을 수 있나

**2026년 1~9월 누적 · 2026-12-17 점검 · 로컬 DART 본문 XML · Python 규칙만 사용**

[828개사별 판정과 셀 위치](./dart-828-companies.md) · [추출 코드](../../../experiments/segments/axis828_extract.py) · [검산·집계 코드](../../../revenue_extraction/axis828_report.py)

**사업부와 제품을 따로 확인해야 한다.** 사업부 태그의 합계가 통과한 기업 중에도 {confirm}개사는 제품 축이 본문에 없었지만 일반 표에서 제품·서비스별 매출 후보가 나왔다. 사업부 검산이 끝나자마자 탐색을 중단하면 이 정보를 놓친다.

## 요청한 네 가지 결과

| 지표 | 기업 수와 비율 | 읽는 방법 |
|---|---:|---|
| ① 사업부 태그 매출 확보 | **{rate(a1,N)}** | 같은 기간·범위의 양수 매출 셀이 1개 이상 |
| ② 제품·서비스 태그 매출 확보 | **{rate(a2,N)}** | 개별 모델명이나 산업 테마까지 확인됐다는 뜻은 아님 |
| ③ 태그 합계 검산 통과 | **{rate(passed,tested)}** | 사업부 또는 제품 중 한 축 이상 검산 가능한 기업 기준. 전체에서는 {rate(passed,N)} |
| ④ 두 축이 모두 없지만 일반 표에서 구성 행 발견 | **{rate(hidden,N)}** | 두 축이 모두 없는 {absents}개사 중 {rate(hidden,absents)}. 전사액과 맞는 표 후보 기준 |

```text
전체 {N}개사 기준                         기업 수
사업부 태그  {chart(a1)}  {a1}
제품군 태그  {chart(a2)}  {a2}
합계 통과    {chart(passed)}  {passed}
두 축 없이
일반 표 확보 {chart(hidden)}  {hidden}
```

각 지표는 서로 겹친다. ③의 {pct(passed,tested)}는 검산 대상 안에서의 산술 일치율이다. 사업부명·제품명·산업 분류의 정확도를 측정하지 않았다.

### 어떤 기업이 분모에 들어갔나

- `results/kospi_members.csv`의 고유 종목코드 {N}개를 기준으로 `xml_index.csv`에서 2026.09 분기 본문 중 존재하는 파일의 최대 접수번호를 선택했다. 로컬 본문은 {N-counts['본문 없음']}개사에서 확인했다. 나머지 {counts['본문 없음']}개사는 본문 미확보로 표시했다. 미공시 여부는 판단하지 않았다.
- 본문 SHA-256이 색인과 일치한 **{M}개사**를 분석했다. 연결 {n(lambda d:d['st'].get('scope')=='연결')}개사, 별도 {n(lambda d:d['st'].get('scope')=='별도')}개사다. 이 중 전사 누적액을 얻은 기업은 {n(lambda d:d['st'].get('TQA',0)>0)}개사다.
- 색인 해시 불일치 {len(q)}개사({', '.join(d['name'] for d in q) or '없음'})는 검증 대상에서 분리했다. 원본은 변경하지 않았다. 미확보·불일치는 828개사 전체 대비 확보율의 분모에는 포함하되 태그 미검출이나 검산 실패로 분류하지 않았다.
- 전사액과 태그를 같은 공시에서 구했다. 별도 XBRL ZIP의 보유율은 측정하지 않았다. 아래 ‘축 없음’은 **본문 XML의 ACONTEXT에서 지정된 축 이름을 찾지 못했다**는 뜻이다.

## ①·② 축이 존재하는 경우와 매출을 읽은 경우

| 구분 | 축 문자열 있음 | 매출 확보 | 828개사 대비 | 검증한 {M}개사 대비 | 검산 가능 | 검산 통과 |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(table)}

사업부만 {n(lambda d:hit(d,SEG) and not hit(d,PROD))}개사, 제품만 {n(lambda d:hit(d,PROD) and not hit(d,SEG))}개사, 둘 다 {n(lambda d:hit(d,SEG) and hit(d,PROD))}개사, 둘 다 매출 미검출 {nohit}개사다. 같은 매출 셀에 두 축이 같이 붙은 기업은 {n(lambda d:d['both'])}개사였다. 별개 표에 매출이 있어도 어느 제품이 어느 사업부 소속인지 자동 확정하지 않았다.

**검출 규칙.** 모든 기간의 `ACONTEXT`에서 `SegmentsAxis`와 `ProductsAndServicesAxis` 존재를 먼저 확인했다. 매출 확보는 당기 누적 `CFY2026dTQA`, 손익계산서와 같은 연결·별도 범위, 표시 단위 확인, 표준 계정 `ifrs-full_Revenue` 또는 `ifrs-full_RevenueFromContractsWithCustomers`의 양수 셀을 요구했다. 제거·조정 전용 항목은 제외했다. 고객계약수익은 전사 매출의 일부일 수 있다. 회사별 확장 계정, 별도 명칭의 축, 일부 금융·보험업 계정 등은 이 규칙에서 빠질 수 있다.

## ③ 합계가 맞는지 어떻게 검산했나

| 축별 판정 | 사업부 | 제품·서비스 |
|---|---:|---:|
| 매출 태그 미검출 | {state_counts('미검출')} |
| 매출은 있으나 전사 기준액 미확보 | {state_counts('전사액 미확보')} |
| 전사액은 있으나 검산 가능한 구성 묶음 없음 | {state_counts('검산 묶음 없음')} |
| 검산했으나 통과 묶음 없음 | {state_counts('검토')} |
| 하나 이상 통과 | {state_counts('통과')} |
| ↳ 통과 중 다른 묶음은 불일치 | {two(lambda d,a:d['axes'][a]['mixed'])} |
| ↳ 통과 중 표시 단위 반올림 범위도 충족 | {two(lambda d,a:d['axes'][a]['exact'])} |

1. 전사 기준은 `period_gate.statement`와 `q3_detail.supplement`로 읽은 누적 매출이다. 표 번호·계정·축이 같은 집합에서 양수 항목이 두 개 이상인 경우만 계산했다. 동일 멤버 중복, 다른 차원이 섞인 교차표, 단위 혼용은 검산에서 제외했다.
2. 영업부문과 조정 축이 함께 표시된 경우 같은 표·계정의 명시적 제거·조정·미배분 금액을 표시 부호대로 한 번 반영했다. 임의로 숫자 조합이나 부호를 바꿔 맞추지 않았다.
3. 절대 차이를 전사액으로 나눈 값이 **1% 미만**인 집합이 하나라도 있으면 해당 축 통과다. 더 엄격한 반올림 기준은 ‘차이 ≤ 셀 수 × 표시 단위 ÷ 2’다. 여러 표의 통과·실패가 섞인 경우는 별첨에 ‘혼재’로 표시했다. 이 경우를 해당 축 통과에서 빼면 한 축 이상 통과한 기업은 {n(lambda d:any(ok(d,a) and not d['axes'][a]['mixed'] for a in AXES))}개사다.
4. 두 축 모두 통과한 기업은 {n(lambda d:all(ok(d,a) for a in AXES))}개사다. 태그 금액을 하나라도 확보한 {found}개사 전체에서 한 축 이상 통과한 비율은 {rate(passed,found)}다. 한 축의 검산 통과만으로 다른 축의 완전성을 보장할 수 없다.

## ④ 태그만 보면 놓치는 일반 XML 표

| 검사 조건 | 해당 기업 수 | 일반 표 후보가 있는 기업 |
|---|---:|---:|
| 본문에 사업부 축 없음 | {n(lambda d:not d['seen'][SEG])} | {n(lambda d:noaxis(d,SEG))} |
| 본문에 제품 축 없음 | {n(lambda d:not d['seen'][PROD])} | {n(lambda d:noaxis(d,PROD))} |
| 빠진 축 중 하나 이상을 일반 표에서 보완 | {n(lambda d:not all(d['seen'].values()))} | **{hiddenaxis}** ({pct(hiddenaxis,N)} / 전체) |
| 두 축 모두 없음 | {absents} | **{hidden}** |
| 축 존재와 무관하게 두 축 모두 기준 매출 미검출 | {nohit} | **{notag}** |

축이 있더라도 기간·계정 조건 등으로 해당 축 매출을 못 읽은 경우까지 넓히면 {more}개사에서 한 축 이상 추가 후보가 나왔다. 두 축 모두 매출 미검출인 기업 중 일반 표로 보완되는 {notag}개사를 더하면 매출 태그 또는 일반 표 후보를 한 건 이상 확보한 기업은 **{rate(found+notag,N)}**다. 이는 후보 확보율이며 올바른 분류와 금액을 확정한 비율은 아니다.

**일반 표를 인정한 조건.** 기존 `revenue_rescue.recover`가 만든 후보와 필요시 `q3_detail.detail`의 보완 후보를 검사했다. 선택 금액 셀 전부에 ACODE·ACONTEXT가 없고, 중복 셀 없이 구성 합계가 반올림 범위 안이며 구별되는 유효 양수 이름이 2개 이상이어야 한다. 사업부는 부문 제목이나 사업 이름, 제품은 실제 이름 열 위의 품목·제품명 등 머리글을 요구했다. 지역·고객·판매경로 등은 문구로 걸렀다. 같은 표가 두 관점으로 읽혀도 기업 수는 한 번만 센다. 단일 사업부나 부분 표를 놓칠 수 있고, 품목 열이 여러 제품을 묶을 수도 있다.

### 두 공시에서 확인한 차이

| 사례 | 본문 태그 | 일반 표에서 직접 확인한 내용 |
|---|---|---|
| [하이트진로 T6](../../../data/dart_xml_20261212/main/000080/20261113000784.xml#L297) | 두 축 모두 없음 | C1에 소주·맥주·생수·기타, C5에 매출이 있다. R2~R5 합계 1,841,827,731천원은 손익계산서 1,841,827,730,821원과 179원 차이다. |
| [CJ대한통운 T9](../../../data/dart_xml_20261212/main/000120/20261113001369.xml#L352) | 사업부 합계 통과, 제품 축 없음 | R3의 C1은 택배사업부문, C2는 ‘택배, 이커머스 물류’, C3은 2,929,124백만원이다. 서비스 설명을 보완하지만 택배와 이커머스 각각의 금액을 분리할 수는 없다. |

따라서 ④의 일반 표 후보 수는 제품명이 붙은 사업부 합계를 포함한다. 추가로 독립 분리된 세부 매출 건수와 구분해야 한다.

## 권장 실행 순서

- 사업부와 제품을 독립적으로 조회한다. 우선 두 축에 대해 태그, 매출 금액, 검산 가능한 묶음, 합계 일치 여부를 각각 기록한다.
- 한 축만 확인되거나 태그가 비어 있으면 그 축의 일반 표를 탐색한다. 일반 표와 태그가 같은 매출을 반복하면 합산하지 않는다.
- 불일치·혼재는 차액과 근거 셀을 보존하고 검토한다. 같은 회사의 숫자가 맞아도 품목과 사업부의 연결이 입증되는지 확인한다.

## 실행과 재현

추출과 집계에 LLM 호출 0회, 외부 API 호출 0회. 원문과 종목 목록·색인만 데이터 입력으로 사용했다. 추출 중 네트워크와 기존 결과 폴더의 타 자료 읽기를 차단했다. 한경 자료나 과거 모델 응답을 사용하지 않았다. 기업별 재탐색은 규칙 기반 보완 1회 이내다.

```powershell
Set-Location experiments/segments
.\\.venv\\Scripts\\python.exe -B -X utf8 axis828_extract.py
.\\.venv\\Scripts\\python.exe -B -X utf8 ..\\..\\revenue_extraction\\axis828_report.py
```

로컬 결과는 `experiments/segments/results/q3_828_axis_audit/`에 있다. `manifest.json`은 원본 목록·색인·추출 코드·근거 파일 해시, `evidence.jsonl`은 기업별 공시 해시·태그·표 후보, `checks.json`은 검산한 모든 셀과 차액을 담는다. 같은 경로에서 재실행하면 해당 점검 산출물을 갱신한다.

- 근거 SHA-256 `{digest(OUT/'evidence.jsonl')}`
- 검산 SHA-256 `{digest(OUT/'checks.json')}`
"""
    (DOC/'dart-828-coverage.md').write_text(report,encoding='utf8')

if __name__=='__main__':
    publish(data)
