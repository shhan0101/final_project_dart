"""Recompute only from CJ XML and previously saved pilot results. No new affiliate lookups."""
from cj_cd import source,Table,dest,clean
from decimal import Decimal as D
import csv
folder=dest.parent
out=folder/'tree_multi'
_,tabs=source()
def csvrows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def v(i,r,c):
    b=Table(i,tabs[i-1][0],'','','')
    _=b.grid
    return D(b.cells[f'R{r}C{c}'].replace(',','').replace('(','-').replace(')',''))
prior=csvrows(folder/'dual/affiliate_check.csv')
def company(k):
    x=next(x for x in prior if x['대상']==k)
    g,a,n=[D(x[s])/10**6 for s in ('해당회사총액원','부문간조정원','해당회사순액원')]
    assert g+a==n
    return g,-a,n
old=csvrows(out/'sums.csv')
tags=csvrows(out/'tags.csv')
removed={x['근거키'] for x in tags}
bridge=[]
def line(section,step,amount,target,source):
    diff=amount-target
    bridge.append([section,step,amount,target,diff,format(diff/target,'+.3%'),source])
def group(cols):
    g,d,n=[sum(v(191,r,c) for c in cols) for r in [2,3,4]]
    assert g+d==n
    return g,-d,n
mg,md,mn=group([5])
media=D(old[3]['신규후보합'])
enm=sum(v(34,r,8) for r in (3,4,5))
cgv=sum(v(41,r,3) for r in (3,4,5,7))
assert media==enm+cgv
line('미디어','기존 후보합',media,mn,'T34 미디어 3개 순액 후보 + T41 CGV 조정 전 4행')
assert 'T41:R6C3' not in removed
extra=v(41,6,3)
line('미디어','CGV 기타 판매 복원',media+extra,mn,'T41 R6C3 포함. CGV는 아직 조정 전')
eg,ed,en=company('미디어플랫폼·영화드라마·음악')
cg,cd,cn=company('멀티플렉스·기술특별관')
assert abs(eg-ed-enm)<1 and abs(cg-cgv-extra)<1
line('미디어','하위 회사 순액 합계',en+cn,mn,'기존 대조표 ENM T611, CGV T267. CJ그룹 외부매출로 확정 불가')
line('미디어','하위 회사 총액 합계',eg+cg,mg,'동일 후보를 총액으로 비교')
line('미디어','하위 회사 내부 차감 합계',ed+cd,md,'조정액 절댓값. IT 차감 제외')
assert en+cn-mn==(eg+cg-mg)-(ed+cd-md)
fg,fd,fn=group([2,3])
mixed=v(199,21,2)
food=D(old[0]['신규후보합'])+D(old[1]['신규후보합'])+mixed
line('식품+생명공학','기존 후보합 + 혼합 항목 1회',food,fn,'T199 핵심소재 포함')
extras=v(20,4,2)+v(26,5,4)
assert not {'T20:R4C2','T26:R5C4'} & removed
sub=sum(v(199,r,2) for r in [7,14,21])
assert food+extras==sub+v(20,5,2)+v(26,6,4)
line('식품+생명공학','기타 2개 복원',food+extras,fn,'T20 R4C2, T26 R5C4 포함. 푸드빌 조정 여부 미확정')
line('식품+생명공학','제일제당 3개 부문 총액만',sum(v(199,r,2) for r in [5,12,19]),fg,'부분 비교. 프레시웨이·푸드빌 제외')
line('식품+생명공학','제일제당 3개 부문 내부 차감만',-sum(v(199,r,2) for r in [6,13,20]),fd,'부분 비교. 합산 범위가 서로 다름')
lg,ld,ln=group([4])
log=D(old[2]['신규후보합'])
line('물류','기존 후보합',log,ln,'T213 + T32 + T34')
assert 'T32:R4C2' not in removed
line('물류','기타 전대매출 등 복원',log+v(32,4,2),ln,'T32 R4C2 포함. 상위 귀속 미확정')
with (out/'gap_audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f)
    writer.writerow('범위 비교단계 후보백만원 CJ기준백만원 후보차이백만원 차이율 근거및제약'.split())
    writer.writerows(bridge)
for r in bridge:print(*r[:-1])
