from code765 import *
from collections import Counter,defaultdict
import csv
w=root/sys.argv[1]
u=read(w/'universe.json');old=read(root/'universe.json')
def data(p):return list(csv.DictReader(open(p,encoding='utf-8-sig')))
co={d['코드']:d for d in data(w/'companies.csv')};g=defaultdict(list);adj=defaultdict(list)
for d in data(w/'named.csv'):
 if d['분류']=='사업부':(g if d['조정']=='False' else adj)[d['코드']].append(d)
complete=[c for c,r in g.items() if set(x['대조'] for x in r)<={'일치','차이'}]
bad={c:[x for x in r if x['대조']=='차이'] for c,r in g.items() if any(x['대조']=='차이' for x in r)}
def money(d,k):return round(int(d[k])/1e8,3)
def report(c):
 a=co[c];print(c,a['기업'],a['표'],a['추출행'],a['한경행'],len(g[c]),a['합계판정'],[(x['명칭'][:12],money(x,'추출원'),money(x,'한경원')) for x in bad[c]][:6])
def source(c):return read(w/'segment_scan/grids'/(c+'.json'))['grids'] if (w/'segment_scan/grids'/(c+'.json')).exists() else read(w/'subsegments/grids'/(c+'.json'))['grids']
def look(c):
 b=source(c)[co[c]['표']];print(co[c]['기업'],b['unit'],b['section'][:26],b['pre'][-38:],' '.join(b['cells'].values())[:100])

from sales_paths import grid,flat
from child_check import amount,pos
import re,unicodedata
def norm(s):return flat(unicodedata.normalize('NFKC',s)).casefold()
def diagnose(c,d,grids):
    target=int(d['한경원']);key=norm(d['명칭']);hits=[]
    if not target:return []
    for tid,b in grids.items():
        if not any(norm(x)==key for x in b['cells'].values()):continue
        if not re.search('매출|영업수익|수익|매출실적',flat(''.join(b['cells'].values())+b['section'])):continue
        x=grid(b)
        for k,s in b['cells'].items():
            if not re.search('[0-9]',s):continue
            v=amount(x,k,b['unit'])
            if v is None or abs(v-target)*1000>abs(target):continue
            i,j=pos(k);left=x.left(i,j);head=x.head(i,j)
            if not any(norm(x.val(l))==key for l in left+head):continue
            ct=b['spans'][k].get('ACONTEXT','')
            h=' '.join(x.val(l) for l in head+left)
            if re.search('3개월|20[12][0-5]년|2025|전분기|전기|전년|반기|1분기|2분기|원가|이익|채권|부채|자산|비중|수량|매입',h):continue
            if ct and 'CFY2026dTQA' not in ct:continue
            if not (ct or re.search('2026|누적|당분기|3분기',h+flat(b['pre'][-50:]))):continue
            hits.append(f'{tid}:{k} {v:,}원 {h[:90]}')
    return hits
records=[]
for c,diffs in bad.items():
    grids=source(c)
    for d in diffs:
        h=diagnose(c,d,grids)
        records.append([co[c]['기업'],c,'전체 대응' if c in complete else '일부 대응',d['명칭'],d['추출원'],d['한경원'],d['차이원'],co[c]['합계판정'],co[c]['표'],co[c]['추출행'],co[c]['한경행'],len(g[c]) if c in complete else '',len(h),' | '.join(h[:4]),'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+co[c]['접수번호']])
with (w/'mismatch124.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f);wr.writerow('기업 코드 대응범위 명칭 추출원 한경원 차이원 합계판정 공시표 추출원문행수 한경원문행수 공통사업부수 같은금액후보수 재검토후보_확정아님 DART'.split());wr.writerows(records)
print(Counter((r[2],bool(r[12])) for r in records))
print([(r[0],r[3],r[13][:42]) for r in records if r[12] and r[2]=='일부 대응'][:18])

