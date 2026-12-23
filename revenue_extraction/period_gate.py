"""Q3 2026 XML-only period checks. No benchmark inputs or company overrides."""
from pipeline_paths import RESULTS, DART_ARCHIVE, DART_XML
import re,csv,hashlib,json
from pathlib import Path
from table_search50 import Filing,clean,flat,number,SCALES
from extract_selected import Grid,valid
from verify_selected import won,scale,pos
BASE=(RESULTS / 'holdout100')
DEST=BASE/'period_gate'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def statement(c,n,*,include_precision=False):
    raw=DART_XML.joinpath(c,n+'.xml').read_text(encoding='utf-8-sig')
    for j,scope,member in [(2,'연결','ConsolidatedMember'),(4,'별도','SeparateMember')]:
        sec=raw.partition(f'AASSOCNOTE="D-0-3-{j}-0"')[2].partition(f'AASSOCNOTE="D-0-3-{j+1}-0"')[0]
        if '<TABLE ' not in sec:continue
        facts={}
        for m in re.finditer(r'<TABLE .*?</TABLE>',sec,re.S):
            tab=m[0]
            if '3개월' not in tab or '누적' not in tab:continue
            units=re.findall('단위[:：]?(백만원|천원|억원|원)',flat(clean(sec[m.start()-min(m.start(),600):m.start()+500])))
            if not units:continue
            unit=units[-1]
            first_data=True
            for tr in re.findall(r'<TR\b.*?</TR>',tab,re.S):
                label=flat(clean(tr))
                is_first=first_data
                if 'dTQA_' in tr or 'dHYA_' in tr:first_data=False
                if not re.match(r'^(?:[ⅠⅡI1.]+)?(?:매출액?(?:및기타(?:영업)?수익|및지분법(?:손익|이익)|\(매출액\))?|영업수익(?:\(매출\))?|수익|수익\(매출액\))(?:\(주[^)]*\))?\d',label):continue
                for attrs,v in re.findall(r'<TE\b([^>]*)>(.*?)</TE>',tr,re.S):
                    a=dict(re.findall(r'(\w+)="([^"]*)"',attrs))
                    if not re.fullmatch(r'ifrs-full_Revenue|entity\d+_RevenueOfStatementOfComprehensiveIncomeAbstract',a.get('ACODE','')):
                        if not (label.startswith('영업수익') and re.fullmatch(r'entity\d+_(?:udf_IS_\d+_|OperatingRevenueOf)StatementOfComprehensiveIncomeAbstract',a.get('ACODE',''))):
                            if not (is_first and label.startswith('영업수익') and a.get('ACODE')=='ifrs-full_GrossProfit' and '영업비용' in flat(clean(tab))):continue
                    ctx=re.fullmatch(r'CFY2026d(TQA|TQQ|HYA|HYQ)_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_'+member,a.get('ACONTEXT',''))
                    if not ctx or a.get('ADECIMAL')!=str(1-len(str(SCALES[unit]))):continue
                    amount=int(number(clean(v))*SCALES[unit])
                    if ctx[1] in facts and amount!=facts[ctx[1]]:return {'scope':scope}
                    facts[ctx[1]]=amount
                    if include_precision and ctx[1]=='TQA':
                        facts['precision']=SCALES[unit]
        return dict(scope=scope,**facts)
    return {'scope':'불명'}

def cell(t,label,k):
    return dict(name=t.cells[label],label=label,value=k,raw=t.cells[k],krw=won(t,k,scale(t)),table=t.id)
def retry(t):
    g=Grid(t);v=lambda i,j:g.val(g.at(i,j))
    headers=[v(1,j) for j in g.cols]
    result=[]
    if '사업부문' in headers and '매출유형' in headers and '품목' in headers and '매각' not in t.post:
        col=next(j for j in g.cols if any(k in v(1,j) for k in ('3분기','반기','2분기')))
        if col!=5 or v(g.h,4)!='합계':return
        for i in range(2,g.h):
            if v(i,4) in ('합계','소계') and (v(i,3).endswith('소계') or v(i,2)=='용역매출'):
                result.append(cell(t,g.at(i,2),g.at(i,col)))
    elif '사업분야' in headers and v(g.h,1)=='총계':
        col=next(j for j in g.cols if any(k in v(1,j) for k in ('2026년3분기','2026년반기','2026년2분기')) and '매출액' in v(1,j))
        for i in range(2,g.h):
            if v(i,2)=='합계' or v(i,1)=='기타':
                result.append(cell(t,g.at(i,1),g.at(i,col)))
    elif '매출유형' in headers and '품목' in headers and v(g.h,1)=='합계' and '매각' not in t.post:
        col=next(j for j in g.cols if '2026' in v(1,j) and v(2,j)=='금액')
        for i in range(3,g.h):
            if v(i,3)=='소계' and v(i,1)!='합계':
                result.append(cell(t,g.at(i,2),g.at(i,col)))
    elif '매각' in t.post and '제외' in t.post and '사업부문' in headers and v(g.h,1)=='합계':
        col=next(j for j in g.cols if any(k in v(1,j) for k in ('3분기','반기','2분기')) and v(2,j)=='매출액')
        result=[cell(t,g.at(i,1),g.at(i,col)) for i in range(3,g.h)]
    else:return
    if not result or len(set(x['value'] for x in result))!=len(result):return
    ref=g.at(g.h,col)
    if ref in [x['value'] for x in result]:return
    if abs(sum(x['krw'] for x in result)-won(t,ref,scale(t)))*2>(len(result)+1)*SCALES[scale(t)]:return
    return result,ref
def combine(c,t,prior,scope):
    n=prior.get(c)
    if not n:return
    prev=statement(c,n)
    if prev.get('scope')!=scope or 'HYA' not in prev:return
    def rows(z):
        g=Grid(z)
        if not all(word in flat(z.text) for word in ('수요산업','매출액','합계')):return
        if g.val(g.at(g.h,1))!='합계' or g.val(g.at(3,3))!='금액':return
        r=[cell(z,g.at(i,2) if g.val(g.at(i,2)) else g.at(i,1),g.at(i,3)) for i in range(4,g.h)]
        if len({flat(x['name']) for x in r})!=len(r) or not r:return
        if abs(sum(x['krw'] for x in r)-won(z,g.at(g.h,3),scale(z)))*2>(len(r)+1)*SCALES[scale(z)]:return
        return {flat(x['name']):x for x in r}
    current=rows(t)
    if not current:return
    for z in Filing(c,n).ranked:
        if '반기' not in z.text[:100] or '수요산업' not in z.text:continue
        other=rows(z)
        if not other or current.keys()!=other.keys() or z.unit!=t.unit:continue
        if not near(other.values(),z.unit,prev['HYA']):continue
        return [dict(**{k:v for k,v in x.items() if k!='krw'},q3=x['krw'],prior=other[key],prior_receipt=n,krw=x['krw']+other[key]['krw']) for key,x in current.items()]
def near(rows,unit,target,mult=1):
    return target is not None and abs(sum(x['krw'] for x in rows)-target)*2<=len(rows)*SCALES[unit]*mult
def gate(f,a,ids,prior):
    c=a['code'];s=statement(c,a['receipt'])
    t=f.tables.get(a['table'])
    rows=a['cells'];path=[];ref=a.get('ref','')
    notice=next((z.text[:200] for z in f.tables.values() if z.section.startswith('II') and '중단영업' in z.text and '매출' in z.text and len(z.text)<300),'')
    result=dict(statement=s,steps=path,notice=notice,state='직접 검토',rows=[])
    cum='HYA' if 'HYA' in s and 'TQA' not in s else 'TQA'
    if cum not in s:
        path.append('누적 기준 셀 미확인');return result
    mixed=t and '계속영업과중단영업합계' in flat(t.text)
    if mixed or not rows:
        path.append('계속·중단영업 혼재' if mixed else '추출 실패')
        for tid in dict.fromkeys(ids):
            z=f.tables.get(tid)
            if not z or (mixed and not ('매각' in z.post and '제외' in z.post)):continue
            try:res=retry(z)
            except (StopIteration,ValueError,KeyError):continue
            if not res:continue
            cells,k=res
            if near(cells,scale(z),s[cum]):
                rows,ref,t=cells,k,z
                path.append('매각 제외 명시 표' if mixed else '계층별 소계 재추출')
                if mixed:result['notice']=z.post
                break
        else:path.append('대체표 미확인');return result
    elif a['state']!='표내 일치' or any(x in a['flags'] for x in ['매출액 열 아님','손익 항목 혼입','수수료 수익 범위','별도 기준']):
        path.append('원표 또는 범위 확인 필요');return result
    unit=scale(t);y=near(rows,unit,s[cum]);q=near(rows,unit,s.get('HYQ' if cum=='HYA' else 'TQQ'))
    if q and not y:
        path.append('3개월만 일치')
        added=combine(c,t,prior,s['scope'])
        if not added or not near(added,unit,s[cum],2):
            path.append('반기 결합 보류');return result
        rows=added;path.append('동일 분류 반기 누적 합산')
    elif not y or q:
        path.append('기간 불명 또는 누적 차이');return result
    path.append('누적 금액 확인')
    return dict(result,table=t.id,ref=ref,rows=rows,unit=unit,state='누적 확인',amount=sum(x['krw'] for x in rows))
def half_years():
    with open(DART_ARCHIVE / 'xml_index.csv',encoding='utf-8-sig') as fp:
        return {r['종목코드']:r['접수번호'] for r in csv.DictReader(fp) if r['구분']=='본문' and r['결산기']=='2026.06' and r['종류']=='반기'}

if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    prior=half_years()
    src=BASE/'routing/verified'
    manifest={}
    for c,digest in read(src/'manifest.json').items():
        p=src/(c+'.json');assert sha(p)==digest
        a=read(p);f=Filing(c,a['receipt']);assert f.sha==a['sha']
        ids=list(read(BASE/'memory'/p.name)['selection_input']['pages'])
        old=read(BASE/'routing'/p.name)
        result=gate(f,a,[old['first'],*ids],prior)
        dest=DEST/p.name
        dest.write_text(json.dumps(dict(code=c,company=a['company'],receipt=a['receipt'],**result),ensure_ascii=False),encoding='utf8')
        manifest[c]=sha(dest)
    assert len(manifest)==100
    (DEST/'manifest.json').write_text(json.dumps(manifest),encoding='utf8')
