from pipeline_paths import DART_ARCHIVE
from pathlib import Path
import re,csv,json,html,concurrent.futures as cf
src=DART_ARCHIVE
out=Path('results/dependency_q3');out.mkdir(exist_ok=True)
idx={r['종목코드']:r for r in csv.DictReader((src/'xml_index.csv').open(encoding='utf-8-sig')) if r['결산기']=='2026.09' and r['구분']=='본문'}
def run(c):
    b=(src/idx[c]['경로']).read_bytes()
    hits=set();notes=set()
    for sec in (3,5):
        a=b.find(f'AASSOCNOTE="D-0-3-{sec}-0"'.encode())
        if a<0:continue
        z=b.find(f'AASSOCNOTE="D-0-3-{sec+1}-0"'.encode(),a)
        s=b[a:z if z>0 else a+9000000].decode('utf8','replace')
        for m in re.finditer('지배기업|지배회사|지배주주|지배법인|모회사|모기업|지배 기업',s):
            i=m.start()
            if s[i-2:i] in ('비지','종속') or s[i-1:i]=='비':continue
            start=s.rfind('<TR',max(0,i-1600),i)
            end=s.find('</TR>',i,i+14000)
            if start>=0 and end>=0 and '</TR>' not in s[start:i]:
                row=s[start:end]
                cells=[html.unescape(re.sub('<[^>]+>','',v)).strip() for v in re.findall(r'<T[DHE]\b[^>]*>(.*?)</T[DHE]>',row,re.S)]
                for j,v in enumerate(cells[:-1]):
                    if re.fullmatch(r'(?:직접|중간|최상위|최상위의|최상위의직접)?(?:지배기업|지배회사|모기업|모회사|지배법인)(?:\(.*?\))?',re.sub(r'\s','',v)) and len(v)<40:
                        hits.add((sec,v,cells[j+1][:95]))
            else:
                t=' '.join(html.unescape(re.sub('<[^>]*>',' ',s[max(0,i-42):i+105])).split())
                if len(notes)<28:notes.add(t)
    return c,dict(hits=sorted(hits),notes=sorted(notes))
if __name__=='__main__':
    with cf.ThreadPoolExecutor(5) as pool:
        with (out/'raw.jsonl').open('w',encoding='utf8') as fp:
            for i,(c,v) in enumerate(pool.map(run,idx)):
                fp.write(json.dumps([c,v],ensure_ascii=False)+'\n')
                if i%400==0:fp.flush();print(i,flush=True)
