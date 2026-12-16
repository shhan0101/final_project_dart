import prior_kind as k
from prior_kind import client,u,re,Path,json,read,concurrent,time
k.root=Path('results/theme765')
k.root.mkdir(exist_ok=True)
wanted={r['company_code']:r['company_name'] for r in read('results/etf_theme_scope_2026Q3.csv') if r['status']=='공시 수집 필요'}
dest=k.root/'kind.json'
found=json.loads(dest.read_text(encoding='utf8')) if dest.exists() else {}
def work(n):
 for j in range(3):
  try:
   k.download(n)
   return
  except k.httpx.HTTPError:time.sleep(2+j)
 print('failed',n,flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(5) as pool:
  jobs=[pool.submit(work,n) for n in found.values()]
  for day in [16,13,12,11,10,9,6,5,4,3,2,17,18,19,20,23,24,25,26,27,30]:
   if wanted.keys()<=found.keys():break
   for page in [1,2,3]:
    r=client.post(u,headers={'Referer':u+'?method=searchTodayDisclosureMain'},data=dict(method='searchTodayDisclosureSub',forward='todaydisclosure_sub',selDate=f'2026-11-{day:02}',currentPageSize='3000',pageIndex=str(page),marketType='',orderMode='0',orderStat='D'))
    rows=re.findall(r'<tr[^>]*>(.*?)</tr>',r.text,re.S)
    for x in rows:
     if "title='분기보고서" not in x or '2026.09' not in x:continue
     m=re.search(r"companysummary_open\('(\w+)'",x)
     a=re.search(r"openDisclsViewer\('(\d+)'",x)
     if m and a and (c:=m[1]+'0') in wanted and c not in found:
      found[c]='K'+a[1]
      jobs.append(pool.submit(work,found[c]))
    if len(rows)<3000:break
   dest.write_text(json.dumps(found),encoding='utf8')
   print(day,len(found),flush=True)
  for j in jobs:j.result()
 print('html',len(list(k.root.glob('K*.html'))))
