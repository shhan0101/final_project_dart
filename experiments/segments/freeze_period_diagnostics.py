"""Separate DART-only evidence for statement diagnostics. No candidate generation."""
from pipeline_paths import DART_ARCHIVE
from pathlib import Path
from hashlib import sha256
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv,json,re,sys,os
HERE=Path(__file__).resolve().parent
ROOT=DART_ARCHIVE
INDEX=ROOT/'xml_index.csv'
OUT=HERE/'results/statement_diagnostics'
def guard(event,args):
    if event.startswith('socket.'):
        raise PermissionError(event)
    if event!='open' or not isinstance(args[0],str):
        return
    p=Path(os.path.abspath(args[0]))
    if p==INDEX or p.is_relative_to(OUT) or (p.is_relative_to(ROOT/'main') and p.suffix=='.xml'):
        return
    if p.is_relative_to(HERE/'results') or p.suffix.lower() not in {'.py','.pyc','.pyd','.zip','.dll'}:
        raise PermissionError(p)
sys.addaudithook(guard)
from table_search50 import clean,flat,number,SCALES

CTX=re.compile(r'CFY2026d(FQA|FQQ|HYA|HYQ|TQA|TQQ)_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_(Consolidated|Separate)Member')
def scan(job):
    c,mo,n,h=job
    r=dict(code=c,month=mo,receipt=n,sha=h,rows=[])
    raw=(ROOT/'main'/c/(n+'.xml')).read_bytes()
    if sha256(raw).hexdigest()!=h:
        return dict(r,status='hash mismatch')
    s=raw.decode('utf-8-sig')
    for j,scope in ((2,'연결'),(4,'별도')):
        a=f'AASSOCNOTE="D-0-3-{j}-0"'
        start=s.find(a)
        if start<0:continue
        stop=s.find(f'AASSOCNOTE="D-0-3-{j+1}-0"',start)
        if stop<0:continue
        section=s[start:stop]
        line=s.count('\n',0,start)+1
        for m in re.finditer(r'<TABLE .*?</TABLE>',section,re.S):
            if 'CFY2026d' not in m[0] or '주당' not in m[0] and not re.search('매출|영업수익|영업이익|이자수익|중단영업',m[0]):
                continue
            pre=flat(clean(section[max(0,m.start()-1200):m.start()+320]))
            units=re.findall(r'단위[:：]?(백만원|천원|억원|원)',pre)
            if not units:continue
            unit=units[-1]
            tableline=line+section.count('\n',0,m.start())
            for row in re.finditer(r'<TR\b.*?</TR>',m[0],re.S):
                if 'CFY2026d' not in row[0]:continue
                label=flat(clean(row[0].partition('ACODE=')[0].split('<TE ')[0]))[:110]
                cells=re.findall(r'<T[DEH]\b([^>]*)>(.*?)</T[DEH]>',row[0],re.S)
                if not cells:continue
                label=flat(clean(cells[0][1]))[:110]
                for attrs,v in cells:
                    a=dict(re.findall(r'(\w+)="([^"]*)"',attrs))
                    ctx=CTX.fullmatch(a.get('ACONTEXT',''))
                    if not ctx or (ctx[2]=='Consolidated')!=(scope=='연결'):continue
                    try:amt=int(number(clean(v))*SCALES[unit])
                    except (ValueError,ArithmeticError):continue
                    r['rows'].append([scope,ctx[1],a.get('ACODE',''),label,amt,unit,
                        tableline+m[0].count('\n',0,row.start())])
    return r

if __name__=='__main__':
    periods={('2026.03','분기'),('2026.06','반기'),('2026.09','분기')}
    jobs={}
    with INDEX.open(encoding='utf-8-sig') as fp:
        for r in csv.DictReader(fp):
            c,mo,n=r['종목코드'],r['결산기'],r['접수번호']
            if (mo,r['종류']) not in periods or r['구분']!='본문':continue
            if (ROOT/'main'/c/(n+'.xml')).is_file() and n>jobs.get((c,mo),('','','',''))[2]:
                jobs[c,mo]=(c,mo,n,r['SHA256'])
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(10) as pool:
        rows=list(pool.map(scan,sorted(jobs.values()),chunksize=6))
    raw=json.dumps(dict(script=sha256(Path(__file__).read_bytes()).hexdigest(),index=sha256(INDEX.read_bytes()).hexdigest(),
        periods=sorted(periods),retries=0,rows=rows),ensure_ascii=False,separators=(',',':')).encode()
    dest=OUT/(sha256(raw).hexdigest()+'.json')
    dest.write_bytes(raw)
    print(dest,len(rows),Counter(r.get('status','ok') for r in rows))
