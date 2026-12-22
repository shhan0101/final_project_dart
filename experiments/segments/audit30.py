from pipeline_paths import LEGACY_INPUT, XBRL_NOTES
import csv, random, re
from pathlib import Path
from decimal import Decimal
from collections import defaultdict,Counter
from zipfile import ZipFile
import hashlib
from collections.abc import Iterator
from run import amount,compact,UNITS,BASE
out=BASE/'results/2026Q3'
reports=list(csv.DictReader((out/'reports.csv').open(encoding='utf-8-sig')))
fixed=['005930','105840','000660']
sample=[next(r for r in reports if r['code']==c) for c in fixed]+random.Random(20260930).sample([r for r in reports if r['code'] not in fixed],27)
def xml(r:dict)->str:
    n=r['receipt']
    return (LEGACY_INPUT/n/(n+'.xml')).read_text(encoding='utf-8-sig')
def notes(s:str)->str:
    return s.split('AASSOCNOTE="D-0-3-3-0"')[-1].split('AASSOCNOTE="D-0-3-4-0"')[0] if 'AASSOCNOTE="D-0-3-3-0"' in s else ''
def clean(s:str)->str:
    return ' '.join(re.sub('<[^>]+>',' ',s).split())

def tables(s:str)->dict:
    return {j:m[0] for j,m in enumerate(re.finditer('<TABLE .*?</TABLE>',s,re.S),1)}

# Reviewed, receipt-specific table and cell locations. One-based physical coordinates.
# note table, revenue row, heading row, segment count, adjustment column
locations={14:(16,7,6,4,7),
0:(476,7,5,4,11),1:(164,2,1,3,0),3:(6,3,2,3,0),4:(617,7,5,3,9),
7:(531,4,3,5,7),8:(522,5,4,2,5),11:(710,5,4,2,5),12:(561,8,6,3,5),
13:(63,2,1,3,5),16:(16,7,6,3,9),20:(622,4,3,3,0),22:(31,2,1,3,5),
25:(104,3,2,4,6),26:(199,2,1,6,8),27:(185,2,1,3,5),28:(284,7,6,3,7)}
vertical={5:(166,[(3,4),(4,4),(5,4)],(7,4)),21:(145,[(3,2),(4,2),(5,2),(6,2)],(7,2)),
          23:(144,[(2,4),(3,4)],(6,4)),24:(16,[(3,5),(4,3)],(5,3))}
def rows(t:str)->dict:
    cells={}
    for y,row in enumerate(re.findall(r'<TR\b.*?</TR>',t,re.S),1):
        for x,c in enumerate(re.finditer(r'<(T[DHE])\b([^>]*?)(?:/>|>(.*?)</\1>)',row,re.S),1):
            cells[y,x]=(clean(c[3] or ''),dict(re.findall(r'(\w+)="([^"]*)"',c[2])))
    return cells

def tsv(z:ZipFile,name:str,cohort=None)->Iterator[list[str]]:
    ids={r['cik'].encode() for r in (sample if cohort is None else cohort)}
    for line in z.open(name+'.tsv'):
        if line[:8] in ids and line[9:17]==b'20260930':
            yield line.decode().rstrip('\r\n').split('\t')

def read_xbrl(cohort=None)->tuple:
    dims=defaultdict(dict)
    values=defaultdict(set)
    with ZipFile(XBRL_NOTES) as z:
        dates={a[0]:a[2][:10].replace('-','') for a in tsv(z,'sub',cohort)}
        for a in tsv(z,'cntxt',cohort):
            if a[8:10]==['2026-01-01','2026-09-30']:
                dims[a[0],a[2]][a[3]]=a[5]
        for a in tsv(z,'val',cohort):
            if len(a)==8 and a[5]=='KRW' and a[2] in ('ifrs-full_Revenue','ifrs-full_InterestRevenueExpense'):
                d=dims.get((a[0],a[4]),{})
                if d.get('ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis')=='ifrs-full_ConsolidatedMember':
                    values[a[0],a[4],a[2]].add(Decimal(a[7]))
    return dates,values

def compare(v:Decimal,other:Decimal,scale:int)->str:
    return 'XBRL_MATCH' if abs(other-v)<=Decimal(scale)/2 else 'XBRL_MISMATCH'

def audit()->None:
    dates,values=read_xbrl()
    details,summary=[],[]
    for i,r in enumerate(sample):
        n,cik=r['receipt'],r['cik']
        if hashlib.sha256((LEGACY_INPUT/n/(n+'.xml')).read_bytes()).hexdigest()!=r['sha256']:
            summary.append(dict(company=r['name'],code=r['code'],receipt=n,result='XML 변경 감지, 재검증 보류'))
            continue
        s=xml(r)
        section=notes(s)
        meta={'company':r['name'],'code':r['code'],'receipt':n}
        concept='ifrs-full_InterestRevenueExpense' if i==14 else 'ifrs-full_Revenue'
        meta['metric']='순이자손익' if i==14 else '매출'
        main=re.search(rf'<TE ACODE="{concept}" ACONTEXT="CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember" ADECIMAL="(-?\d+)"[^>]*>([^<]+)',s.split('AASSOCNOTE="D-0-3-3-0"')[0])
        total=amount(main[2])*10**(-int(main[1])) if main else None
        start=len(details)
        reason=''
        gap=check=None
        if i in {6,9,10,18,19}:
            reason='연결재무제표 주석 해당 없음'
        elif i==15:
            reason='회계연도 1분기, 1~9월 비교 제외'
        elif i in {2,17,29}:
            proof=re.search(r'.{0,22}단일.{0,8}부문.{0,24}',compact(clean(section)))
            assert proof and total is not None
            reason='SINGLE_SEGMENT '+proof[0]
        else:
            if i in vertical:
                j,points,last=vertical[i]
                heads=[(y,3 if i==24 and y==3 else 1) for y,x in points]
                adj=0
            else:
                j,y,h,k,adj=locations[i]
                points=[(y,(m+1)*(2 if i==0 else 1)+1) for m in range(k)]
                heads=[(h,m+(1 if i==3 else 2)) for m in range(k)]
                if i in (4,12):heads[-1]=(h-1,3)
                if i==14:heads=[(6,3),(6,4),(6,5),(5,4)]
            t=tables(section)[j]
            pos=section.index(t)
            idx=s[:s.index(section)+pos].count('<TABLE ')+1
            cells=rows(t)
            unit=re.findall(r'단위[:：](백만원|천원|원)',compact(clean(section[pos-1200:pos]+t[:600])))
            scale=UNITS[unit[-1]]
            if i not in vertical:last=(y,max(x for ry,x in cells if ry==y))
            def val(p:tuple)->Decimal|None:
                raw=cells[p][0]
                return None if raw in ('','-') else amount(raw)*scale
            subtotal=val(last)
            gap=subtotal-total
            adjustment=val((y,adj)) if adj else None
            check=sum(v for v in map(val,points) if v is not None)+(adjustment or 0)-subtotal
            basis={5:'외부고객',14:'순이자손익',23:'순매출'}.get(i,'조정 전' if adj else '공시 매출')
            if i==14:
                assert r['receipt']=='20261116002099' and cells[7,1][0]=='순이자손익'
                assert sum(val(p) for p in points)==val((7,6))
                for col in range(2,9):
                    ctx=cells[7,col][1]['ACONTEXT']
                    assert cells[7,col][1]['ACODE']==concept
                    if col==8:
                        assert values[cik,ctx,concept]=={total}
                        assert compare(val((7,col)),total,scale)=='XBRL_MATCH'
                    else:
                        assert values[cik,ctx,concept]=={val((7,col))}
            for p,head in zip(points,heads):
                raw,attrs=cells[p]
                v=val(p)
                context=attrs.get('ACONTEXT','')
                account=attrs.get('ACODE','')
                opts=values.get((cik,context,account),set())
                other=next(iter(opts)) if len(opts)==1 else None
                status='UNVERIFIED'
                if v is None:status='DASH'
                elif dates.get(cik)!=n[:8]:status='CHECK_VERSION'
                elif other is not None and 'Axis' in context and attrs.get('ANEGATED')=='N':
                    status=compare(v,other,scale)
                elif not context:
                    candidates=[ctx for firm,ctx,acct in values if firm==cik and acct==concept and 'Segment' in ctx]
                    status='UNVERIFIED' if candidates else 'NO_SEGMENT_FACT'
                details.append(dict(**meta,segment=cells[head][0],basis=basis,raw=raw,scale=scale,
                                    xml_krw=v,xbrl_krw=other,diff_krw=other-v if v is not None and other is not None else None,
                                    status=status,cell_id=f'{n}:T{idx}:R{p[0]}C{p[1]}',context=context,concept=account))
            reason='연결합계 확인' if abs(gap)<=Decimal(scale)/2 and abs(check)<=Decimal(scale)/2 else '합계 확인 필요'
            if any(d['status']=='NO_SEGMENT_FACT' for d in details[start:]):
                reason+=' / 부문별 XBRL 매출 미확인'
            if any(d['status']=='DASH' for d in details[start:]):
                reason+=' / 대시 제외'
        counts=Counter(d['status'] for d in details[start:])
        summary.append(dict(**meta,consolidated_krw=total,note_minus_statement_krw=gap,parts_minus_note_krw=check,
                            matches=counts['XBRL_MATCH'],mismatches=counts['XBRL_MISMATCH'],other=len(details)-start-counts['XBRL_MATCH']-counts['XBRL_MISMATCH'],
                            result=reason,xbrl_date=dates.get(cik),source='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+n))
        print(i,r['name'],gap,check,counts,dates.get(cik))
    for file,data in [('sample30',summary),('cells30',details)]:
        with (out/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

if __name__=='__main__':
    audit()
