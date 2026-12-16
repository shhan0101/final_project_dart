from theme_batch import *
from theme_single_db import connect,version
import psycopg
src=Path('results/supabase_etf_20261214')
def export(name,rows):
 with (batch/name).open('w',encoding='utf-8-sig',newline='') as file:
  w=csv.DictWriter(file,fieldnames=list(rows[0]))
  w.writeheader()
  w.writerows(rows)

def prepare():
 companies=read(src/'companies.csv')
 scope=read('results/etf_theme_scope_2026Q3.csv')
 rows=read('results/etf_theme_input_2026Q3.csv')
 fin={r['id']:r for r in read(src/'company_financials.csv')}
 epic={r['id']:r for r in read(src/'business_segments.csv') if r['segment_type']=='segment'}
 filings={r['company_code']:r for r in read(src/'dart_filings.csv')}
 old={r['segment_id']:r for r in read(out/'single'/'segment_themes.csv')}
 previous={r['segment_id']:r for r in read(batch/'matches.csv')} if (batch/'matches.csv').exists() else {}
 docs={}
 seq=collections.Counter()
 segments=[];pred=[];report=[];cohort=[]
 parents={};used_filings={}
 ids={}
 for x in rows:
  c=x['company_code']
  if x['source']=='EPIC':
   sid=x['source_path'] if x['is_fallback']=='0' else x['evidence']
   seg=epic[sid]
   assert seg['segment_name']==x['segment_name'] and seg['segment_revenue']==x['segment_revenue']
   fid=seg['financial_id']
   parent=fin[fid]
   assert parent['period']==x['source_period'] and parent['company_code']==c
   if x['is_fallback']=='0' and c in filings:
    assert filings[c]['receipt_no']==current[c]
    used_filings[c]=filings[c]
    parent['receipt_no']=current[c]
  else:
   period='2026-H1' if x['period_basis']=='상반기 누적' else '2026-03'
   fid=f"{x['source']}-{c}-{period}"
   parent=dict.fromkeys(next(iter(fin.values())),'')
   parent.update(id=fid,company_code=c,period=period,scope='UNKNOWN',source=x['source'],source_file=x['source_path'],sheet='II. 사업의 내용',source_column=x['period_basis'],balance_status='SEGMENTS_ONLY')
   if x['source']=='DART':
    n=x['source_path'].split('rcpNo=')[-1]
    assert re.fullmatch('[0-9]{14}',n)
    used_filings[c]=dict(receipt_no=n,company_code=c,report_period=period,published_at='',dart_url=x['source_path'],verification_status='TABLE_CHECKED')
    parent['receipt_no']=n
   sid=fid+'-'+hashlib.sha256(x['source_cell'].encode()).hexdigest()[:12]
   seg=dict.fromkeys(next(iter(epic.values())),'')
   seg.update(id=sid,financial_id=fid,segment_name=x['segment_name'],section='II. 사업의 내용',segment_type='segment',segment_revenue=x['segment_revenue'],verification_status='TABLE_CHECKED',source_cell=x['source_cell'],evidence=x['evidence'])
  parents[fid]=parent
  ids[c]=fid
  segments.append(seg)
  tag=x['single_theme']
  ref=f"{x['source']} {c} {x['source_period']} {x['period_basis']} {x['source_cell']} {x['segment_name']}"
  if '기타' in norm(x['segment_name']):
   tag='기타'
   origin='기타 고정'
   result=dict(segment_id=sid,theme_name=tag,relation='unknown',reason='사업부명에 기타 포함',evidence=ref,model_version=version)
   prior=previous.get(sid)
   if prior and prior['theme_name']==tag and prior['model_version']==version and prior['segment_name']==x['segment_name'] and prior['segment_revenue']==x['segment_revenue']:
    result={k:prior[k] for k in result}
  elif sid in old:
   result=old[sid]
   assert tag==result['theme_name']
   origin='기존 단일 매칭'
  else:
   if tag:
    assert tag=='금융'
    rel='direct'
    why=x['match_basis']
    evidence=ref+'\n'+why
    origin='금융 고정'
   else:
    if c not in docs:
     docs[c]=json.loads((batch/'single'/(c+'.json')).read_text(encoding='utf8'))
     docs[c]['rows']=[i for i in docs[c]['rows'] if '기타' not in norm(i['source']['segment_name'])]
     assert docs[c]['code']==c and [i['source'] for i in docs[c]['rows']]==pending[c]
    doc=docs[c]
    a=doc['rows'][seq[c]]
    seq[c]+=1
    assert a['source']==x and len(a['themes'])==1
    tag,rel,why,keys=a['themes'][0]
    origin=doc['receipt']
    ev=['#'+k+' '+doc['blocks'][k][0]+'\n'+doc['blocks'][k][2] for k in dict.fromkeys(keys)]
    evidence='\n'.join([ref,origin]+(ev or ['인용 근거 없음']))
    assert tag=='기타' or (keys and rel in ('direct','partial'))
    assert '기타' not in norm(x['segment_name']) or tag=='기타'
   result=dict(segment_id=sid,theme_name=tag,relation=rel,reason=why,evidence=evidence,model_version=version)
  assert tag in themes and result['reason'] and result['evidence']
  pred.append(result)
  report.append(dict(company_code=c,company_name=x['company_name'],source_period=x['source_period'],period_basis=x['period_basis'],is_fallback=x['is_fallback'],segment_name=x['segment_name'],segment_revenue=x['segment_revenue'],origin=origin,**result))
 assert set(docs)==set(pending) and sum(seq.values())==sum(map(len,pending.values())) and len(set(ids.values()))==686
 assert len(segments)==len({s['id'] for s in segments})==2337 and len(old)==177
 for r in scope:
  c=r['company_code']
  count=int(r['segment_count'])+int(r['fallback_count'])
  cohort.append(dict(target_period='2026-09',company_code=c,model_version=version,financial_id=ids.get(c,''),source_period=r['source_period'],period_basis=r['period_basis'],segment_count=count,company_theme=r['company_theme_fallback'],basis=r['finance_rule'] or ('이전 매출 사용' if int(r['fallback_count']) else '당분기 매출' if count else r['status'])))
 assert len(cohort)==765 and all(x['financial_id'] or x['company_theme'] for x in cohort)
 export('matches.csv',report)
 export('scope.csv',cohort)
 print(collections.Counter(x['theme_name'] for x in pred))
 return dict(companies=companies,dart_filings=list(used_filings.values()),company_financials=list(parents.values()),business_segments=segments,segment_themes=pred,etf_theme_scope=cohort)

ddl="""create table if not exists financial.etf_theme_scope(
 target_period text not null, company_code text not null references financial.companies(company_code),
 model_version text not null, financial_id text references financial.company_financials(id),
 source_period text, period_basis text, segment_count integer not null,
 company_theme text, basis text not null,
 primary key(target_period,company_code,model_version),
 check ((segment_count>0 and financial_id is not null) or
 (segment_count=0 and company_theme is not null and financial_id is null)))"""
def verify(db,data):
 actual=db.execute("""select segment_id,theme_name,relation,reason,evidence,model_version
 from financial.segment_themes where model_version=%s""",(version,)).fetchall()
 assert sorted(actual)==sorted(tuple(r.values()) for r in data['segment_themes']), 'tag mismatch'
 got=db.execute("""select a.company_code,a.company_theme,a.segment_count,count(t.segment_id),a.source_period,
 count(distinct t.segment_id),count(*) filter(where case when regexp_replace(s.segment_name,'[^가-힣A-Za-z0-9]','','g') like '%%기타%%' then t.theme_name<>'기타' else a.company_theme='금융' and t.theme_name<>'금융' end)
 from financial.etf_theme_scope a left join financial.company_financials f on a.financial_id=f.id and a.company_code=f.company_code
 left join financial.business_segments s on s.financial_id=f.id
 left join financial.segment_themes t on t.segment_id=s.id and t.model_version=a.model_version
 where a.target_period='2026-09' and a.model_version=%s group by 1,2,3,5""",(version,)).fetchall()
 assert len(got)==765 and all(a==b==d and not e for _,_,a,b,_,d,e in got)
 print('Verified',len(got),len(actual),collections.Counter(t for _,t,n,*_ in got if n==0),flush=True)

def upload(data):
 with connect() as db:
  db.execute("set local lock_timeout='5s'")
  db.execute(ddl)
  for table,rows in data.items():
   cols=','.join(rows[0])
   db.execute(f'create temp table stage_{table} on commit drop as select {cols} from financial.{table} with no data')
   with db.cursor() as cur:
    with cur.copy(f'copy stage_{table} ({cols}) from stdin') as cp:
     for row in rows:cp.write_row([row[k] if row[k]!='' else None for k in rows[0]])
   result=db.execute(f'insert into financial.{table} ({cols}) select {cols} from stage_{table} on conflict do nothing')
   print(table,result.rowcount,flush=True)
   diff=db.execute(f'select count(*) from (select {cols} from stage_{table} except select {cols} from financial.{table}) a').fetchone()[0]
   if diff:raise ValueError((table,diff))
  verify(db,data)
 with connect() as db:
  db.execute('set transaction read only')
  verify(db,data)
if __name__=='__main__':
 data=prepare()
 print({k:len(v) for k,v in data.items()})
 if '--upload' in sys.argv:
  try:upload(data)
  except psycopg.Error as e:raise SystemExit((e.sqlstate,e.diag.message_primary)) from None


