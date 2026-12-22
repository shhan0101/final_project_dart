"""Run from experiments/segments after offline extract to results/2026Q3/epic_check/current."""
import re, csv, json, sys, collections, html
from decimal import Decimal as D
from pathlib import Path
from functools import lru_cache
import openpyxl
import audit30 as au
root=Path('results/2026Q3')
out=root/'epic_check'
out.mkdir(exist_ok=True)
def read(f):return list(csv.DictReader((root/f).open(encoding='utf-8-sig')))
def dump(name,rows):
 with (out/name).open('w',encoding='utf-8-sig',newline='') as file:
  writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def load():
 data={}
 for f in sorted(Path('results/epic_excel').glob('??????.xlsx')):
  w=openpyxl.load_workbook(f,read_only=True,data_only=True)
  assert w['Cover']['D9'].value=='A'+f.stem,f
  rows=list(w['FS-Q'].values)
  cols={v.strftime('%Y%m'):j for j,v in enumerate(rows[6]) if hasattr(v,'strftime')}
  assert '백만원' in rows[6][1]
  data[f.stem]=[[r[1],*[r[cols[k]] if k in cols else None for k in ['202603','202606','202609']]] for r in rows]
  w.close()
 return data
if __name__=='__main__':
 d=load()
def parts(r):
 ns=[t[0] for t in r]
 if '사업부별 매출액' not in ns:return []
 active=True;out=[]
 for t in r[11:ns.index('매출총이익')]:
  n=t[0] or ''
  if n.startswith('(') and '신유통' not in n:active=n.replace(' ','') in ['(연결기준)','(신분류기준)','(사업부별)','(사업부문별)','(서비스별)']
  elif active and not n.startswith('-') and any(v!=None for v in t[1:]):out.append(t)
 return out

def num(x):
 return None if x is None or x=='' else int(D(str(x)))
def krw(x):
 return None if not isinstance(x,(int,float)) else round(D(str(x))*1000000)
def ytd(t):
 if t and all(krw(v)!=None for v in t[1:]):return sum(krw(v) for v in t[1:])
def diff(a,b):
 if a!=None and b!=None:return a-b
def verdict(a,b):
 if a is None or b is None:return '비교 불가'
 if a==b:return '일치'
 if abs(a-b)*1000<=abs(b):return '0.1% 이내'
 return '0.1% 초과'
def norm(n):
 n=re.sub(r'\s|㈜|\(주\)|\(구[^)]*\)|\(\*\d*\)','',n).lower()
 return re.sub(r'(사업부문|사업부|사업|부문)$','',n).rstrip('.')
alias={
 'CJ대한통운':{'택배':'O-NE(구 택배)'},'현대자동차':{'차량':'자동차부문'},
 '대상':{'소재':'소재산업'},'삼성전기':{'광학솔루션':'광학통신솔루션'},
 'GS리테일':{'수퍼마켓':'슈퍼'},'LG화학':{'LG에너지솔루션':'에너지솔루션'},
 'LG전자':{'Home Appliance Solution':'HS','Media Entertainment Solution':'MS','Vehicle Solution':'VS','Eco Solution':'ES','엘지이노텍㈜와 그 종속기업':'이노텍'},
 '미스토홀딩스':{'휠라부문':'FILA'},'SK이노베이션':{'E&S':'이엔에스'},
 '현대오토에버':{'차량용 S/W 부문':'차량용 SW 부문'},'HD현대중공업':{'엔진기계':'엔진'},
 '현대로템':{'RS 부문':'철도부문','EP 부문':'플랜트부문','AD&RH 부문':'방산부문'},
 '대한항공':{'호텔':'호텔ㆍ리무진사업'},'롯데지주':{'식품부문':'식품류'},
 '에스엘':{'램프부문':'LAMP PARTS 및 기타','전동화부문':'Electrification PARTS 및 기타'},
 '풍산':{'방위산업부문':'방위사업부문'},'에스오일':{'윤활부문':'윤활기유'},'S-Oil':{'윤활부문':'윤활기유'},
 '코오롱인더':{'산업자재':'산업자재군','화학':'화학소재군','패션':'패션군'},
 '한국가스공사':{'기타부문':'기타 (자원개발 등)'},'한국앤컴퍼니':{'축전지부문':'축전지사업'},
 'SK스퀘어':{'투자사업':'지주사업'},'포스코퓨처엠':{'에너지소재사업부':'에너지소재'},
 '한화에어로스페이스':{'항공우주부문':'항공우주'},'고려아연':{'폐기물처리 및 기타사업':'폐기물처리 등'},
 'SK':{n:n+' 계열' for n in ['SK이노베이션','SK텔레콤','SK스퀘어','SK네트웍스','SKC','SK 에코플랜트']}}
def match(company,n,p):
 target=alias.get(company,{}).get(n,n)
 rows=[t for t in p if norm(t[0])==norm(target) or (company in ('삼성전기','대한항공') and norm(t[0].split('(')[0])==norm(target))]
 if len(rows)==1:return rows[0],('별칭' if n!=target else '이름 정규화' if n!=rows[0][0] else '동일명')
 return None,'미매칭'
notes={'삼성전자':'XML 총매출에 내부거래 포함. 조정 −43,339,566백만원. 엑셀은 부문값이 1천억원 단위로 표시됨.',
'CJ대한통운':'원문 총매출과 내부거래 차감 후 금액이 다름. CL·글로벌·건설은 차감 후 엑셀과 일치.',
'삼성전기':'엑셀의 광학통신솔루션을 광학솔루션에 대응. 원문 누적액 확인.',
'LG화학':'엑셀은 총매출에 근접. 외부고객 매출 외 정부보조금 1,445,120백만원 별도. 공통 및 기타 ≠ 팜한농.',
'케이씨씨':'원문에 외부매출액 행 존재. 총매출을 선택한 코드 재검토.',
'삼성SDI':'원문에 정부보조금 310,667.833백만원 포함. 외부고객 수익 행과 구분 필요.',
'SK스퀘어':'원문 영업수익 933,724백만원. 엑셀 전사 매출과 부문합계 괴리. 지분법손익 등 범위 확인 필요.',
'두산':'원문에 중단영업 조정 존재. 과거 분기 재작성 여부 확인 필요.',
'코오롱인더':'공시 연결 누적과 엑셀 분기합 차이. 비교 범위 검토 필요.'}
def fact(v,attr):
 try:return int(au.amount(v)*D(10)**-int(attr['ADECIMAL']))
 except (ValueError,KeyError,ArithmeticError):return None
@lru_cache(maxsize=1)
def raw(receipt):
 s=au.xml({'receipt':receipt})
 return s,[m.start() for m in re.finditer('<TABLE ',s)]
def verify(rows,receipt):
 if not rows:return
 s,starts=raw(receipt)
 saved={}
 for t in rows:
  k,y,x=map(int,re.search(r'T(\d+):R(\d+)C(\d+)',t['cell_id']).groups())
  if k not in saved:
   pos=starts[k-1];saved[k]=au.rows(s[pos:s.index('</TABLE>',pos)])
  grid=saved[k];v,a=grid[y,x];ctx=a.get('ACONTEXT','');ac=a.get('ACODE')
  amt=fact(v,a)
  before=au.clean(s[max(0,starts[k-1]-1600):starts[k-1]]).replace(" ","")
  units=re.findall(r"단위[:：](백만원|천원|원|억원)",before)
  scale={'원':1,'천원':1000,'백만원':1000000,'억원':100000000}.get(units[-1] if units else '')
  t['tagvalue']=amt
  t['xml']=int(au.amount(v)*scale) if scale else None
  t['period_ok']=ctx.startswith('CFY2026dTQA_')
  def find(key,concept):
   if not key or not concept:return None
   values={fact(b,h) for b,h in grid.values() if h.get('ACONTEXT')==key and h.get('ACODE')==concept}
   if len(values)==1:return values.pop()
  if t['period_ok']:
   t['q']=find(ctx.replace('dTQA','dTQQ'),ac)
   if 'OperatingSegmentsMember_' in ctx:
    adj=find(ctx.replace('OperatingSegmentsMember_','EliminationOfIntersegmentAmountsMember_'),ac)
    if adj!=None and amt!=None and adj<=0:t['net_check']=amt+adj
   for (yy,xx),(b,h) in grid.items():
    if h.get('ACONTEXT')==ctx and re.search('외부(고객|매출|수익)', ''.join(grid.get((yy,j),('',))[0] for j in range(1,min(xx,4)))):
     if fact(b,h)!=None:t['ext_check']=fact(b,h)
def run(version,base):
 filings=read(base+'/filings.csv'); assert len(filings)==len(d)==200 and {a['code'] for a in filings}==set(d)
 by=collections.defaultdict(list)
 for t in read(base+'/segment_revenues.csv'):by[t['receipt']].append(t)
 extras={t['cell_id']:t for t in read(base+'/segment_weights.csv')} if version=='current' else {}
 firms=[]; details=[];unpaired=[]
 for a in filings:
  c=a['code']; name=a['company']; receipt=a['receipt']; r=d[c];rows=by[receipt]
  verify(rows,receipt)
  p=parts(r); available=[t for t in p if not re.search('조정|제거|내부거래|중단영업',t[0])]
  meta=dict(종목코드=c,기업=name,접수번호=receipt)
  used=set();company_rows=[]
  for t in rows:
   cell=t['cell_id']; seg=t['segment']; u=extras.get(cell,{})
   link,kind=match(name,seg,available)
   if link:used.add(link[0])
   epic=ytd(link); quarter=krw(link[-1]) if link else None
   amount=int(t['amount_krw']); gross=num(u.get('gross_krw'));ext=num(u.get('external_krw'))
   net=t.get('net_check');direct=t.get('ext_check')
   status=verdict(amount,epic)
   xml=t.get('xml')
   row=dict(**meta,사업부=seg,매출기준=t['basis'],코드누적=amount,원문셀=cell,원문환산=xml,태그환산=t['tagvalue'],누적태그=t['period_ok'],원문일치=xml==amount,
       에픽사업부=link[0] if link else '',매칭=kind,에픽3월=krw(link[1]) if link else None,에픽6월=krw(link[2]) if link else None,에픽9월=quarter,
       에픽누적=epic,차액=diff(amount,epic),판정=status,원문3개월=t.get('q'),분기판정=verdict(t.get('q'),quarter),
       총매출=gross,외부매출=ext,내부조정후후보=net,외부행후보=direct,다른기준근접='·'.join(n for n,num_ in [('총매출',gross),('내부조정후',net),('외부행',direct)] if status=='0.1% 초과' and verdict(num_,epic) in ['일치','0.1% 이내']))
   company_rows.append(row);details.append(row)
  for t in available:
   if t[0] not in used:unpaired.append(dict(**meta,에픽사업부=t[0],에픽9월=krw(t[-1]),에픽누적=ytd(t),사유='추출 미확정' if not rows else '대응 없음'))
  hits=[t for t in company_rows if t['에픽누적']!=None];ok=sum(t['판정']!='0.1% 초과' for t in hits)
  st=num(a['statement_krw']); ep=ytd(r[8]) if r[8][0]=='매출액' else None
  group=('추출 미확정' if not rows else '9월 자료 없음' if not r[6][-1] else '부문 대응 없음' if not hits else '차이 검토' if ok<len(hits) else '전체 근접' if len(hits)==len(rows)==len(available)==len(used) else '일부 근접')
  if rows and extras:
   weights=[extras[t['cell_id']] for t in rows]
   denom=sum(int(u['numerator_krw']) for u in weights)
   assert all(int(u['denominator_krw'])==denom and abs(D(u['segment_weight'])-D(u['numerator_krw'])/denom)<D('1e-10') for u in weights)
  risks=[]
  for field in ['내부조정후후보','외부행후보']:
   vals=[z[field] for z in company_rows]
   if vals and all(v!=None for v in vals) and any(z[field]!=z['코드누적'] for z in company_rows):
    risks.append(field+(' 검산 통과' if st and abs(sum(vals)-st)<=sum(int(t['scale']) for t in rows) else ' 합계 검토'))
  firms.append(dict(**meta,기준점검=' / '.join(risks),상태=group,추출건수=len(rows),에픽후보=len(available),비교=len(hits),근접=ok,코드전사=st,에픽전사=ep,전사차액=diff(st,ep),전사판정=verdict(st,ep),비고=notes.get(name,'') or (a['reason'] if not rows else '')))
 for label,table in [('companies',firms),('segments',details),('unpaired',unpaired)]:dump(version+'_'+label+'.csv',table)
 print(version,collections.Counter(a['상태'] for a in firms),sum(a['비교']>0 for a in firms),collections.Counter(a['전사판정'] for a in firms))
 for k in ['판정','분기판정','누적태그','원문일치','다른기준근접']:print(k,collections.Counter(t[k] for t in details))
 return firms,details,unpaired
if __name__=='__main__':
 old=run('first','kospi200')
 now=run('current','epic_check/current')
def money(v):
 if v is None:return '—'
 return f'{D(v)/1000000:,.6f}'.rstrip('0').rstrip('.')
def pct(a,b):
 if a is None or not b:return '—'
 return f'{100*(a-b)/abs(b):+.3f}%'
def render(batch,old=False):
 firms,segments,unused=batch
 esc=html.escape
 page=[]
 for a in sorted(firms,key=lambda r:('검산 통과' not in r['기준점검'],not r['비고'],r['상태']!='차이 검토',r['기업'])):
  code=a['종목코드'];name=esc(a['기업']); state=a['상태']; flag=a['기준점검']
  color='red' if flag or state=='차이 검토' else 'green' if '근접' in state else ''
  sample=' '.join(key for key,group in groups.items() if code in group)
  section=f"""<details data-status="{state}" data-review="{int(bool(flag))}" data-sample="{sample}"><summary><b>{name} <small>{code}</small></b><strong class="{color}">{state}</strong><span>{a['근접']} / {a['비교']} 부문 근접</span><span>{flag.replace('후보',' ') or '전사 '+a['전사판정']}</span></summary>
  <article><p>전사 누적　DART {money(a['코드전사'])}　에픽 {money(a['에픽전사'])}　차이 {money(a['전사차액'])} 백만원</p>
  <p>{esc(a['비고'])}</p><p><a href="../../epic_excel/{code}.xlsx">에픽 엑셀</a>　<a href="../../../../../data/legacy_input/{a['접수번호']}/{a['접수번호']}.xml">DART 원문 XML</a>　{a['접수번호']}　{sample}</p>"""
  rows=[t for t in segments if t['종목코드']==code]
  if rows:
   section+='<div><table><tr><th>코드 부문 / 기준</th><th>에픽 부문</th><th>코드 누적</th><th>에픽 누적</th><th>차이율</th><th>원문 3개월</th><th>에픽 9월</th><th>검토 후보 누적</th><th>원문 셀</th></tr>'
   for t in rows:
    opts=' '.join(label+' '+money(t[key]) for key,label in [('내부조정후후보','차감 후'),('외부행후보','외부'),('총매출','총액')] if t[key]!=None and t[key]!=t['코드누적'])
    section+=f"""<tr><td>{esc(t['사업부'])}<small>{esc(t['매출기준'])}</small></td><td>{esc(t['에픽사업부']) or '—'}<small>{t['매칭']}</small></td><td>{money(t['코드누적'])}</td><td>{money(t['에픽누적'])}</td><td class="{'red' if t['판정']=='0.1% 초과' else ''}">{pct(t['코드누적'],t['에픽누적'])}</td><td>{money(t['원문3개월'])}</td><td>{money(t['에픽9월'])}</td><td>{opts or '—'}</td><td>{t['원문셀'].split(':',1)[1]}</td></tr>"""
   section+='</table></div>'
  rest=[esc(t['에픽사업부'])+' '+money(t['에픽누적']) for t in unused if t['종목코드']==code]
  if rest:section+='<p>미대응 에픽 누적　'+' · '.join(rest)+'</p>'
  page.append(section+'</article></details>')
 return ''.join(page)
groups={'최초30':{r['code'] for r in au.sample},'가정답50':{r['code'] for r in csv.DictReader(Path('kospi200/answer50/sample.csv').open(encoding='utf-8-sig'))}}
def brief(batch):
 firms,segments,_=batch
 return (f"{sum(bool(t['추출건수']) for t in firms)}개사 중 {sum(bool(t['비교']) for t in firms)}개사 "
         f"{sum(t['비교'] for t in firms)}개 부문을 대응했고 {sum(t['근접'] for t in firms)}개가 차이 0.1% 이내입니다.")
if __name__=='__main__':
 for batch in (now,old):
  assert all(t["원문일치"] for t in batch[1]), "원문 셀 불일치 확인 필요"
 n_review=sum('검산 통과' in t['기준점검'] for t in now[0])
 header="""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>사업부별 매출 대조 · 2026.09</title>
 <style>body{background:#f2f5f7;color:#163148;font:15px/1.55 'Malgun Gothic',sans-serif;margin:3% auto;width:94%;max-width:1440px}h1{letter-spacing:-1px}nav,summary{display:flex;gap:12px;align-items:center;flex-wrap:wrap}nav{background:#15334b;padding:16px;color:white;position:sticky;top:0;z-index:1}select,input{font:inherit;padding:6px;border:0;border-radius:4px;max-width:100%}details{background:white;margin:5px 0;border:1px solid #dde6ec}summary{cursor:pointer;padding:12px}summary:before{content:'+'}details[open] summary:before{content:'−'}summary>*{flex:1;min-width:146px}article{padding:2px 18px 18px}article div{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{white-space:nowrap;padding:8px;text-align:right;border-bottom:1px solid #dde6ec;font-size:13px}th{background:#e7eff5}td:nth-child(-n+2){text-align:left}small{display:block;color:#597386}summary small{display:inline}.red{color:#b73a21}.green,a{color:#006b63}p{margin:9px 0}aside{padding:15px;background:#e2edf2;margin:15px 0}</style>
 <h1>사업부별 매출 대조　2026.09</h1>
 <p>코스피200 · 금액 단위 백만원 · 차이율 = (코드 − 에픽) ÷ |에픽| · 표를 누르면 세부 금액과 원본 링크가 열립니다.</p>
 <aside>현재 추출 125개사 중 69개사 207개 부문을 대응했고 150개가 차이 0.1% 이내입니다. 최초 저장본은 95개사 중 45개사 135개 부문을 대응했고 104개가 0.1% 이내입니다.
 <br>두 버전 모두 XML의 선택 셀과 표 단위를 대조했습니다. 셀 값 일치는 매출 기준이나 사업부 선택의 타당성까지 보장하지 않습니다. 현재 결과에서 """+str(n_review)+"""개사는 외부매출 우선 기준 재검토가 필요합니다.</aside>
 <p>에픽 FS-Q의 3·6·9월을 더해 누적을 구하고 한 분기라도 누락되면 비교에서 제외했습니다. 9월 단독은 같은 원문 표의 동일 계정·부문에서 3개월 태그를 찾은 경우만 표시합니다. — 는 미확인입니다.</p>
 <p>부문명은 기업별 별칭과 공백·접미사 정규화로 연결했습니다. 이름이 같아도 범위가 다를 수 있습니다. 지역·공장·하위 제품·조정 행 등은 대응에서 제외했습니다. 전체 근접은 양쪽 비교 후보가 모두 대응하고 0.1% 이내일 때, 일부 근접은 대응한 부분만 기준 이내일 때입니다. 기준점검은 외부행 또는 동일 부문의 제거 금액을 반영한 합계와 전사 차이가 각 셀 표시 단위 합 이하인지 확인한 결과입니다.</p>
 <nav><select id="ver"><option>현재 코드</option><option>최초 200개사 저장본</option></select><select id="sample"><option value="">전체 표본</option><option>최초30</option><option>가정답50</option></select><select id="status"><option value="">모든 상태</option><option>기준점검</option><option>차이 검토</option><option>전체 근접</option><option>일부 근접</option><option>추출 미확정</option><option>부문 대응 없음</option><option>9월 자료 없음</option></select><input id="query" placeholder="기업명 · 코드 · 사업부"><span id="count"></span></nav>"""
 footer="""<script>
 const el=id=>document.getElementById(id);
 function filterRows(){let n=0; const s=el('status').value;
 document.querySelectorAll('main').forEach((m,i)=>{m.hidden=i!==el('ver').selectedIndex;
 if(!m.hidden)m.querySelectorAll('details').forEach(d=>{d.hidden=!(d.dataset.sample.includes(el('sample').value)&&(!s||(s==='기준점검'?d.dataset.review==='1':s===d.dataset.status))&&d.textContent.toLowerCase().includes(el('query').value.trim().toLowerCase()));if(!d.hidden)n++})});
 el('count').textContent=n+'개사'}
 document.addEventListener('input',filterRows);filterRows()</script></html>"""
 (out/'index.html').write_text(header+'<main>'+render(now)+'</main><main hidden>'+render(old,True)+'</main>'+footer,encoding='utf8')

