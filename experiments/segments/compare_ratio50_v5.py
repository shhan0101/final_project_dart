"""Post-run comparison. Freeze one candidate per parent before computing either error."""
from pathlib import Path
import json,csv,html,statistics,re
from collections import Counter
from fractions import Fraction
root=Path('results/ratio50_v5')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(name,head,rows):
    with (root/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(rows)
def fmt(x):return f'{float(x)*100:,.6f}%' if x is not None else '—'
def avg(values):
    v=[x for x in values if x is not None]
    return statistics.mean(v) if v else None
def rate(x,v):return Fraction(abs(x-v),v) if x is not None and v and v>0 else None
def choose(options):
    # Do not use the errors to rank alternatives. Full scope before partial, then filing search order.
    def tier(e):
        if e['status'] in ('5% 미만','오차 5% 이상','동일 매출 기준 미확보','기준 불명'): return 0
        if e['status']=='부분 범위':return 1
        if e['status']=='유효한 구성 항목 부족':return 2
        return 3
    viable=[e for e in options if 'sum' in e and tier(e)<3 and e['sum']>0 and 'separate' not in str(e['candidate'].get('basis')) and '별도' not in str(e['candidate'].get('basis'))]
    return min(viable,key=tier,default=None)
def inspect(c,name,d):
    rows=[]
    refs={n['table']+':'+k.split(':')[-1] for n in d['tree'] for ref in n['refs'] for k in ref.split(',')}
    owners={}
    for h in d['history']:
        for e in h['checks']:
            for key in e.get('cells',[]):owners.setdefault(key,set()).add(e['id'])
    for i,n in enumerate(d['tree']):
        options=[e for h in d['history'] for e in h['checks'] if e.get('id')==i]
        def eligible(e):
            cells=e.get('cells',[])
            candidate=e.get('candidate',{})
            if len(cells)<2 or e['status']=='유효한 구성 항목 부족' or refs.intersection(cells):return False
            if any(len(owners[x])>1 for x in cells):return False
            if '지역별' in candidate.get('why','') or all(re.fullmatch('대한민국|한국|아시아|유럽.*|아메리카|해외|국내|수출|내수',x[0]) for x in candidate.get('parts',[])):return False
            return True
        e=choose([x for x in options if eligible(x)])
        reason=next((x['status'] for x in options if x['status']!='미확보'),'미확보')
        if reason=="''":reason='단위 미인식'
        if e:reason=e['status']
        elif any(any(len(owners[x])>1 for x in a.get('cells',[])) for a in options):reason='사업부간 셀 중복'
        elif reason=='부분 범위':reason='지역·별도 등 제외'
        x=e['sum'] if e else None
        g=n['gross'];a=n['net']
        gp=g or (n['won'] if n['basis']=='조정 포함' else None)
        ap=a or (n['won'] if n['basis']=='외부 추정' else None)
        rg,ra=rate(x,g),rate(x,a)
        pg,pa=rate(x,gp),rate(x,ap)
        both=rg is not None and ra is not None
        low=min(rg,ra) if both else None
        sel=('동률' if rg==ra else '총매출' if rg<ra else '외부매출') if both else '—'
        approx=next((z for z in [low,pg,pa] if z is not None),None)
        rows.append(dict(c=c,name=name,n=n,x=x,g=g,a=a,rg=rg,ra=ra,low=low,sel=sel,approx=approx,
            gp=gp,ap=ap,pg=pg,pa=pa,e=e or {},reason=reason,i=i,passed=str(i) in d['passed']))
    return rows
def stats(label,rs,field):
    vals=[r[field] for r in rs if r[field] is not None]
    return [label,len({r['c'] for r in rs if r[field] is not None}),len(vals),fmt(avg(vals)),fmt(statistics.median(vals) if vals else None),sum(v<Fraction(5,100) for v in vals),fmt(max(vals,default=None))]
def table(headers,rows):
    def row(data,tag):
        return '<tr>'+''.join(f'<{tag}>'+html.escape(str(x) if x is not None else '—')+f'</{tag}>' for x in data)+'</tr>'
    return '<div class="scroll"><table><thead>'+row(headers,'th')+'</thead><tbody>'+''.join(row(r,'td') for r in rows)+'</tbody></table></div>'
def money(x):return f'{x:,}' if x is not None else '—'
def main():
    with (root.parent/'ratio50_v3/companies.csv').open(encoding='utf-8-sig') as f:sample=list(csv.DictReader(f))
    assert len(sample)==len({r['코드'] for r in sample})==50
    records=[];companies=[];rounds=0;seen=0;left=0
    for item in sample:
        c,name=item['코드'],item['기업']
        if not int(item['대상행']):
            companies.append([name,c,0,0,0,'—','—','—','—','3분기 대상 제외']);continue
        d=read(root/(c+'.json')); assert d['code']==c and 1<=len(d['history'])<=3
        rounds+=len(d['history'])
        pages=[tuple(p) for h in d['history'] for p in h['pages']]
        assert len(pages)==len(set(pages))
        seen+=len(pages);left+=len(d['remaining'])
        rs=inspect(c,name,d);records+=rs
        pair=[r for r in rs if r['low'] is not None]
        def show(k):return fmt(avg(r[k] for r in rs))
        note=' · '.join(dict.fromkeys(r['reason'] for r in rs))
        companies.append([name,c,len(rs),len(d['passed']),len(pair),show('rg'),show('ra'),show('low'),show('approx'),note])
    assert len(records)==121
    companies.sort(key=lambda row:(-row[4],row[8]=='—',row[0]))
    pair=[r for r in records if r['low'] is not None]
    multi=[r for r in pair if r['reason']!='유효한 구성 항목 부족']
    full=[r for r in multi if r['reason']!='부분 범위']
    summary=[]
    for label,rs in [('부분 후보 포함',pair),('부분 후보 제외',full)]:
        for k,text in [('rg','총매출'),('ra','외부매출'),('low','작은 쪽')]:
            summary.append(stats(label+' · '+text,rs,k))
    for k,text in [('rg','총매출 전체'),('ra','외부매출 전체'),('pg','조정 전 추정 포함'),('pa','외부 추정 포함'),('approx','단일 기준 및 추정 포함')]:
        summary.append(stats(text,records,k))
    print(*summary,sep='\n')
    print('rounds, seen, left, passed',rounds,seen,left,sum(r['passed'] for r in records))
    print('statuses',Counter(r['reason'] for r in records))
    print('pair',[(r['name'],r['n']['name'],r['x'],fmt(r['rg']),fmt(r['ra']),r['reason']) for r in pair])
    print('missing',[(r['name'],r['n']['name'],r['reason']) for r in records if r['g'] and r['x'] is None])
    sh='대상 기업 사업부 평균절대오차율 중앙값 5%미만 최대'.split()
    ch='기업 코드 상위항목 검산통과 양쪽비교수 총매출오차 외부오차 작은쪽 추정·한쪽포함 후보상태'.split()
    dh='기업 코드 사업부 총매출원 외부매출원 하위합원 총매출오차 외부오차 작은쪽 선택 후보상태 상위기준 상위선택원 추정·한쪽포함 상위표 하위표 하위셀 하위항목 판정근거'.split()
    def detail(r):
        e=r['e'];n=r['n'];candidate=e.get('candidate',{})
        return [r['name'],r['c'],n['name'],r['g'],r['a'],r['x'],fmt(r['rg']),fmt(r['ra']),fmt(r['low']),r['sel'],r['reason'],n['basis'],n['won'],fmt(r['approx']),n['table'],e.get('table'),', '.join(e.get('cells',[])),' / '.join(x[0] for x in candidate.get('parts',[])),candidate.get('why','')]
    details=[detail(r) for r in sorted(records,key=lambda r:(r['low'] is None,r['name'],r['i']))]
    write('by_company.csv',ch,companies);write('by_segment.csv',dh,details);write('comparison.csv',sh,summary)
    webrows=[[r[0],r[2],*[money(x) for x in r[3:6]],*r[6:11],r[15]] for r in details[:len(pair)]]
    page="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>사업부 매출 검산 · 50개사</title>
<style>body{background:#f3f6fa;color:#16334b;font:15px/1.65 system-ui;margin:3vw auto;padding:0 3vw;max-width:1480px}h1{letter-spacing:-1px}h2{margin:32px 0 10px}b,a{color:#046a63}p{max-width:1020px}table{border-collapse:separate;border-spacing:0;width:100%;font-variant-numeric:tabular-nums}td,th{padding:9px 14px;text-align:right;white-space:nowrap;border-bottom:1px solid #e4eaf0;background:white}th{background:#12344d;color:white;position:sticky;top:0;z-index:1}td:first-child,th:first-child{text-align:left;position:sticky;left:0}th:first-child{z-index:2}tr:hover td{background:#e6f6f4}.scroll{max-height:70vh;overflow:auto;border:1px solid #dce6ee;border-radius:12px}input{font:inherit;padding:8px;margin-bottom:10px;border-radius:6px;border:1px solid #a5b6c8}</style>
<b>DART　/　2026년 1~9월 누적</b><h1>50개사 사업부별 매출 오차 · 5% 미만</h1>"""
    page+=f'<p>47개사에서 상위 121개 항목을 분석했습니다. 총매출과 외부매출이 모두 있는 13개 중 하위 금액까지 비교한 항목은 <b>{len(pair)}개</b>입니다. 3개사는 같은 기간의 자료가 없어 제외했습니다.</p>'
    page+='<h2>같은 하위 합계를 두 기준과 비교</h2><p>단위는 원입니다. 작은 쪽은 사업부별로 절대오차율이 더 낮은 기준입니다. 하위 양수 항목이 2개 이상인 후보를 비교했습니다. 부분 범위는 일부 회사·제품만 담은 후보로, 금액이 가까워도 검산 통과로 처리하지 않았습니다. 상위 셀 재사용과 사업부 간 동일 셀 중복은 제외했습니다.</p>'
    page+=table(['기업','사업부','총매출','외부매출','하위 합계','총매출 오차','외부 오차','작은 쪽','선택','후보 상태','표'],webrows)
    page+='<h2>조건별 평균</h2><p>절대오차율은 하위 합계와 기준 매출 차이의 절댓값을 기준 매출로 나눈 값입니다. 사업부마다 같은 가중치를 적용했습니다. 후보가 여러 개이면 전체 범위를 우선하고 같은 조건에서는 먼저 제출된 후보를 사용했습니다.</p>'+table(sh,summary)
    page+='<h2>기업 50곳</h2><p>기업별 수치는 그 기업에서 계산 가능한 사업부 오차율의 평균입니다. 작은 쪽은 두 기준이 모두 있을 때만 표시합니다. 추정·한쪽포함 열은 조정 전 추정 또는 외부 추정과 한쪽만 있는 행도 포함합니다. 대시는 비교 불가입니다. 검산 통과는 별도 파이프라인의 5% 미만 판정입니다.</p><input placeholder="기업명 또는 종목코드 검색" oninput="document.querySelectorAll(\'#co tbody tr\').forEach(r=>r.hidden=!r.innerText.toLowerCase().includes(this.value.toLowerCase()))"><section id="co">'+table(ch,companies)+'</section>'
    page+='<h2>사업부 121개와 근거 셀</h2>'+table(dh,details)+'</html>'
    (root/'comparison.html').write_text(page.replace('r.innerText','r.textContent'),encoding='utf8')
if __name__=='__main__':main()
