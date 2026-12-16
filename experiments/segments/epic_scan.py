from pathlib import Path
import json,re,csv,collections
import audit30 as au
from run import compact,amount
from collect import table
from q3_segments import PREFIX
D=Path("results/2026Q3/epic_check")
def read(name):return list(csv.DictReader((D/name).open(encoding='utf-8-sig')))
def gather(a):
 s=au.xml({'receipt':a['접수번호']})
 lo=s.find('AASSOCNOTE="D-0-3-3-0"');hi=s.find('AASSOCNOTE="D-0-3-4-0"',lo)
 start=s.find('AASSOCNOTE="D-0-3-2-0"')
 main=0; res=[]
 titles=list(re.finditer(r'<TITLE\b[^>]*>([^<]+)</TITLE>',s))
 for k,m in enumerate(re.finditer('<TABLE ',s),1):
  p=m.start()
  if p>hi:break
  raw=s[p:s.find('</TABLE>',p)]
  note=p>lo
  if not note and p>start and start!=-1:
   if not main and 'ifrs-full_Revenue"' in raw and '누적' in raw:
    for v,h in au.rows(raw).values():
     if h.get('ACODE')=='ifrs-full_Revenue' and h.get('ACONTEXT')==PREFIX:
      main=int(amount(v)*10**(-int(h['ADECIMAL'])));break
   continue
  title=next((t[1] for t in reversed(titles) if t.start()<p),'')
  if not note and not re.search('주요제품|매출및수주|매출실적|주요상품|매출현황',compact(title)):continue
  if not re.search('매출|수익|영업수입|판매액|영업수익',raw):continue
  if note and 'CFY2026dTQA' not in raw and not re.search('부문|제품별|품목별',raw):continue
  prev=s[max(p-1200,0):p]
  if note and not re.search('부문|영업수입|제품|SegmentsAxis|ProductsAndServices|재화|유형별|품목|서비스|상품|용역|고객과의계약',compact(prev[-490:]+raw)):continue
  t=table(k,raw,prev)
  if not t.scale:continue
  selected=[]
  for i,r in enumerate(t.grid):
   row=[]
   for j,u in enumerate(r):
    v=t.cells.get(u,''); h=t.attrs.get(u,{}); ctx=h.get('ACONTEXT','')
    if ctx.startswith(PREFIX+'_') and not re.search('Geograph|Countries|TransferOf|TimingOf|TimeOf|PlaceOf|BreakdownOfRevenueByGeographical',ctx,re.I):
     try:val=int(amount(v)*t.scale)
     except ValueError:continue
     if re.search('Revenue|Sales|Income',h.get('ACODE',''),re.I) and not re.search('Cost|Finance|OperatingIncomeLoss|Expense|Interest|Grant|Tax',h.get('ACODE','')) or re.search('매출액|외부고객|영업수익',compact(''.join(t.cells.get(x,'') for x in r[:2]))):
      row.append([u,j,val,h.get('ACODE',''),ctx[len(PREFIX)+1:]])
   if row:selected.append([i,row])
  grid=[[t.cells.get(u,'')[:90] for u in r] for r in t.grid]
  if not selected and note and not re.search('부문|품목|제품|재화|용역',compact(t.preceding+''.join(t.cells.values()))):continue
  res.append(dict(k=k,n=note,p=t.preceding[-120:],title=title,u=t.scale,g=grid,r=selected))
 return dict(main=main,t=res)
if __name__=='__main__':
 rows=read('current_companies.csv')
 data={a['종목코드']:gather(a) for a in rows}
 (D/'scan.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
 print(len(data),sum(bool(a['main'])for a in data.values()))

