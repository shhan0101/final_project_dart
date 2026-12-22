"""Read the two 2026 Q3 consolidated sales contexts independently of segment sums."""
from pipeline_paths import DART_XML
from pathlib import Path
import csv, re, html
def clean(x):
    return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]*>',' ',x))).strip()
from decimal import Decimal

def extract(company,*,separate=False):
    code, receipt = company['code'], company['receipt']
    xml = DART_XML.joinpath(code,receipt+'.xml').read_text(encoding='utf-8-sig')
    section=4 if separate else 2
    member='SeparateMember' if separate else 'ConsolidatedMember'
    lo = xml.index(f'AASSOCNOTE="D-0-3-{section}-0"')
    hi = xml.index(f'AASSOCNOTE="D-0-3-{section+1}-0"',lo)
    found = {}
    for m in re.finditer(r'<TE\b([^>]*)>(.*?)</TE>',xml[lo:hi],re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"',m[1]))
        if attrs.get('ACODE')!='ifrs-full_Revenue':continue
        ctx = attrs.get('ACONTEXT','')
        matched = re.fullmatch(r'CFY2026d(TQQ|TQA)_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_'+member,ctx)
        if not matched:continue
        pos=lo+m.start()
        tab=xml.rindex('<TABLE ',lo,pos)
        units=re.findall(r'단위[:：](백만원|천원|원|억원)',re.sub(r'\s+','',clean(xml[tab-1200:tab+500])))
        scale={'원':1,'천원':1000,'백만원':1000000,'억원':100000000}[units[-1]]
        assert int(attrs['ADECIMAL'])==1-len(str(scale))
        val=Decimal(clean(m[2]).replace(',',''))*scale
        assert val==int(val) and val>=0
        key=matched[1]
        assert key not in found or int(val)==found[key][0]
        found[key]=(int(val),xml.count('\n',0,pos)+1,units[-1],ctx)
    return [[code,company['company'],receipt,'별도' if separate else '연결',period,*found[key]] for key,period in [('TQQ','2026.07~09'),('TQA','2026.01~09')] if not separate or key in found]

if __name__=='__main__':
    from theme50 import sample
    data=[]
    for c in sample:
        try:data.extend(extract(c))
        except (ValueError,IndexError,KeyError,AssertionError) as ex:
            print(c['company'],type(ex).__name__,ex)
    assert len(data)==100
    with Path('results/revenue_key50.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('종목코드 회사 접수번호 범위 기간 매출액_원 원문행 원문단위 ACONTEXT'.split())
        w.writerows(data)
    print('rows',len(data))
