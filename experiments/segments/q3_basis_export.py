"""2026 Q3. Keep original rows and paired external schedules distinct."""
import csv,re,sys
from collections import Counter
from pathlib import Path
from code765 import root,read
from sales_paths import flat,ADJ,grid
from external_q3 import metric,pos,SCALES,country

def classify(a,b):
    rows=a['rows']
    st=a['statement']
    target=st.get('TQA')
    delta=sum(r['krw'] for r in rows)-target if target else None
    names=[flat(r['name']) for r in rows]
    if st['scope']!='연결':return '별도','연결 기준 아님'
    if not b or any(r.get('table',a['table'])!=a['table'] for r in rows):
        return '보류','표 구조 미확보 또는 복수표'
    g=grid(b)
    details=[]
    for r,n in zip(rows,names):
        k=r['value']
        i,j=pos(k)
        meta=b['spans'].get(k,{})
        ct=meta.get('ACONTEXT','')
        if ct and (not ct.startswith('CFY2026dTQA') or 'SeparateMember' in ct):
            return '보류','기간 또는 범위 확인 필요'
        labels=[g.val(p) for p in g.head(i,j)]+[g.val(g.at(i,x)) for x in range(1,j)]
        labels=[s for s in labels if s and len(s)<52]
        tag=meta.get('ACODE','')
        ext=any(metric(s)=='external' for s in labels) or re.search('ExternalRevenue|ExternalSales|RevenueFromExternalCustomers|ContractsWithExternalCustomers',tag)
        inter=any(metric(s)=='internal' for s in labels) or re.search('IntersegmentRevenue|IntersegmentSales',tag)
        details.append((bool(ext),bool(inter),tag,labels))
    if any(ADJ.match(n) or re.search('거래제거|연결조정|내부거래',n) for n in names):
        return '조정 포함','조정·제거 또는 미배분 행을 포함한 합계'
    if any(x[1] for x in details):return '보류','내부거래 축 확인 필요'
    if not target or not a.get('unit') or abs(delta)*2>len(rows)*SCALES[a['unit']] or abs(delta)*1000>abs(target):
        return '보류','전사 누적 검산 불충분'
    if len({r['value'] for r in rows})!=len(rows) or any(country.fullmatch(n) or re.fullmatch('전체|전사|합계|매출액|영업수익|총계|계',n) for n in names):
        return '보류','중복 셀·지역·합계 확인 필요'
    if any(re.search(r'^기타외국|^대한민국|^해외지역|^기타국가|^외국\Z',n) for n in names) or any(re.search('지역별정보|지역별매출|국가별매출|지리적정보',flat(v)) for v in b['cells'].values()):return '보류','지역별 표'
    if all(x[0] for x in details):return '외부 명시','선택 셀 외부매출 축 또는 XBRL 외부 태그'
    text=' '.join(flat(v) for v in b['cells'].values() if len(v)<85)
    context=flat(b.get('section','')+b.get('pre','')[-110:])
    if re.search('내부거래|내부매출|부문간|연결조정|조정및제거|상계|중단영업|총매출|미배분|지분법|거래제거|매출차감|매출할인',text+' '+context) or any(r['krw']<0 for r in rows):
        return '보류','총액·조정·차감 등 별도 검토'
    if re.search('별도기준|별도재무|개별기준|지역별|국가별|주요고객',context):
        return '보류','표 범위 확인 필요'
    if not re.search('매출|수익|영업부문|주요제품',text+' '+context):return '보류','수익 표제 부족'
    evidence='고객계약수익' if all('RevenueFromContractsWithCustomers' in x[2] for x in details) else '연결 문구' if '연결' in context else '일반 매출표'
    return '외부 추정',evidence+' · 조정 단서 미탐지 · 연결 누적액 대조'

def export(w):
    dest=Path('results/Q3_sales_tables')
    dest.mkdir(parents=True,exist_ok=True)
    paired=read(w/'sales_pair/revenue_pairs.json')
    summary=[]; items=[]
    for c in read(w/'universe.json'):
        a=read(w/'output'/(c+'.json'))
        rows=a['rows']
        if c in paired:
            p=paired[c]
            status='외부 검산' if a['statement']['scope']=='연결' else '별도'
            reason=p['method']
            tid=p['table']
            values=[(r['name'],r['amount'],r['gross_won'],','.join(v[0] for v in (r['direct'],r['gross'],r['internal']) if v)) for r in p['parts']]
        else:
            tid=a.get('table','')
            f=w/'external/grids'/(c+'.json')
            b=read(f).get(tid) if rows and f.exists() else None
            source=w/'path_sources'/(c+'.json')
            if rows and not b and source.exists():b=read(source).get(tid)
            status,reason=classify(a,b) if rows else ('미추출','기존 구성행 없음')
            values=[(r['name'],r['krw'],None,r.get('table',tid)+':'+r['value']) for r in rows]
        head=[c,a['company'],status,reason,tid,'부문표 재탐색' if c in paired else a.get('scope','미분류')]
        link='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+a['receipt'] if a.get('receipt') else ''
        target=a.get('statement',{}).get('TQA')
        total=sum(r[1] for r in values) if values else None
        summary.append(head+[len(values),total,target,total-target if total is not None and target else None,link])
        for n,v,g,k in values:
            items.append(head+[n,v,v if status in ('외부 명시','외부 검산') else None,v if status=='외부 추정' else None,g,k,link])
    for name,columns,output in [('basis_company','행수 합산원 공시누적원 차이원 공시',summary),('basis_rows','원문항목 선택금액원 외부검산원 외부추정원 총매출원 근거셀 공시',items)]:
        with (dest/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(('코드 기업 판정 근거 표 구성구분 '+columns).split())
            writer.writerows(output)
    print(Counter(r[2] for r in summary))

if __name__=='__main__':export(root/sys.argv[1])
