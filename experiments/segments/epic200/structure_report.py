from structure import DEST,sec,json,Counter
a=json.loads((DEST/'index.json').read_text(encoding='utf8'))
def has(r,k):
    return any(sec(t)==k for t in r['sections'])
def money(r,k):
    return [x for x in r['business'] if x['section']==k and x['sales']]
def find(r,wide):
    return [x for x in r['facts'] if x['concept']=='ifrs-full_Revenue' or (wide and x['concept']=='ifrs-full_RevenueFromContractsWithCustomers')]
def axis(f):
    return (any(x['seg'] for x in f),any(x['product'] for x in f))
def nums(xs):
    return ', '.join('T'+str(i) for i in sorted(set(x['table'] for x in xs))) or '—'
assert len(a)==200 and all(0<r['bounds'][0]<r['bounds'][1]<r['bounds'][2]<r['bounds'][3] for r in a)
cnt=Counter((has(r,'제품'),has(r,'영업')) for r in a)
lines=['# 코스피 200 공시 구조 조사 · 2026년 3분기','',
'저장된 원문 200건의 SHA-256과 접수번호를 대조했다. [전체 인덱스](index.json)에 목차, 표 번호, 본문 발췌, 병합 숫자, 태그 문맥을 보관했다. T 번호는 원본에서 <TABLE 뒤 공백이 있는 시작 태그를 센 순번이다. 아래 숫자는 탐색 단서가 있는 기업 수이며 매출 추출 성공률은 아니다.','',
'## 본문에서 찾을 수 있는 단서','',
f"제조·서비스 목차만 {cnt[True,False]}개사, 금융 목차만 {cnt[False,True]}개사, 양쪽 모두 {cnt[True,True]}개사다. 혼합형은 "+', '.join(r['name'] for r in a if has(r,'제품') and has(r,'영업'))+'다.',
'','|소제목|목차 존재|매출표 후보|후보에 부문·제품 관련 표현 모두 존재|','|---|---:|---:|---:|']
for k in ('개요','제품','매출','영업'):
    lines.append(f"|{k}|{sum(has(r,k) for r in a)}|{sum(bool(money(r,k)) for r in a)}|{sum(any(x['segments'] and x['products'] for x in money(r,k)) for r in a)}|")
lines+=['','금액 단위, 매출 표현 또는 내수·수출 품목 구조와 숫자가 있는 표를 찾았다. 전기, 별도, 지역별 표도 걸릴 수 있다. 표 제목이 앞 문단과 멀면 누락될 수 있다.',
f"제품 절 후보의 첫 210자에 품목과 상표가 함께 나오는 곳은 {sum(any(all(w in x['excerpt'].replace(' ','') for w in ('품목','상표')) for x in money(r,'제품')) for r in a)}개사다. 세부 제품명을 찾기 좋은 출발점이다.",
f"제품 절 후보에 두 행 이상에 걸친 쉼표 포함 숫자가 있는 곳은 {sum(any(x['merged_numbers'] for x in money(r,'제품')) for r in a)}개사다. 병합된 금액을 각 행에 복제해서 더하면 안 된다.",
'','## 연결 주석의 당기 누적 숫자 태그','',
'CFY2026dTQA와 ConsolidatedMember 조건을 걸고 SegmentsAxis 및 ProductsAndServicesAxis를 확인했다. 두 축은 공시 분류 차원이며 자동으로 상하위 관계를 뜻하지 않는다.','',
'|검색 계정|부문축만|제품·용역축만|두 축 모두|둘 다 미검출|같은 금액에 두 축 동시 지정¹|','|---|---:|---:|---:|---:|---:|']
for wide in (False,True):
    cnt=Counter(axis(find(r,wide)) for r in a)
    both=sum(any(x['seg'] and x['product'] for x in find(r,wide)) for r in a)
    lines.append(f"|{'고객계약수익까지 포함' if wide else '매출액'}|{cnt[True,False]}|{cnt[False,True]}|{cnt[True,True]}|{cnt[False,False]}|{both}|")
lines+=['','¹ 두 축 모두의 부분집합이다. 사용 계정은 ifrs-full_Revenue와 ifrs-full_RevenueFromContractsWithCustomers다. 두 계정은 금액을 합산하지 않는다. 보험수익, 이자수익, 회사 확장 태그 등은 이 집계에서 제외했다.',
f"두 축이 모두 미검출이어도 본문 제품·매출 절에서 후보가 발견된 회사는 {sum(not find(r,True) and bool(money(r,'제품')+money(r,'매출')) for r in a)}개사다.",
'','## 원문에서 확인한 예시','',
'- 농심 T11은 라면에 신라면·안성탕면 등을 기재한다. 2,417,306백만원은 라면 매출이다. T43 내수 2,210,553과 수출 206,753을 더해 확인할 수 있다.',
'- 카카오 T211은 법인별이다. T35의 플랫폼 3,618,269백만원이 두 행을 차지한다. T44는 플랫폼과 콘텐츠 합계를 확인하는 표다.',
'- 삼성전자 T576과 T583은 부문과 주요 제품의 서로 다른 표다. T35에서 제품 매출에 내부거래가 포함된다고 명시한다.',
'- SK하이닉스 T447에서는 부문축에 DRAM과 NAND Flash가 들어간다. 축 이름만으로 깊이를 고정할 수 없다.',
'- 하이브 T321은 음악·플랫폼 등과 재화·용역의 교차표다. T13 음반·음원과 공연 분류까지 같은 계층으로 단정하지 않는다.',
'- 대한유화 T39에는 매출액이라는 열 이름 없이 사업장·품목과 내수·수출·합계가 나온다. 단위는 바로 앞 T38에 있다.',
'','## 기업별 원문 위치','',
'각 회사명을 열면 XML 원문으로 이동한다. 빈칸 기호는 해당 조건으로 찾지 못했다는 뜻이다.','',
'|회사|제품 절|매출 절|금융 영업 절|부문축|제품·용역축|두 축 동시|연결 주석 제목|','|---|---|---|---|---|---|---|---|']
for r in a:
    n=r['receipt']; f=find(r,True)
    cols=[f"[{r['name']}](../../../../../../data/legacy_input/{n}/{n}.xml)"]+[nums(money(r,k)) for k in ('제품','매출','영업')]+[nums([x for x in f if x['seg']]),nums([x for x in f if x['product']]),nums([x for x in f if x['seg'] and x['product']]),', '.join(dict.fromkeys(x['title'] for x in f)) or '—']
    assert (DEST/f'../../../../../../data/legacy_input/{n}/{n}.xml').is_file()
    lines.append('|'+'|'.join(cols)+'|')
(DEST/'report.md').write_text('\n'.join(lines),encoding='utf8')
print('\n'.join(lines[9:16]+lines[21:27]))
