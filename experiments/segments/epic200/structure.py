"""Offline map of DART filing locations. Signals are discovery aids, not verified segment trees."""
from bisect import bisect_right
from collections import Counter
from pathlib import Path
from html import unescape
import hashlib,json,re,csv

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'results/2026Q3'
DEST=ROOT/'results/epic200/2026Q3/structure'
def read(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def clean(s): return ' '.join(unescape(re.sub('<[^>]+>',' ',s)).split())
def sec(title):
    for name,pattern in [('개요','사업의개요'),('제품','주요제품|주요상품'),('매출','매출및수주|매출실적'),('영업','영업의현황|영업현황'),('생산','생산설비'),('연구','연구개발')]:
        if re.search(pattern,title.replace(' ','')): return name
    return '기타'
def scan(r):
    n=r['receipt']
    raw=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==r['sha256'],n
    xml=raw.decode('utf-8-sig')
    ix=[m.start() for m in re.finditer('<TABLE ',xml)]
    def pos(k): return xml.find('AASSOCNOTE="D-0-'+k+'-0"')
    b,e,l,h=map(pos,('2-0','3-0','3-3','3-4'))
    d=dict(code=r['code'],name=r['name'],receipt=n,sections=[],notes=[],business=[],facts=[],bounds=[b,e,l,h])
    def sections(start,end):
        if not 0<start<end: return []
        pts=[(m.end(),clean(m[1])) for m in re.compile(r'<TITLE\b[^>]*>(.*?)</TITLE>',re.S).finditer(xml,start,end)]
        return [(i,pts[j+1][0] if j+1<len(pts) else end,t) for j,(i,t) in enumerate(pts)]
    biz=sections(b,e)
    notes=sections(l,h)
    d['sections']=[t for _,_,t in biz]
    d['notes']=[t for _,_,t in notes if re.search('부문|영업단위|수익|고객과',t)]
    if 0<b<e:
        for m in re.compile('<TABLE .*?</TABLE>',re.S).finditer(xml,b,e):
            title=next((t for u,v,t in biz if u<=m.start()<v),'미구분')
            txt=clean(m[0])
            simple=txt.replace(' ','')
            before=clean(xml[max(b,m.start()-500):m.start()])[-105:]
            label=before.replace(' ','')+simple[:160]
            money=bool(re.search(r'단위[:：][^)]{0,15}(원|USD|달러)',label))
            sales=bool(re.search('매출|영업수익|수익금액',label))
            if sec(title)=='매출' and '내수' in simple and '수출' in simple and '품목' in simple[:100]:
                sales=True
            product=bool(re.search('품목|제품|서비스|상품명|사업내용|주요재화',simple[:160]))
            segment=bool(re.search('부문|사업부|사업본부|사업구분|사업군',simple[:160]))
            amount=money and sales and bool(re.search(r'\d,\d{3}|\d{4,}',simple)) and not re.search('수주잔고|수주총액|매출채권',simple[:100])
            if (product and segment) or amount or '약칭' in simple[:120]:
                hdr=clean(m[0].split('</THEAD>')[0]).replace(' ','') if '<THEAD' in m[0] else ''
                spans=[(int(a),v.strip()) for a,v in re.findall(r'<T[DE]\b[^>]*ROWSPAN="(\d+)"[^>]*>([\d, ]+)</T[DE]>',m[0]) if int(a)>1 and ',' in v]
                d['business'].append(dict(table=bisect_right(ix,m.start()),section=sec(title),title=title,
                    header=hdr[:220],merged_numbers=spans[:5],
                    sales=amount,products=product,segments=segment,alias='약칭' in simple[:120],
                    context=before,excerpt=txt[:210]))
    if 0<l<h:
        for m in re.compile(r'<TE\b([^>]*)>([^<]*)</TE>').finditer(xml,l,h):
            a=m[1]
            if 'ConsolidatedMember' not in a or 'CFY2026dTQA_' not in a: continue
            ctx=re.search(r'ACONTEXT="([^"]+)"',a)
            if not ctx or not ctx[1].startswith('CFY2026dTQA_'): continue
            ctx=ctx[1]
            seg='_SegmentsAxis_' in ctx
            prod='_ProductsAndServicesAxis_' in ctx
            if not (seg or prod): continue
            concept=re.search('ACODE="([^"]+)"',a)
            if not concept or not re.search('Revenue|Sales|OperatingIncome',concept[1]): continue
            if not re.fullmatch(r'[\d,().\- ]+',m[2]) or not re.search(r'\d',m[2]): continue
            title=next((t for u,v,t in notes if u<=m.start()<v),'미구분')
            d['facts'].append(dict(table=bisect_right(ix,m.start()),title=title,seg=seg,product=prod,
                                 concept=concept[1],context=ctx,value=m[2]))
    return d

def main():
    pool={r['receipt']:r for r in read(BASE/'reports.csv')}
    data=[]
    for s in read(BASE/'rule_v3/summary.csv'):
        r=pool[s['접수번호']]
        assert r['code']==s['종목코드']
        data.append(scan(r))
        if len(data)%50==0: print(len(data),flush=True)
    assert len(set(r['code'] for r in data))==200
    DEST.mkdir(parents=True,exist_ok=True)
    (DEST/'index.json').write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
if __name__=='__main__': main()
