"""Recheck the 6 unknowns using affiliate disclosures. Do not overwrite the parent ledger."""
import csv,re
from cj_cd import xml, Table, clean
from cj_dual_pilot import OUT,require

def row(code,receipt,table,line,cols):
    f=xml/code/(receipt+'.xml')
    src=f.read_text(encoding='utf-8-sig')
    m=list(re.finditer(r'<TABLE .*?</TABLE>',src,re.S))[table-1]
    pre=clean(src[m.start()-480:m.start()]).replace(' ','')
    require('천원' in pre and '당분기' in pre,pre)
    b=Table(table,m[0],'','','')
    _=b.grid
    def value(c):
        text=b.cells[f'R{line}C{c}'].replace(',','')
        return int(text.replace('(','-').replace(')',''))
    return [value(i) for i in cols]

def run():
    f=row('051500','20261116000895',478,4,[3,5,7,9,11])
    e=row('035760','20261116001318',611,8,range(3,24,2))
    g=row('079160','20261116001326',267,7,range(2,11))
    require(sum(f[:4])==f[4] and sum(e[:4])==e[4] and sum(e[5:9])==e[9] and e[4]+e[9]==e[10],'contract')
    require(sum(g[:3])==g[3] and sum(g[4:7])==g[7] and g[3]+g[7]==g[8],'CGV')
    rows=list(csv.DictReader((OUT/'children.csv').open(encoding='utf-8-sig')))
    sources={
        ('CJ프레시웨이','회사 합계'):(sum(f[:3]),f[3],'20261116000895 T478 R4'),
        ('CJ ENM','커머스'):(e[3],e[8],'20261116001318 T611 R8'),
        ('CJ ENM','미디어플랫폼·영화드라마·음악'):(sum(e[:3]),sum(e[5:8]),'20261116001318 T611 R8'),
        ('CJ CGV','멀티플렉스·기술특별관'):(sum(g[:2]),sum(g[4:6]),'20261116001326 T267 R7')}
    result=[]
    for r in rows:
        k=r['entity'],r['part']
        if k not in sources and not r['unclassified_revenue']:continue
        v=int(r['unclassified_revenue'] or r['gross_revenue'])
        gross,adj,ref=sources.get(k,(None,None,''))
        net=gross+adj if gross else None
        if net:require(abs(v-1000*(net if r['unclassified_revenue'] else gross))<=1000000,k)
        result.append([*k,r['refs'],v,gross*1000 if gross else None,adj*1000 if adj else None,
                       net*1000 if net else None,ref,'그룹 기준 미확정'])
    result.append(['CJ CGV','IT서비스 (올리브네트웍스와 중복 주의)','T41:R8C3',690571000000,
                   g[2]*1000,g[6]*1000,(g[2]+g[6])*1000,'20261116001326 T267 R7','별도 참고 · 합산 제외'])
    with (OUT/'affiliate_check.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        writer.writerow('회사 대상 CJ근거 CJ표시액원 해당회사총액원 부문간조정원 해당회사순액원 별도출처접수번호및표 CJ연결판정'.split())
        writer.writerows(result)
    for r in result:print(*r[:2],r[4:7])

if __name__=='__main__':run()
