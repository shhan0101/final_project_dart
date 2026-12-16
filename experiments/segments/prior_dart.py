from theme50 import *
import httpx, time,datetime
from lxml import html as lh
from urllib.parse import urlencode
root=Path('results/prior2026')
root.mkdir(exist_ok=True)
missing={r['company_code']:r['company_name'] for r in read('results/supabase_etf_20261214/companies.csv') if not segs.get(r['company_code']) and r['has_workbook'].lower()!='false'}
def name(v):return norm(v.split('(Reg')[0].replace('㈜','').replace('(주)',''))
corp={name(r['name']):r['company_code'] for r in read('results/etf_20261214_match.csv') if r['company_code'] in missing}
corp.update({name(v):k for k,v in missing.items()})
bycik={r['cik']:r['company_code'] for r in read('results/etf_20261214_match.csv') if r['cik'] and r['company_code'] in missing}
api='https://dart.fss.or.kr'
def get(url):
 for i in range(3):
  time.sleep(.22+i)
  try:
   r=client.get(api+url);r.raise_for_status()
   return r.content.decode('utf8')
  except httpx.HTTPError:
   if i==2:raise
def listing(day,p):
 s=get(f'/dsac001/mainAll.do?selectDate=2026.08.{day:02}&currentPage={p}')
 pages=re.search(r'class="pageInfo">\[\d+/(\d+)',s)
 out=[]
 for row in re.findall('<tr[^>]*>(.*?)</tr>',s,re.S|re.I):
  if '반기보고서' not in row or '2026.06' not in row:continue
  a=re.search(r"openCorpInfoNew\('(\d+)'[^>]+>(.*?)</a>",row,re.S)
  b=re.search(r'rcpNo=(\d{14})',row)
  if a and b:out.append([a[1],clean(a[2]),b[1]])
 return int(pages[1]) if pages else 1,out
def doc(item):
 code,r=item;n=r[2]
 path=root/(n+'.html')
 if path.exists():return
 s=get('/dsaf001/main.do?rcpNo='+n)
 for block in s.split('var node1 =')[1:]:
  a=dict(re.findall(r"""node1\['(\w+)'\]\s*=\s*"([^"]*)";""",block))
  if not re.match(r'(ii|ⅱ)사업의내용',re.sub(r'[\s.]','',a.get('text','')).lower()):continue
  url='/report/viewer.do?'+urlencode({k:a[k] for k in ['rcpNo','dcmNo','eleId','offset','length','dtd']})
  text=get(url)
  if '사업의내용' in norm(text.replace(' ','')[:3000]) or '사업의 내용' in text[:3000]:
   path.write_text(text,encoding='utf8')
  return
if __name__=='__main__':
 client=httpx.Client(timeout=20,follow_redirects=True)
 found={}
 with concurrent.futures.ThreadPoolExecutor(3) as pool:
  for day in [31,28,27,26,25,24,21,20,19,18,14,13,12,11,10,7,6,5,4,3]:
   p=root/f'list{day}.json'
   if not p.exists():
    total,rows=listing(day,1)
    for _,extra in pool.map(lambda i:listing(day,i),range(2,total+1)):rows.extend(extra)
    p.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
   for r in json.loads(p.read_text(encoding='utf8')):
    code=bycik.get(r[0]) or corp.get(name(r[1]))
    if code and code not in found:found[code]=r
   (root/'index.json').write_text(json.dumps(found,ensure_ascii=False),encoding='utf8')
   print(day,len(found),flush=True)
  jobs=[pool.submit(doc,item) for item in found.items()]
  for job in jobs:
   if job.exception():print(type(job.exception()).__name__,flush=True)
 print('files',len(list(root.glob('*.html'))))
