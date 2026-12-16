"""CJ only. Offline proportional estimates, separate from the source ledger."""
import argparse,csv,json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from html import escape
BASE=Path(__file__).resolve().parent/'results/CJ_2026Q3/tree_multi'
def split(total, weights):
    if not weights or min(weights)<0 or total<0 or sum(weights)==0:raise ValueError('invalid weights')
    den=sum(weights)
    parts=[divmod(total*x,den) for x in weights]
    nums=[x for x,_ in parts]
    for i in sorted(range(len(nums)),key=lambda i:-parts[i][1])[:total-sum(nums)]:nums[i]+=1
    assert sum(nums)==total
    return nums

def allocate(parents,items,basis,tol):
    active={i for i,p in enumerate(parents) if p['detail']}
    used=[x for x in items if x['mode'] in ('use','mixed')]
    if len({r['ref'] for r in used})!=len(used):raise ValueError('duplicate source')
    if any(not set(x['p'])<=active or not x['p'] or (x['mode']=='use' and len(x['p'])!=1) for x in used):raise ValueError('bad parent')
    summary=[];detail=[]
    title='외부매출' if basis=='net' else '총매출'
    def add(i,name,ref,source,amount,status):
        target=parents[i][basis]*1000000
        detail.append([title,parents[i]['segment'],name,ref,source,amount,format(amount/target,'.5%') if target else '',status])
    def field(r):
        return next(k for k in (basis,'raw','gross','net') if r[k] is not None)
    while active:
        group={min(active)}
        for _ in range(len(active)):
            for r in used:
                if group.intersection(r['p']):group.update(r['p'])
        active-=group
        rr=[r for r in used if group.intersection(r['p'])]
        shared=[r for r in rr if len(r['p'])>1]
        target=sum(parents[i][basis] for i in group)
        vals=[r[field(r)] for r in rr]
        total=sum(vals);delta=total-target
        status='비례 추정'
        part={}
        if not target or not vals or total<=0 or min(vals)<0:status='배분 보류'
        elif abs(delta)*100>tol*target:status='오차 초과'
        elif len(shared)>1:status='복수 혼합행 보류'
        else:
            # One scale for all linked segments. The sole shared row absorbs each residual.
            nums=split(target*1000000,vals)
            for i in sorted(group):
                own=[(r,x) for r,x in zip(rr,nums) if r['p']==[i]]
                remaining=parents[i][basis]*1000000-sum(n for _,n in own)
                if remaining<0 or (not shared and remaining):status='귀속 불가'
                part[i]=own,remaining
        summary.append([title,' + '.join(parents[i]['segment'] for i in sorted(group)),target,total,delta,
                        format(delta/target,'.4%') if target else '',str(tol),status,
                        sum(field(r)!=basis for r in rr)])
        for i in sorted(group):
            if status!='비례 추정':
                add(i,'미배분','','',parents[i][basis]*1000000,status);continue
            own,rem=part[i]
            for r,x in own:
                add(i,' · '.join(r['tags']),r['ref'],field(r),x,status)
            if shared:
                r=shared[0]
                add(i,'혼합 항목 귀속 추정 · '+r['label'],r['ref'],field(r),rem,'공통 배율 적용 후 잔액')
        if shared and status=='비례 추정':
            assert sum(v[1] for v in part.values())==nums[rr.index(shared[0])]
    for i,p in enumerate(parents):
        if not p['detail']:add(i,'기타','T191',basis,p[basis]*1000000,'상위 원액 유지')
        assert sum(r[5] for r in detail if r[1]==p['segment'])==p[basis]*1000000
    return summary,detail

def run(tol):
    if not 0<=tol<=100:raise ValueError('0 to 100 percent')
    read=lambda f:json.loads((BASE/f).read_text(encoding='utf8'))
    parents=read('parents.json');items=read('reviewed.json')['items']
    folder=BASE/('ratio_'+str(tol));folder.mkdir(exist_ok=True)
    s=[];d=[]
    for k in ('net','gross'):
        a,b=allocate(parents,items,k,tol);s+=a;d+=b
    page="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CJ 비례 배분</title>
    <style>body{margin:3vw auto;padding:0 16px;max-width:1220px;font:16px/1.7 'Malgun Gothic',sans-serif;color:#173146;background:#f4f7fa}div,section{background:white;padding:18px;border-radius:12px;overflow:auto;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap;text-align:right}td,th{padding:10px;border-bottom:1px solid #dde6ec}th{background:#e4f3ef}td:first-child,td:nth-child(2),td:nth-child(3){text-align:left}b{color:#a24e21}</style>
    <h1>CJ · 세부 사업별 비례 배분</h1>2026년 1~9월 누적 · 복수 태그 실험 · 허용 오차 """+str(tol)+"""%
    <section><b>가정에 따른 추정치입니다.</b> 그룹과 하위 회사의 연결 범위 차이, 누락, 분류 오류가 남을 수 있습니다. 비교 기준과 같은 열을 우선하고 없으면 기준 미상, 다음으로 다른 기준 금액을 가중치로만 사용했습니다. 검산 결과는 변경하지 않았습니다.<p>식품과 생명공학은 핵심소재 한 행을 공유합니다. 두 사업부를 합쳐 공통 배율을 구하고, 개별 항목에 적용한 뒤 각 사업부의 잔액을 핵심소재로 추정했습니다. 건설은 보류 상태로 제외했습니다. 상위 기타는 원액을 유지합니다.</p></section>"""
    def table(head,rows):
        def row(c,x):return '<tr>'+''.join('<'+c+'>'+escape(f'{v:,}' if type(v)==int else str(v))+'</'+c+'>' for v in x)+'</tr>'
        return '<div><table>'+row('th',head.split())+''.join(row('td',x) for x in rows)+'</table></div>'
    for file,h,rows in [('before','기준 검산단위 상위원액백만원 후보합백만원 차이백만원 배분전오차 허용률퍼센트 결과 대체기준행수',s),('allocation','기준 사업부 태그 근거셀 가중치출처 배분원 사업부내비율 판정',d)]:
        with (folder/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(h.split());writer.writerows(rows)
    page+='<h2>배분 전 차이 · 백만원</h2>'+table('기준 검산단위 상위금액 후보합 차이 오차율 판정 대체행수',[r[:6]+r[7:] for r in s])
    for key in ('외부매출','총매출'):
        page+='<h2>'+key+' 기준 · 원</h2>'+table('사업부 태그 근거셀 가중치출처 배분액 비율 판정',[r[1:] for r in d if r[0]==key])
    page+='<section>net은 하위 회사 순매출, gross는 총매출, raw는 기준 미상입니다. 같은 행의 태그는 하나의 금액을 공유합니다. 미배분은 사업부 원액을 그대로 보관한 것입니다.</section></html>'
    (folder/'index.html').write_text(page,encoding='utf8')
    print(*s,sep='\n')
    print([r for r in d if '혼합' in r[2]])
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--tolerance',type=Decimal,default=Decimal('5'))
    run(ap.parse_args().tolerance)
