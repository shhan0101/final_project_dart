from ratio50 import codes,parents,read,U,out,rows,save,csv
from cj_ratio import allocate
from collections import Counter
from decimal import Decimal
from html import escape
def csvout(name,h,x):
    with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(h);w.writerows(x)
def table(h,x):
    def tr(t,row):
        return '<tr>'+''.join(f'<{t}>'+escape(f'{a:,}' if type(a)==int else str(a))+f'</{t}>' for a in row)+'</tr>'
    return '<div><table>'+tr('th',h)+''.join(tr('td',row) for row in x)+'</table></div>'
def report():
    firms=[];detail=[];gross=[];picked=[]
    for c in codes:
        ps=parents(c); name=U[c]['name']
        if not ps:
            firms.append([name,c,'미추출',0,0,0,0,'상위 미확보']);continue
        status=ps[0][2]
        path=out/f'{c}_items.json'
        items=read(path) if path.exists() else []
        for x in items:picked.append([name,c,','.join(str(i+1) for i in x['p']),x['label'],x['ref'],*[x[k] if x[k]!=None else '' for k in ['net','gross','raw']]])
        for k,ix in [('net',7),('gross',10)]:
            if not all(r[ix] for r in ps):continue
            # Keep won in both inputs. Only use pre-allocation summary.
            par=[dict(segment=str(i+1)+' '+r[6],detail=True,**{k:int(r[ix])}) for i,r in enumerate(ps)]
            s,_=allocate(par,items,k,Decimal(5))
            hits=seen=over=0
            for a in s:
                inds={i for i,p in enumerate(par) if p['segment'] in a[1].split(' + ')}
                rr=[x for x in items if inds.intersection(x['p'])]
                n=len(rr)
                reason='미확보' if not n else '세분화 부족' if n<=len(inds) else '통과' if a[7]=='비례 추정' else a[7]
                if n>len(inds):
                    seen+=1;hits+=reason=='통과';over+=reason=='오차 초과'
                (detail if k=='net' else gross).append([name,c,status,a[1],a[2],n,*([a[3],a[4],a[5],a[8]] if n else ['']*4),reason,' / '.join(x['label'] for x in rr),ps[0][-1]])
            if k=='net':
                firms.append([name,c,status,len(s),seen,hits,over,'전체 통과' if hits==len(s) else '부분 통과' if hits else '통과 없음' if seen else '세분화 미확보'])
    h='기업 코드 상위기준 검산단위 비교가능 통과 초과 결과'.split()
    d='기업 코드 상위기준 상위항목 상위원 하위행 하위합원 차이원 배분전오차 대체행 판정 세부항목 공시'.split()
    csvout('companies',h,firms);csvout('before',d,detail);csvout('gross',d,gross)
    csvout('sources','기업 코드 상위번호 세부항목 셀 순매출원 총매출원 기준미상원'.split(),picked)
    us=[read(x)['usage'] for x in out.glob('*_[12].json')]
    i=sum(u['input_tokens'] for u in us);o=sum(u['output_tokens'] for u in us)
    w=sum(u['input_tokens_details']['cache_write_tokens'] for u in us);ca=sum(u['input_tokens_details']['cached_tokens'] for u in us)
    cost=(.1*(i-w-ca)+.125*w+.01*ca+.5*o)/1e6
    summary=dict(calls=len(us),input=i,output=o,estimated_usd=cost,company=Counter(r[-1] for r in firms),selected=Counter(r[10] for r in detail),gross=Counter(r[10] for r in gross))
    print(summary);save(out/'summary.json',summary)
    for a in detail+gross:
        if a[5]:print(a[0],a[3],a[5],a[8:11],a[11][:72])
    page="""<!doctype html><meta charset=utf-8><title>3분기 세부 매출 검산</title><style>body{margin:4%;font:15px/1.6 system-ui;color:#183147}table{border-collapse:collapse;width:100%;white-space:nowrap;text-align:right}th,td{padding:7px 11px;border-bottom:1px solid #dce5ea}th{background:#183147;color:white;position:sticky;top:0}div{overflow:auto;max-height:70vh}td:first-child{text-align:left}tr:hover{background:#def5ed}</style><h1>2026년 3분기 누적 · 코스피 50개사</h1>시드 20261216 · 한경 미사용 · 상위 기타와 조정행 제외 · 하위 합계와 상위 금액의 차이를 상위 금액으로 나눠 ±5% 이내인지 판정. 배분 전 원 단위. 하위 행 수가 상위 수보다 많은 경우만 비교. 대체행은 비교 기준의 하위 금액이 없어 다른 기준 또는 미상 금액을 사용한 행입니다. 금액 통과만으로 귀속과 연결 범위가 검증되지는 않습니다."""
    page+='<h2>회사별 결과</h2>'+table(h,sorted(firms,key=lambda x:-x[5]))
    for title,data in [('선택 매출 기준','before'),('총매출 기준','gross')]:
        xx=detail if data=='before' else gross
        page+='<h2>'+title+'</h2>'+table(d[:-1],[r[:-1] for r in sorted(xx,key=lambda r:-r[5])])
    (out/'index.html').write_text(page,encoding='utf8')
if __name__=='__main__':report()
