"""Validate and unpack the DART bundle without running extraction on import."""
import argparse
from functools import partial
from pathlib import Path
import csv,zipfile,io,hashlib,collections,re,sys,concurrent.futures as cf
from lxml import etree as ET
# Support both direct script execution and python -m from the project root.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from revenue_extraction.pipeline_paths import DART_ARCHIVE as root, DART_XML

def process(info, *, archive, lookup):
 name=Path(info.filename).name
 row=lookup[name]
 c,n=row['종목코드'],row['접수번호']
 base=[c,row['회사'],row['시장'],row['결산기'],row['종류'],n]
 out=[]
 try:
  assert re.fullmatch('[A-Z0-9]{6}',c) and re.fullmatch('[0-9]{14}',n) and name==c+'_'+n+'.zip'
  with zipfile.ZipFile(io.BytesIO(archive.read(info))) as inner:
   for item in inner.infolist():
    if item.is_dir():continue
    f=item.filename
    if not re.fullmatch(r'[0-9A-Za-z_.-]+\.xml',f,re.I) or item.file_size>512*1024**2:
     out.append(base+['비표준','','','','',f,'대상 확인','',''])
     continue
    main=f==n+'.xml'
    data=inner.read(item)
    status='정상'
    typ=company=''
    try:
     doc=ET.fromstring(data,parser=ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,collect_ids=False))
     if doc.tag!='DOCUMENT':status='루트 태그 확인'
     typ=doc.findtext('DOCUMENT-NAME','')
     company=doc.findtext('COMPANY-NAME','')
     del doc
    except ET.XMLSyntaxError as exc:
     status='XML 오류 '+str(exc)[:180]
    folder=DART_XML if main else root/'attachments'
    dest=folder/c/f
    dest.parent.mkdir(parents=True,exist_ok=True)
    sha=hashlib.sha256(data).hexdigest()
    if not dest.exists():
     with dest.open('xb') as stream:stream.write(data)
    assert dest.stat().st_size==len(data) and hashlib.sha256(dest.read_bytes()).hexdigest()==sha
    out.append(base+['본문' if main else '첨부',typ,company,len(data),sha,dest.relative_to(root).as_posix(),status,int(b'D-0-2-0-0' in data),int(b'D-0-3-0-0' in data)])
 except Exception as exc:
  out.append(base+['압축파일','','','','',name,str(exc)[:180],'',''])
 return out
header='종목코드 회사 시장 결산기 종류 접수번호 구분 문서명 XML회사 바이트 SHA256 경로 검사결과 사업의내용ID 재무사항ID'.split()
def write(name,head,items):
 with (root/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head);w.writerows(items)

def unpack(archive):
    root.mkdir(parents=True, exist_ok=True)
    manifest=archive.read(next(i for i in archive.namelist() if i.endswith('/manifest_all.csv')))
    (root/'manifest_all.csv').write_bytes(manifest)
    rows=list(csv.DictReader(manifest.decode('utf-8-sig').splitlines()))
    lookup={r['파일']:r for r in rows if r['상태']=='ok'}
    files=[a for a in archive.infolist() if a.filename.lower().endswith('.zip')]
    assert len(files)==len(lookup)==len(set(Path(a.filename).name for a in files))
    assert set(lookup)=={Path(a.filename).name for a in files}
    worker = partial(process, archive=archive, lookup=lookup)
    write('missing.csv',list(rows[0]),[list(x.values()) for x in rows if x['상태']!='ok'])
    allrows=[]
    files.sort(key=lambda a:lookup[Path(a.filename).name]['결산기']!='2026.09')
    with cf.ThreadPoolExecutor(8) as pool,(root/'xml_index.csv').open('w',encoding='utf-8-sig',newline='') as f:
     w=csv.writer(f);w.writerow(header)
     for i,results in enumerate(pool.map(worker,files),1):
      w.writerows(results);allrows.extend(results)
      if i%500==0:
       f.flush()
       print(i,len(allrows),sum(x[12]!='정상' for x in allrows),flush=True)
    write('review.csv',header,[r for r in allrows if r[12]!='정상'])
    print(collections.Counter(r[6] for r in allrows),len({r[0] for r in allrows}),sum(r[9] or 0 for r in allrows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="DART ZIP containing manifest_all.csv and filing ZIPs")
    with zipfile.ZipFile(parser.parse_args().bundle) as bundle:
        unpack(bundle)
