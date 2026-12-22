"""Read-only evaluation. Validate the snapshot before loading any references."""
import json,re,csv,sys
from pathlib import Path
from decimal import Decimal
from openpyxl import load_workbook
from theme_ledger import read_frozen
from render50 import render


def geo(s):
    return bool(re.fullmatch(r'(국내|해외|한국|외국|내수|수출|국외|미주|유럽|아시아|북미|중국|일본|기타지역|대한민국)(지역|사업|부문|사업부문|매출|매출액)?',''.join(s.split())))


def refdata(c,hk):
    h=hk.get(c,{});result=[];adj=[];mode='';extra=''
    if h.get('reason')=='엑셀 없음':return [],[],'자료 없음','한경 엑셀이 없습니다.'
    if not h.get('path'):return [],[],'9월 미제공','한경 파일에 9월 실적이 없습니다.'
    w=load_workbook(h['path'],read_only=True,data_only=True)
    q=list(w['FS-Q'].iter_rows(max_row=40,values_only=True));w.close()
    assert [v.month for v in q[6][55:58] if v.year==2026]==[3,6,9]
    rr=h['rows']
    if not rr and q[11][1]=='(별도기준)':
        mode='별도'
        rr=[[q[i-1][1],sum(int(Decimal(str(x))*10**6) for x in q[i-1][55:58]),i] for i in range(13,17) if all(x is not None for x in q[i-1][55:58])]
    if any(n in ['백화점','대리점'] for n,v,i in rr):return [],[],'판매경로','한경의 판매경로 구분은 제외했습니다.'
    for n,v,i in rr:
        src='FS-Q · BD'+str(i)+'–BF'+str(i)
        if v==None:extra+=f'한경 {n}은 일부 분기 금액이 비어 있어 누적 비교에서 제외했습니다. '
        if v is not None:
            assert abs(v-sum(round(x*10**6) for x in q[i-1][55:58]))<=2,(c,n)
        if geo(n):continue
        if re.search(r'\s*-\s*(내수|수출)$',n):
            n=n.split('-')[0].strip()
            prev=next((a for a in result if a[0]==n),None)
            if prev:prev[1]=prev[1]+v if prev[1] is not None and v is not None else None;prev[2]+=' · '+src;continue
        (adj if re.search('조정|제거',n) or (v or 0)<0 else result).append([n,v,src])
    return result,adj,mode or ('사업부별' if result else '사업부 없음'),extra
def norm(n):return re.sub('사업부문|서비스|사업|부문|및|등|[ &()]|[*0-9]','',n)
def align(left,right):
    rr=right.copy();pairs=[]
    for l in left:
        r=next((x for x in rr if norm(x[0])==norm(l[0])),None)
        if r:rr.remove(r)
        pairs.append([l,r,'명칭' if r else ''])
    for pair in pairs:
        l,r,_=pair
        if r or l[1]<=0:continue
        near=[x for x in rr if x[1] and abs(l[1]-x[1])<=max(10**6,0.0001*l[1])]
        if len(near)==1:
            pair[1:]=[near[0],'금액 유사'];rr.remove(near[0])
    return pairs+[[None,r,''] for r in rr]
def judge(a,b):
    if a is None or not b:return '자료 부족',None
    gap=abs(a-b)*100
    return ('PASS' if gap<abs(b) else '검토'),gap/abs(b)
def total(rows):
    if rows and all(r[1] is not None for r in rows):
        return sum(r[1] for r in rows)


def evaluate(snapshot):
    snapshot=Path(snapshot)
    frozen=read_frozen(snapshot)
    p=snapshot/'evaluation'
    p.mkdir(exist_ok=True)
    hk=json.loads(Path('results/etf_q3_gate/kospi_q3_52s2igp9/fsq.json').read_text(encoding='utf-8-sig'))
    results=[]
    export=[]
    for company in frozen['companies']:
        c=company['c']
        l,la=company['l'],company['la']
        r,ra,hm,remark=refdata(c,hk)
        if not r:remark=remark or '한경에 사업부별 매출 행이 없습니다.'
        pairs=align(l,r)
        a,b=total(l+la) if l else None,total(r+ra) if r else None
        flag,rate=judge(a,b)
        results.append(dict(c=c,hm=hm,pairs=pairs,ra=ra,n=len(l),m=len(r),a=a,b=b,
                            remark=remark,flag=flag,rate=rate))
        for u,v,label in pairs+[[x,None,'조정'] for x in la]+[[None,x,'조정'] for x in ra]:
            export.append([company['name'],c,company['scope'],*(u or ['']*3),*(v or ['']*3),label,flag,rate])
    with (p/'business_compare.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp)
        w.writerow('회사 코드 공시기준 공시사업부 공시원 공시근거 한경사업부 한경원 한경근거 비교방식 합계판정 합계절대오차율퍼센트'.split())
        w.writerows(export)
    (p/'business_compare.json').write_text(json.dumps(results,ensure_ascii=False),encoding='utf8')
    return render(snapshot)


if __name__=='__main__':
    print(evaluate(sys.argv[1]))
