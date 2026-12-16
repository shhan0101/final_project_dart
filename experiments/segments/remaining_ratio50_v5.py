from compare_ratio50_v5 import *
names={r['코드']:r['기업'] for r in csv.DictReader((root.parent/'ratio50_v3/companies.csv').open(encoding='utf-8-sig'))}
rows=[]; out=[]
for p in sorted(root.glob('??????.json')):
    for r in inspect(p.stem,names[p.stem],read(p)):
        n=r['n'];x=r['x']
        t=None;basis='비교 불가'
        if r['approx'] is not None:
            t=r['gp'] if r['pg']==r['approx'] else r['ap']
            basis=r['sel'] if r['low']!=None else n['basis']
            assert rate(x,t)==r['approx']
        d=t-x if t else None
        left=max(0,d) if t else None
        over=max(0,-d) if t else None
        rows.append((r,t,x,d,left,over))
        out.append([r['name'],r['c'],n['name'],basis,t,x,left,fmt(left/t if t else None),over,fmt(over/t if t else None),r['reason'],n['table'],r['e'].get('table'),r['e'].get('candidate',{}).get('why')])
assert len(out)==121
write('remaining.csv','기업 코드 사업부 비교기준 기준원 하위후보합원 잔액원 잔액률 초과원 초과율 판정 상위표 하위표 근거'.split(),out)
usable=[z for z in rows if z[1]]
for label,group in [('전체',usable),('잔액 발생',[z for z in usable if z[3]>0]),('검산 통과',[z for z in usable if z[0]['passed']]),('부분 범위',[z for z in usable if z[0]['reason']=='부분 범위']),('5%이상 부족',[z for z in usable if z[3]*20>=z[1]])]:
    rates=[z[4]/z[1] for z in group]
    print(label,len(group),Counter((z[3]>0)-(z[3]<0) for z in group),*[fmt(q) for q in (avg(rates),statistics.median(rates),sum(z[4] for z in group)/sum(z[1] for z in group))],sum(z[4] for z in group))
print('no',Counter((bool(x),r['reason']) for r,t,x,*_ in rows if not t))
print('coverage',sum(z[3]*20>=z[1] for z in usable),sum(z[3]*20<=-z[1] for z in usable))
