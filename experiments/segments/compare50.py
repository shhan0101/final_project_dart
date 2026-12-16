from business20 import *
from openpyxl import load_workbook
from decimal import Decimal
from zipfile import ZipFile,ZIP_DEFLATED
p=Path('results/theme_random50')
cs=read(p/'sample.json')['codes']
dart=read(p/'business_dart.json')
save(p/'business_dart.json',dart)
hk=read(W/'fsq.json')
def refdata(c):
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
            if prev:prev[1]+=v;prev[2]+=' · '+src;continue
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
assert [judge(a,10000)[0] for a in [9901,10099,9900,10100,None]]==['PASS','PASS','검토','검토','자료 부족']
assert judge(0,0)[0]=='자료 부족'
data=[];export=[]
for c in cs:
    scope,l,la,msg=dart[c];r,ra,hm,remark=refdata(c)
    if not r:remark=remark or '한경에 사업부별 매출 행이 없습니다.'
    pairs=align(l,r)
    if c=='013870':msg='한경은 Engine·GreenEnergy·Bearing Parts를 한 항목으로 묶었습니다.'
    if c=='010060':msg='공시의 에너지솔루션이 한경에서는 독립 항목으로 표시되지 않습니다.'
    if c=='058850':msg='양쪽의 사업 분류가 다릅니다. 이름과 금액이 대응하지 않는 행은 따로 표시했습니다.'
    if c=='001040':msg+=' 한경의 신유통과 시너지 및 인프라는 금액이 비슷한 비교 후보입니다.'
    def total(x):return sum(a[1] for a in x) if x and all(a[1]!=None for a in x) else None
    a,b=total(l+la),total(r+ra)
    flag,rate=judge(a,b)
    data.append(dict(name=U[c]['name'],c=c,url=('https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+U[c]['q3'] if U[c].get('q3') else read(p/(c+'_context.json'))['source']),scope=scope,hm=hm,pairs=pairs,la=la,ra=ra,n=len(l),m=len(r),a=a,b=b,note=msg+' '+remark,flag=flag,rate=rate))
    for u,v,label in pairs+[[x,None,'조정'] for x in la]+[[None,x,'조정'] for x in ra]:
        export.append([U[c]['name'],c,scope,*(u or ['']*3),*(v or ['']*3),label,flag,rate])
    print(c,flag,len(l),len(r),a,b)
assert all(not geo(x[0]) for o in data for pair in o['pairs'] for x in pair[:2] if x)
with open(p/'business_compare.csv','w',encoding='utf-8-sig',newline='') as fp:
    w=csv.writer(fp);w.writerow('회사 코드 공시기준 공시사업부 공시원 공시근거 한경사업부 한경원 한경근거 비교방식 합계판정 합계절대오차율퍼센트'.split());w.writerows(export)
save(p/'business_compare.json',data)
