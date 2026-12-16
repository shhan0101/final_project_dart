from theme_batch import *
import duckdb,httpx,tempfile,time
client=httpx.Client(follow_redirects=True,timeout=60)
def collect(item):
 c,rs=item
 p=batch/(c+'.json')
 if p.exists() and json.loads(p.read_text(encoding='utf8'))['source'][5:9]>='2026':return
 url=f'https://huggingface.co/datasets/eddmpython/dartlab-data/resolve/main/dart/docs/{c}.parquet'
 with tempfile.TemporaryDirectory(dir=batch) as folder:
  file=Path(folder)/'document.parquet'
  if c=='222800':file=batch/'one.parquet'
  elif c=='035760' and (batch/'cj.parquet').exists():file=batch/'cj.parquet'
  else:
   with client.stream('GET',url) as resp:
    if resp.status_code!=200:
     print(c,resp.status_code,flush=True)
     return
    with file.open('wb') as stream:
     for chunk in resp.iter_bytes(262144):stream.write(chunk)
  with duckdb.connect(config={'threads':1}) as conn:
   data=conn.execute("""select rcept_no,report_type,section_title,section_content_mixed,section_order
   from read_parquet(?) where stock_code=? and (assocnote like '%-0-2-%' or section_title like '%회사의 개요%') and report_type like '%보고서%'
   and rcept_no<='20261215999999' and length(section_content_mixed)>50 order by rcept_no desc,section_order""",[str(file),c]).fetchall()
 if not data:return
 n,period=data[0][:2]
 b={}
 for num,_,title,body,order in data:
  if num!=n:break
  if '회사의 개요' in title:
   if any('사업의 개요' in line[2] for line in data if line[0]==n):continue
   pos=body.find('사업의 개요')
   if pos>=0:body=body[pos:pos+50000]
  text=body.strip()
  for i in range(0,len(text),630):b[f'{order}.{i}']=[title,'',text[i:i+720]]
 selected=retrieve(rs,b)
 if not selected:return
 p.write_text(json.dumps(dict(source=f'DART {n} {period} (DartLab, 사업 설명 참조)',blocks=selected),ensure_ascii=False),encoding='utf8')
 print(c,n,flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(5) as pool:
  jobs={pool.submit(collect,item):item[0] for item in pending.items() if item[0] not in current and item[1][0]['source']=='EPIC'}
  for j in concurrent.futures.as_completed(jobs):
   if j.exception():print(jobs[j],type(j.exception()).__name__,flush=True)
