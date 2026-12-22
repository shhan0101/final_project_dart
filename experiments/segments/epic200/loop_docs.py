"""Full filing retrieval, Korean DART 2026Q3 pilot. Never reads previous decisions."""
import re,sys,json,time,bisect,functools
from verified_tables import c,number,read,ROOT,DEST,sha
from tool50 import load,save
RUN=DEST.parent/'loop50'
RUN.mkdir(exist_ok=True)
def sample():
    ds=[{k:x[k] for k in ('name','code','receipt')} for x in load(DEST/'filing_first/filings.json')]
    assert len(ds)==len({d['code'] for d in ds})==50
    return ds
def xml(d):
    n=d['receipt']
    b=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
    if sha(b)!=d['hash']:raise ValueError(n)
    return b.decode('utf-8-sig')
def index(d):
    raw=xml(d)
    bounds=[raw.index(f'AASSOCNOTE="D-0-3-{k}-0"') for k in (2,3,4,5,6)]
    m=c.locate(raw,'ifrs-full_Revenue',separate_only=True)[1]
    d.update(total=int(c.amount(m[2])*m[3]),source=m[:2],bounds=bounds)
    titles=[[x.start(),c.clean(x[1])] for x in re.finditer(r'<TITLE [^>]*>([^<]+)',raw)]
    positions=[t[0] for t in titles]
    idx=[]
    stack=[];spans=[]
    for token in re.finditer(r'<TABLE |</TABLE>',raw):
        if token[0]=='<TABLE ':stack.append(token.start())
        else:spans.append((stack.pop(),token.end()))
    for i,j in sorted(spans):
        sec=bisect.bisect_right(positions,i)
        zone=['본문','연결','연결주석','별도','별도주석','기타'][bisect.bisect_right(bounds,i)]
        s=raw[i:j]
        head=c.clean(s[:6000])[:150]
        before=c.clean(raw[max(0,i-750):i])[-85:]
        after=c.clean(raw[j:j+450])[:70]
        score=0
        if zone=='별도주석':
            score+=8*('CFY2026dTQA_' in s and 'SeparateMember' in s)
            score+=14*('SegmentsAxis' in s)+10*('ifrs-full_Revenue"' in s)
            score+=9*bool(re.search('보고부문|영업부문|사업부|제품과 용역',before+head))
            score-=20*bool(re.search('지역|특수관계|주요 고객|매출채권',head[:75]))
        if zone=='본문':
            score+=10*bool(re.search('주요 제품|매출 및|주요제품',titles[sec-1][1]))
            score+=10*bool(re.search('사업부|사업구분|매출유형|매출액',head))
            score+=10*bool(re.search('별도|법인',before+head+after))
        idx.append([i,j,sec,zone,score,head])
    assert len(idx)==raw.count('<TABLE ')
    save(RUN/(d['code']+'.index.json'),dict(**d,titles=titles,idx=idx))
def build():
    start=time.monotonic()
    reports={r['receipt']:r['sha256'] for r in read(ROOT/'results/2026Q3/reports.csv')}
    for d in sample():
        index(dict(**d,hash=reports[d['receipt']]))
        print(d['name'],flush=True)
    save(RUN/'prep.json',{'seconds':time.monotonic()-start})
if __name__=='__main__':build()
