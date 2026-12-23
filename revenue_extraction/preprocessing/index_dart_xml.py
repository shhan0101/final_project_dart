from pathlib import Path
import csv,collections,hashlib,re,concurrent.futures as cf
import sys

# Support both direct script execution and python -m from the project root.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from revenue_extraction.pipeline_paths import DART_ARCHIVE as root, DART_XML, RESULTS

ETF_SCOPE = RESULTS / 'etf_theme_scope_2026Q3.csv'

def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(n,rows,keys):
 with (root/n).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(keys));w.writeheader();w.writerows(rows)
def field(data,tag):
 m=re.search(b'<'+tag+b'[^>]*>(.*?)</'+tag+b'>',data[:6000],re.S)
 return m[1].decode('utf-8','replace').strip() if m else ''
def check(r):
 src=root/r['경로']
 dst=(DART_XML if r['구분']=='본문' else root/'attachments')/r['종목코드']/src.name
 if not src.exists():src=dst
 data=src.read_bytes()
 assert hashlib.sha256(data).hexdigest()==r['SHA256']
 if src!=dst:
  assert src.resolve().is_relative_to((root/'review').resolve()) and not dst.exists()
  dst.parent.mkdir(exist_ok=True,parents=True)
  src.rename(dst)
 r['경로']=dst.relative_to(root).as_posix()
 r['문서명']=r['문서명'] or field(data,b'DOCUMENT-NAME')
 r['XML회사']=r['XML회사'] or field(data,b'COMPANY-NAME')
 head=data.find(b'<DOCUMENT')
 r['문서경계']='확인' if 0<=head<1024 and b'</DOCUMENT>' in data[-1024:] else '점검'
 start=data.find(b'AASSOCNOTE="D-0-2-0-0"')
 stop=data.find(b'AASSOCNOTE="D-0-3-0-0"',max(start,0))
 a=data.rfind(b'<TITLE',0,start) if start>=0 else -1
 b=data.rfind(b'<TITLE',0,stop) if stop>=0 else -1
 ok=0<=a<b and b-a>200 and b'</TITLE>' in data[a:min(a+800,b)] and data[a:b].count(b'<P')>0
 r['사업내용구간']=('확인' if ok else '점검') if r['구분']=='본문' else ''
 r['시작바이트']=a if ok else ''
 r['끝바이트_미포함']=b if ok else ''
 return r
def run():
 etf=read(ETF_SCOPE)
 rows=read(root/'xml_index.csv')
 mf=read(root/'manifest_all.csv')
 expected={x['접수번호'] for x in mf if x['상태']=='ok'}
 assert len(expected)==10420
 assert {x['접수번호'] for x in rows}==expected
 assert all(x['구분'] in ['본문','첨부'] for x in rows)
 assert len({Path(x['경로']).name for x in rows})==len(rows)
 with cf.ThreadPoolExecutor(6) as pool:rows=list(pool.map(check,rows))
 main=[r for r in rows if r['구분']=='본문']
 strict=[r for r in rows if r['검사결과']!='정상']
 q3={x['종목코드']:x for x in main if x['결산기']=='2026.09'}
 scoped=[dict(종목코드=x['company_code'],회사=x['company_name'],**{k:q3.get(x['company_code'],{}).get(k,'') for k in ('종류','접수번호','경로','사업내용구간','시작바이트','끝바이트_미포함')}) for x in etf]
 latest={r['종목코드']:r for r in sorted(main,key=lambda x:x['결산기']) if r['결산기']<'2026.09'}
 for x in scoped:
  prev=latest.get(x['종목코드'],{}) if not x['접수번호'] else {}
  x['이전자료_결산기']=prev.get('결산기','')
  x['이전자료_경로']=prev.get('경로','')
  x['비고']='' if x['접수번호'] else ('9월 자료 없음, 이전 자료 별도 참조' if prev else '수집본에 정기보고서 없음')
 write('ETF_202609.csv',scoped,scoped[0])
 write('xml_index.csv',rows,rows[0])
 write('review.csv',strict,rows[0])
 write('business_check.csv',[r for r in main if r['사업내용구간']!='확인'],rows[0])
 print('missing main',expected-{x['접수번호'] for x in main})
 print('duplicate q3',sum(x['결산기']=='2026.09' for x in main)-len(q3))
 print('ETF',collections.Counter(x['사업내용구간'] for x in scoped))
 print('ETF missing',[x['회사'] for x in scoped if not x['접수번호']][:20])
 print('structure',collections.Counter(x['문서경계'] for x in rows),collections.Counter(x['사업내용구간'] for x in main))
 print('total, main, strict errors, bytes, unique companies',len(rows),len(main),len(strict),sum(int(x['바이트']) for x in rows),len(set(x['종목코드'] for x in main)))
if __name__ == "__main__":
    import argparse
    argparse.ArgumentParser(description="Rebuild the 2026-09 DART and ETF indexes.").parse_args()
    run()
