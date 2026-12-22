"""Check every verified body for standard and alternative segment disclosures, before classification."""
from pipeline_paths import DART_XML
from review_route_audit import HERE, SEG, EVIDENCE, paired_inputs
from theme_ledger import freeze
from collections import Counter
from hashlib import sha256
from concurrent.futures import ProcessPoolExecutor
from html import unescape
import csv, re

SINGLE = re.compile(r'(?:단일|하나의|1개의|한개의|하나인)(?:의)?(?:사업|보고|영업|보고영업|보고대상|영업보고|영업사업)?부문|(?:사업|영업|보고)부문(?:은|이|을|으로)?(?:단일|하나|1개|한개)')
CONTEXT = re.compile(r"""\bACONTEXT\s*=\s*["']([^"']+)["']""",re.I)
OTHER = re.compile(r'(?:^|_)([A-Za-z0-9]*(?:segment|businessunit|division)[A-Za-z0-9]*axis)(?:_|$)',re.I)
TITLE = re.compile(r'영업부문|사업부문|부문별|보고부문|부문정보|부문수익|세그먼트')
def scan(job):
    code,name,receipt,h,seen,passed = job
    raw=(DART_XML/code/(receipt+'.xml')).read_bytes()
    if sha256(raw).hexdigest()!=h:
        raise ValueError(code)
    text=raw.decode('utf-8-sig')
    ctx=set(CONTEXT.findall(text))
    standard=any(re.search(r'(?:^|[_:])SegmentsAxis(?:_|$)',v,re.I) for v in ctx)
    if standard!=seen:
        raise ValueError(('standard axis mismatch',code))
    if standard:
        return None
    other=sorted({a for v in ctx for a in OTHER.findall(v)})
    single=''
    for match in re.finditer(r'<(?:P|TE|TD)\b[^>]*>([^<>]{4,})<',text):
        line=''.join(unescape(match[1]).split())
        hit=SINGLE.search(line)
        if hit:
            single=line[max(0,hit.start()-42):hit.end()+62]
            break
    tables=[]
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',text,re.S),1):
        body=''.join(re.sub('<[^>]+>','',m[0]).split())
        if not re.search('매출|영업수익|부문수익|외부고객',body):
            continue
        pre=''.join(re.sub('<[^>]+>','',text[max(0,m.start()-500):m.start()]).split())[-90:]
        if TITLE.search(pre+body[:260]):
            tables.append('T'+str(i))
    return [code,name,receipt,len(ctx),bool(re.search(r'(?<![A-Za-z0-9])SegmentsAxis(?![A-Za-z0-9])',text,re.I)),
            ' / '.join(other),single,' '.join(tables),passed,h]


def main():
    jobs=[(r['code'],r['name'],r['receipt'],r['sha'],p['seen'][SEG],
           any(x['ok'] and x['axis']==SEG for x in p['xml'])) for r,p in paired_inputs() if r['st']]
    with ProcessPoolExecutor(6) as pool:
        records=[r for r in pool.map(scan,jobs,chunksize=4) if r]
    dest=freeze(HERE/'results/segment_axis_audit',dict(period='CFY2026dTQA',evidence=EVIDENCE,
        scanner=sha256((HERE/'segment_axis_audit.py').read_bytes()).hexdigest(),verified=len(jobs),records=records))
    with (dest/'missing.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow('코드 회사 접수번호 고유문맥수 본문표준축문자열 기타축 단일부문문구 사업부매출표단서 XML후보통과 SHA256'.split())
        writer.writerows(records)
    print(dest,len(jobs),len(records),[sum(bool(r[i]) for r in records) for i in range(3,9)])
    print(Counter(r[5] for r in records).most_common(12))
    print(Counter((bool(r[3]),bool(r[6]),r[8]) for r in records))


if __name__=='__main__':
    main()
