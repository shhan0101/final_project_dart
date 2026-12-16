"""Build a reviewable prior-period overlay. Never change current-quarter revenue."""
from prior_extract import *
src=Path('results/supabase_etf_20261214')
finance={(r['company_code'],r['period']):r for r in read(src/'company_financials.csv')}
epic=collections.defaultdict(lambda:collections.defaultdict(list))
for r in read(src/'business_segments.csv'):
 c,period=r['financial_id'][5:11],r['financial_id'][12:]
 if c in missing and re.fullmatch(r'\d{4}-(03|06|09|12)',period) and period<'2026-09' and r['segment_type']=='segment':
  epic[c][period].append(r)
def revenue(c,p):
 r=finance.get((c,p),{})
 return int(r.get('revenue') or r.get('operating_revenue') or 0)
def number(v):
 return Decimal(v.strip().replace(',','').replace(' ','') or '0') if v.strip()!='-' else Decimal(0)
def link(n):
 return ('https://kind.krx.co.kr/common/disclsviewer.do?method=search&acptno='+n[1:] if n.startswith('K') else api+'/dsaf001/main.do?rcpNo='+n) if n else ''
def validate(c,n):
 p=extract/(n+'.json')
 if not n or not (root/(n+'.html')).exists():return [],'원문 미확보'
 if not p.exists():return [],'대상 표 미확인'
 a=json.loads(p.read_text(encoding='utf8'))
 rows=a['rows']
 if not rows:return [],'구성표 미확인'
 unit={'원':1,'천원':1000,'백만원':1000000,'억원':100000000}.get(a['unit'])
 if not unit:return [],'단위 미확인'
 try:
  total=number(a['total'])
  amounts=[number(r['amount']) for r in rows]
 except ArithmeticError:return [],'금액 형식 확인'
 if min(amounts)<0 or total<=0 or abs(sum(amounts)-total)>len(rows)/2:return [],'행 합계 불일치'
 q1=n.startswith('K202605')
 fin=[revenue(c,p) for p in (('2026-03',) if q1 else ('2026-03','2026-06'))]
 if not all(fin) or abs(total*unit-sum(fin))>max(unit*2,sum(fin)//1000):return [],'상반기 전사 매출 대조 필요'
 for k,(_,h,b,lines) in sorted(tables(n).items(),key=lambda x:x[0]!=a['t']):
  if a['unit'] not in norm(b+' '.join(lines[0])) or not any(a['total'] in l for l in lines):continue
  used=set()
  out=[]
  for r,amt in zip(rows,amounts):
   possible=[i for i,l in enumerate(lines) if r['amount'] in l and i not in used]
   if not possible:break
   i=r['r'] if r['r'] in possible else possible[0]
   used.add(i)
   if amt:
    label=r['name']
    if q1:
     label={('오리온','0',4):'제과부문',('에이팩트','10',4):'패키징',
            ('비엠티','35',10):'제품 기타',('비엠티','35',16):'기타'}.get((missing[c],k,i),label)
    else:
     # Restore merged row headings in the reviewed H1 tables.
     label={('에스오에스랩','13',7):'모빌리티',('에스오에스랩','13',14):'인프라',
            ('스튜디오미르','21',3):'총괄제작',('스튜디오미르','21',6):'일반제작',
            ('쿠콘','15',1):'데이터'}.get((missing[c],k,i),label)
     if missing[c]=='아스플로' and k=='17' and i<12:label=('제품 ' if i<8 else '상품 ')+label
    if norm(label) in ('합계','소계','총계'):break
    out.append([c,missing[c],('2026-03' if q1 else '2026-06'),('분기' if q1 else '상반기 누적'),label,int(amt*unit),'KIND' if n.startswith('K') else 'DART',link(n),f'II {h} 표 {int(k)+1} 행 {i+1}',' | '.join(lines[i])])
  else:
   if out:return out,'금액 대조 통과'
 return [],'원문 행 대조 필요'
def write(path,header,rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f)
  w.writerow(header.split())
  w.writerows(rows)
if __name__=='__main__':
 overlay=[]
 audit=[]
 for c,company in missing.items():
  n=idx.get(c,('','',''))[2]
  rows,reason=validate(c,n)
  earlier=q1idx.get(c,('','',''))[2]
  q1reason=''
  if not rows and earlier:
   rows,q1reason=validate(c,earlier)
  for period in sorted(epic[c],reverse=True):
   if rows and period<rows[0][2]:break
   prev=epic[c][period]
   if not all(r['segment_revenue'] and int(r['segment_revenue'])>=0 for r in prev):continue
   rows=[[c,company,period,'분기',r['segment_name'],int(r['segment_revenue']),'EPIC',finance[c,period]['source_file'],r['source_cell'],r['id']] for r in prev if int(r['segment_revenue'])]
   if rows:break
  overlay.extend(rows)
  audit.append([c,company,len(rows),rows[0][2] if rows else '',rows[0][6] if rows else '',reason,link(n),revenue(c,'2026-06') or '',q1reason,link(earlier)])
 assert len(audit)==146 and all(r[2]<'2026-09' and r[5]>0 for r in overlay)
 write(root/'fallback_segments.csv','company_code company_name source_period period_basis segment_name segment_revenue source source_path source_cell evidence',overlay)
 write(root/'audit.csv','company_code company_name fallback_count source_period source report_check report_url reference_company_revenue_2026Q2 q1_check q1_url',audit)
 print(collections.Counter(r[5] for r in audit),len(overlay))
 for c in dict.fromkeys(r[0] for r in overlay):
  print(missing[c],','.join(r[4] for r in overlay if r[0]==c)[:60])
