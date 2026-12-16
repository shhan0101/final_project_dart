from prior_dart import *
dart=json.loads((root/'index.json').read_text(encoding='utf8'))
wanted={c for c in missing if c not in dart or not (root/(dart[c][2]+'.html')).exists()}
q1='--q1' in sys.argv
if q1:
 wanted={r['company_code'] for r in read(root/'audit.csv') if not int(r['fallback_count']) or r['source_period']<'2026-03'}
dest=root/('kind_q1.json' if q1 else 'kind.json')
found=json.loads(dest.read_text(encoding='utf8')) if dest.exists() else {}
u='https://kind.krx.co.kr/disclosure/todaydisclosure.do'
v='https://kind.krx.co.kr/common/disclsviewer.do?method='
client=httpx.Client(timeout=35,follow_redirects=True)
def download(n):
 p=root/(n+'.html')
 if p.exists():return
 s=client.get(v+'search&acptno='+n[1:]).text
 d=re.search(r"""<option\s+value=['"](\d+)\|[^>]+selected""",s,re.I)
 if not d:return
 a=client.get(v+'searchContents&docNo='+d[1]).text
 url=re.search(r"https://kind.krx.co.kr/external/[^']+/1101"+('4' if n.startswith('K202611') else '[23]')+r"\.htm",a)
 if not url:return
 body=client.get(url[0]).text
 start=re.search(r'(?:II|Ⅱ)\s*\.\s*사업의\s*내용',body)
 if not start:return
 body=body[start.start():]
 end=re.search(r'(?:III|Ⅲ)\s*\.\s*재무에\s*관한',body)
 if end:p.write_text(body[:end.start()],encoding='utf8')
if __name__=='__main__':
 month='05' if q1 else '08'
 for day in ([15,14,13,12,11,8,7,6,4,18,19,20] if q1 else [14,13,12,11,10,7,6,5,4,3,18,19,20,21,24,25,26,27,28,31]):
  if wanted<=found.keys():break
  for page in [1,2]:
   r=client.post(u,headers={'Referer':u+'?method=searchTodayDisclosureMain'},data=dict(method='searchTodayDisclosureSub',forward='todaydisclosure_sub',selDate=f'2026-{month}-{day:02}',currentPageSize='3000',pageIndex=str(page),marketType='',orderMode='0',orderStat='D'))
   rows=re.findall(r'<tr[^>]*>(.*?)</tr>',r.text,re.S)
   for x in rows:
    if ("title='분기보고서" if q1 else "title='반기보고서") not in x or ('2026.03' if q1 else '2026.06') not in x:continue
    m=re.search(r"companysummary_open\('(\w+)'",x)
    a=re.search(r"openDisclsViewer\('(\d+)'",x)
    if m and a and (c:=m[1]+'0') in wanted and c not in found:found[c]=['',missing[c],'K'+a[1]]
   if len(rows)<3000:break
  dest.write_text(json.dumps(found,ensure_ascii=False),encoding='utf8')
  print(day,len(found),flush=True)
  with concurrent.futures.ThreadPoolExecutor(2) as pool:
   for f in [pool.submit(download,n) for _,_,n in found.values() if n[1:9]==f'2026{month}{day:02}']:
    if f.exception():print(type(f.exception()).__name__)
  print(len(list(root.glob('K*.html'))),flush=True)
