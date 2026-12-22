from all_table_candidates import *
sys.addaudithook(guard)
from period_gate import statement
from stage1_axes import SEG,PROD
from decimal import Decimal
import csv
from pipeline_paths import BASELINE33
cf,=BASELINE33.glob('cohort-*.json')
assert sha256(cf.read_bytes()).hexdigest()==cf.stem.split('-')[-1]
jobs=json.loads(cf.read_bytes())['cohort']
def scanx(job):
 c,n=job['code'],job['receipt']
 st=statement(c,n)
 xml=(ROOT/c/(n+'.xml')).read_text(encoding='utf-8-sig')
 scope='ConsolidatedMember' if st['scope']=='연결' else 'SeparateMember'
 facts=defaultdict(list)
 for i,m in enumerate(TABLES.finditer(xml),1):
  if 'CFY2026dTQA_' not in m[0] or scope not in m[0]:continue
  t=Table(i,m[0],'',clean(xml[max(0,m.start()-600):m.start()]),'')
  if not t.grid:continue
  for k,a in t.meta.items():
   ctx=a.get('ACONTEXT','')
   if not ctx.startswith('CFY2026dTQA_') or scope not in ctx:continue
   try:_,pairs=parse(ctx)
   except ValueError: continue
   dims=tuple((ax,mem) for ns,ax,mns,mem in pairs if ax!=CON)
   if not dims: continue
   facts[(i,a.get('ACODE',''),tuple(ax for ax,mem in dims))].append((t,k,a,dims))
 return facts,st,xml

def title(t,k,dims):
 g=Grid(t)
 y,x=pos(k)
 across=[g.val(g.at(i,x)) for i in range(1,y)]
 left=[g.val(g.at(y,i)) for i in range(1,x)]
 skip={'','부문','영업부문','부문의합계','부문합계','매출액','영업수익','수익','누적','3개월','주요사업','보고부문','제품과용역','고객과의계약에서생기는수익','수행의무','수행의무의식별','중요한조정사항'}
 def names(keys):
  return list(dict.fromkeys(v for v in keys if v not in skip and re.search('[가-힣A-Za-z]',v)))
 up=names(across)
 return ' / '.join(up or names(left)[-1:])

def audit(j):
 facts,st,xml=scanx(j)
 scope=st['scope']
 target=st['TQA']
 note='3' if scope=='연결' else '5'
 sec=xml.partition('AASSOCNOTE="D-0-3-'+note+'-0"')[2].partition('AASSOCNOTE="D-0-3-')[0]
 assert sec
 allctx=set(re.findall('ACONTEXT="(CFY2026dTQA[^"]*)"',xml))
 for ctx in allctx:parse(ctx)
 contexts=[ctx for ctx in allctx if CON not in ctx]
 groups=defaultdict(list)
 for (i,c,axes),cells in facts.items():
  if c not in ('ifrs-full_Revenue','ifrs-full_RevenueFromContractsWithCustomers'):continue
  if not set(axes)&{SEG,PROD,'SegmentConsolidationItemsAxis'}:continue
  if set(axes)-{SEG,PROD,'SegmentConsolidationItemsAxis','PerformanceObligationsAxis'}:continue
  for t,k,a,dims in cells:
   tag=dict(dims)
   if a.get('ANEGATED')=='Y':raise ValueError(k)
   scale=10**(-int(a['ADECIMAL']))
   assert scale==SCALES[t.unit]
   value=t.cells[k].strip().replace(',','')
   val=-Decimal(value[1:-1]) if value.startswith('(') else Decimal(value)
   assert val*scale==int(val*scale)
   groups[i,c].append(dict(table=t.id,cell=k,name=title(t,k,dims),amount=int(val*scale),scale=scale,
                            axes=tag,context=a['ACONTEXT'],code=c))
 allgroups=[]
 for (i,c),rs in groups.items():
  if len(rs)<2:continue
  assert len({r['context'] for r in rs})==len(rs)
  axes={ax for r in rs for ax in r['axes']}
  t=next(v[0][0] for (n,code,_),v in facts.items() if i==n and c==code)
  if 'PerformanceObligationsAxis' in axes:kind='사업부×수행의무'
  elif PROD in axes or '품목별' in flat(t.pre[-150:]) or any('AnalysisOfRevenueFromContractsWithCustomers' in r['context'] for r in rs):kind='제품군'
  elif SEG in axes or any('ReportableSegmentsMember' in r['context'] for r in rs):kind='사업부'
  else:kind='검토'
  gap=sum(r['amount'] for r in rs)-target
  ok=2*abs(gap)<=sum(r['scale'] for r in rs)+1
  m=next(m for ix,m in enumerate(TABLES.finditer(xml),1) if ix==i)
  allgroups.append(dict(kind=kind,table=t.id,heading=t.pre[-85:],line=1+xml.count('\n',0,m.start()),
                        items=rs,gap=gap,ok=ok))
 return dict(**j,sha=sha256((ROOT/j['code']/(j['receipt']+'.xml')).read_bytes()).hexdigest(),
             scope=scope,total=target,note_tags=sec.count('ACONTEXT='),no_scope=len(contexts),
             axes=sorted({ax for _,_,axes in facts for ax in axes}),groups=allgroups)

if __name__=='__main__':
 result=[audit(j) for j in jobs]
 assert len(result)==len({j['code'] for j in result})==33
 raw=json.dumps(result,ensure_ascii=False,indent=2).encode()
 dest=OUT/'axis33'
 dest.mkdir(exist_ok=True)
 (dest/(sha256(raw).hexdigest()+'.json')).write_bytes(raw)
 with (dest/'companies.csv').open('w',encoding='utf-8-sig',newline='') as fh, (dest/'cells.csv').open('w',encoding='utf-8-sig',newline='') as ch:
  w=csv.writer(fh);u=csv.writer(ch)
  w.writerow(['종목코드','기업','범위','전사 누적 원','주석 ACONTEXT 수','사업부','제품군','사업부×수행의무','표','접수번호'])
  u.writerow(['기업','표','분류','공시 행','셀','이름','원화','표 구성합-전사 원','합계 검산','계정','컨텍스트'])
  for x in result:
   gs=x['groups']
   def status(k):
    subset=[g for g in gs if g['kind']==k]
    return '검산 통과' if any(g['ok'] for g in subset) else ('부분' if subset else '미확인')
   w.writerow([x['code'],x['name'],x['scope'],x['total'],x['note_tags'],*[status(k) for k in ['사업부','제품군','사업부×수행의무']],', '.join(g['table'] for g in gs),x['receipt']])
   if x['note_tags'] or gs or x['no_scope']:print(x['name'],x['note_tags'],x['no_scope'])
   for g in gs:
    print(g['table'],g['line'],g['kind'],g['gap'],g['ok'],[a['name'] for a in g['items']])
    for a in g['items']:u.writerow([x['name'],g['table'],g['kind'],g['line'],a['cell'],a['name'],a['amount'],g['gap'],g['ok'],a['code'],a['context']])
 print(sha256(raw).hexdigest())
