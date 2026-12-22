"""Read the frozen DART-only batches and join stage-two children to positive final weights."""
from pipeline_paths import *
import csv,json,hashlib,re,collections
d=PIPELINE33/'etf728_total_202609'
def rows(n):return list(csv.DictReader((d/(n+'.csv')).open(encoding='utf-8-sig')))
def read(f):
 b=f.read_bytes()
 assert hashlib.sha256(b).hexdigest()==f.stem.split('-')[-1]
 return json.loads(b)
cs={r['종목코드']:r for r in rows('companies')}
v=read(next(d.glob('verification-*')))
subset={e['stock'] for e in json.loads((SEGMENTS/'discontinued22_fixture.json').read_bytes())}
zs=[read(d/f) for f in v['parts'] if not f.startswith('test')]
R={};Z={};C=collections.Counter
for z in zs:
 _,run,f,_=z['sources'][0];rr=read(next((PIPELINE33/run).glob('config-*/'+f)))['results']
 assert len(rr)==len(z['sources'])
 for r in rr:R[r['code']]=r;Z[r['code']]=z
assert len(R)==708
from stage1_axes import parse,CON
from table_search50 import Table
themes=collections.defaultdict(list)
for z in zs:
 for r in z['theme']:
  themes[r[0]].append(r)

def axis(t,k):
 ctx=t.meta[k].get('ACONTEXT')
 if not ctx:return '일반 XML'
 try: pairs=parse(ctx)[1]
 except ValueError:return '태그 확인 필요'
 return '+'.join(sorted(ax for _,ax,_,m in pairs if ax!=CON)) or '별도 분류축 없음'
data=[];details=[];issues=[]
statuses={'원표 구성','총매출 구성','순매출 구성','세부 부분','세부 일치','법인 구성 추정'}
for c,x in R.items():
 ds=x['details']
 calls=sum(i['role']=='detail' for i in x['calls'])
 pp=[i for i in x['parents'] if not i['adjustment'] and i['krw']>0]
 children=[i for e in ds for i in e['children']]
 final=[r for r in themes[c] if r[5] in statuses and r[6] and r[3]!='미분류 잔여' and float(r[4])>0]
 refs={r[6] for r in final}
 hit=set()
 parents=set();axes=set();taken=set()
 if ds:
  b=(DART_XML/c/(x['receipt']+'.xml')).read_bytes()
  assert hashlib.sha256(b).hexdigest()==x['filing_sha'] or hashlib.sha256(b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n',3)).hexdigest()==x['filing_sha']
  ids={r['table'] for r in pp+children}
  tabs={}
  for j,m in enumerate(re.finditer(r'<TABLE(?=[\s>])[^>]*>.*?</TABLE>',b.decode('utf-8-sig'),re.S),1):
   if 'T'+str(j) in ids:
    t=Table(j,m[0],'','','');assert t.grid;tabs[t.id]=t
  parents={axis(tabs[p['table']],p['value']) for p in pp}
  for e in ds:
   p=e['parent']
   childaxes=set();used=[]
   for ch in e['children']:
    addr=ch['table']+':'+ch['value']
    a=axis(tabs[ch['table']],ch['value'])
    axes.add(a);childaxes.add(a)
    if addr in refs: hit.add(addr);taken.add(a);used.append(addr)
   details.append([c,x['company'],p['name'],p['table']+':'+p['value'],axis(tabs[p['table']],p['value']),e['status'],len(e.get('attempts',[e])),len(e['children']),' | '.join(sorted(childaxes)),', '.join(used),' | '.join(ch['name'] for ch in e['children'])])
 if refs-hit:issues.append((c,x['company'],list(refs-hit)[:2]))
 fmt=lambda vs:' | '.join(sorted(vs))
 data.append([c,x['company'],Z[c]['series'],x['route'],x['level'],len(ds),calls,sum(bool(e['children']) for e in ds),len(hit),fmt(parents),fmt(axes),fmt(taken),len(refs),x.get('final_table'),cs[c]['최종상태'],sum(1 for e in ds if e['status']=='일치'),sum(1 for e in ds if e['status']=='부분')])
print('other',len(issues),issues[:5])
for z in zs+[None]:
 sub=[r for r in data if not z or r[2]==z['series']]
 print(len(sub),sum(r[4]=='SEGMENT' for r in sub),[(i,sum(bool(r[i]) for r in sub),sum(r[i] for r in sub)) for i in (5,6,7,8,12,15,16)])
for i in (9,10,11):print(i,C(r[i] for r in data if r[i]).most_common(14))
print('parents',len(details),sum(r[6]>1 for r in details),sum(r[6] for r in details),sum(bool(r[9]) for r in details))
base=SEGMENTS.parents[1]/'outputs'/'detail708_202609'
base.mkdir(exist_ok=True)
def export(n,cols,lines):
 import io
 b=io.StringIO(newline='')
 w=csv.writer(b);w.writerow(cols.split());w.writerows(lines)
 assert len(cols.split())==len(lines[0])
 path=base/(n+'.csv');raw=b.getvalue().encode('utf-8-sig')
 if path.exists():assert path.read_bytes()==raw
 else:path.write_bytes(raw)
export('companies','코드 기업 배치 경로 분류 세부탐색사업부수 detail호출수 세부확보사업부수 최종반영세부셀수 사업부금액축 확보세부축 최종세부축 법인포함세부셀수 최종표 최종상태 일치수 부분수',data)
export('parents','코드 기업 사업부 원표셀 원표축 세부결과 탐색시도수 확보셀수 세부축 최종반영셀 확보항목',details)
print([(r[1],r[13],r[8]) for r in data if r[9]=='GeographicalAreasAxis' or 'CarryingAmount' in r[11]])
print('final',C('일반' if r[11]=='일반 XML' else '제품' if 'ProductsAndServicesAxis' in r[11] else '그외' for r in data if r[8]))
print('tag',C('일반' if r[10]=='일반 XML' else '제품' if 'ProductsAndServicesAxis' in r[10] else '그외' for r in data if r[7]))
print('22',[(r[1],r[5],r[7],r[8]) for r in data if r[0] in subset])
print(C((r[3],bool(r[7]),bool(r[8])) for r in data if r[5]))
