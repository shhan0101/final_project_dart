"""DART-only fallback. Discover current totals first, never solve subsets of amounts."""
from etf_universe import ROOT,s
from table_search50 import Filing,SCALES,flat
from verify_selected import Grid,won,pos
from report_period import ACTIVE as PERIOD_SPEC
from revenue_period import period_matches
import re
from collections import Counter
DEST=ROOT/'recovery'
GEO=re.compile(r'^(?:국내|국외|내수|해외|수출|한국|중국|일본|아시아|유럽|미국|북미|남미|아프리카|대한민국|중화권|기타국가|본사소재지국가|외국|기타지역)(매출액?|지역|부문|시장|수익|사업부)?[:：(*]*$|한시점|기간에걸쳐|주요고객|고객[ABC]|수익인식시점|이전시기|수행의무|판매경로')
TOTAL=re.compile(r'합계|소계|^계$|^총계|^계[(]|연결조정후|연결후금액|^전사$|순매출액$|제품계$|상품계$|사업부문계$')
SALE=re.compile('매출|영업수익|외부고객|수익|품목|주요제품')
BAD=re.compile('연구개발비|연구개발비용|수주잔고|제품별가격|매출채권|가격변동|고객별|판매경로별|경상연구|재고자산|영업비용의성격|감가상각누계액')
ADJ=re.compile('조정|제거|상계|내부거래')
def getval(t,k):
    try:return won(t,k,t.unit)
    except (KeyError,ValueError,ArithmeticError):return None
def cells(t,target):
    inline=re.search(r'단위[:：]?(백만원|천원|억원|원)',flat(t.text[:50]))
    if not t.unit and '단위' in t.text:
        inline=re.search(r'단위[:：]?(백만원|천원|억원|원)',flat(' '.join(t.grid[:2])))
    if inline:t.unit=inline[1]
    if t.unit not in SCALES:return []
    q=SCALES[t.unit]
    if not any(format(x,fmt) in t.text for x in {target//q,round(target/q),(target+q-1)//q} for fmt in [',','d']):return []
    _=t.grid
    return [k for k in t.cells if (v:=getval(t,k)) is not None and abs(v-target)<q and
            not re.search('^PFY|dTQQ_|dHYQ_',t.meta[k].get('ACONTEXT',''))]
def candidates(t,key,target):
    g=Grid(t);y,x=pos(key);v=g.val
    header=flat(t.text[:240]);pre=flat(t.pre[-92:])
    if '부문합계' in flat(t.text) and '품목별매출' in header:header=header.replace('판매경로별','')
    if BAD.search(header+pre[-42:]) or '계속영업과중단영업합계' in header or re.search('주요고객|거래처|주요매출처',pre[-48:]+header):return
    if not SALE.search(flat(t.text)+pre):return
    if '별도기준' in pre[-40:] or '별도재무제표기준' in flat(t.post[:48]):return
    def textkeys(keys):
        return [k for k in dict.fromkeys(keys) if k and v(k) and getval(t,k) is None
                and not re.fullmatch(r'[\d,.()%\-]+|\(?주석?\d+\)?[.:]?|[*※]\d+\)?',v(k))]
    def selectlabel(path):
        return next((k for k in path if not re.search(r'^(?:당기|당분기|당반기|전반기|당3분기|구분|3개월|누적|금액|매출액|수익|영업수익|매출|매출액비율|부문|지역|영업부문|전분기|금액\(원\))$|^제\d+기|^20\d\d년|단위[:：]',v(k))),None)
    def pack(items,mode,bonus=0):
        if not items or len({k for _,k in items})!=len(items):return
        rs=[]
        for label,k in items:
            if not label or GEO.search(v(label)) or TOTAL.search(v(label)) or '중단영업' in v(label):return
            num=getval(t,k)
            if num is None or not g.current(k):return
            rs.append(dict(name=t.cells[label],label=label,value=k,krw=num,raw=t.cells[k],table=t.id))
        if sum(r['krw'] for r in rs)>target+SCALES[t.unit]:
            for r in rs:
                if r['krw']>0 and re.fullmatch('내부거래제거|내부거래차감',flat(r['name'])):
                    r.update(krw=-r['krw'],sign='명시적 내부거래 제거액 차감')
        if abs(sum(r['krw'] for r in rs)-target)*2>len(rs)*SCALES[t.unit]:return
        if abs(sum(r['krw'] for r in rs)-getval(t,key))*2>(len(rs)+1)*SCALES[t.unit]:return
        labels={flat(r['name']) for r in rs if not ADJ.search(r['name'])}
        if not labels or any(re.search('지역별|국내외|단일시점|수익의구분|이행하는|시간에걸쳐|한시점|판관비|영업이익|순이익|매출원가',n) for n in labels):return
        if len(labels)<2 and mode not in ('단일 사업부','단일 수익유형'):return
        scope='사업부' if any(re.search('부문|사업부',n) for n in labels) or ('부문' in header+pre and mode=='상위 부문') or '부문합계' in flat(t.text) or ('영업수익' in row and '내부거래' in header) else '품목·수익유형'
        if any(re.search('고객과의계약|기타원천|기타수익원',n) for n in labels):scope='수익원 구분'
        elif all(re.search(r'매출|수익|^(제품|상품|기타)\*?$',n) for n in labels):scope='품목·수익유형'
        if any(re.search(r'㈜|주식회사|Co[.,]|Ltd|\(주\)',n) for n in labels):scope='법인별'
        if mode=='단일 사업부':scope=mode
        if scope!='법인별' and mode=='가로 부문 열' and re.search('부문|사업부|영업부문',pre+header) and not any('수익' in n or '매출' in n for n in labels):scope='사업부'
        score={'단일 사업부':49,'사업부':50,'법인별':18,'품목·수익유형':25,'수익원 구분':5}[scope]+bonus+int(t.section.startswith('N'))*2
        if all(re.fullmatch(r'(제품|상품|기타|용역|재화|수수료|서비스)(매출액?|수익)?',n) for n in labels):score-=9
        if mode=='상위 부문' and '사업부문별요약재무' in pre:score+=5
        yield dict(table=t.id,ref=key,unit=t.unit,rows=rs,amount=sum(r['krw'] for r in rs),method=mode,scope=scope,score=score)
    left=textkeys(g.at(y,j) for j in range(1,x))
    row=''.join(map(v,left))
    if re.search('단일(?:영업|사업)?부문',pre) and SALE.search(row):
        names=[k for k in t.cells if pos(k)[0]<y and re.fullmatch('.+부문',v(k)) and v(k) not in ('보고부문','사업부문','영업부문')]
        if len(names)==1:yield from pack([(names[0],key)],'단일 사업부')
    if re.search(r'영업수익|매출액',row) and re.search('사업부문별|사업부별',pre) and x==2:
        label=g.at(1,2)
        if re.search('사업|부문',v(label)) and not TOTAL.search(v(label)):
            yield from pack([(label,key)],'단일 사업부')
    if x>=3 and (SALE.search(row) or TOTAL.search(row)):
        items=[]
        for j in range(2,x):
            k=g.at(y,j)
            if not k or getval(t,k) is None or not g.current(k):continue
            path=textkeys(g.at(i,j) for i in range(1,y))
            if not period_matches(t,g,k,PERIOD_SPEC):continue
            if y>2 and TOTAL.search(row):
                path=textkeys(g.at(i,j) for i in range(1,min(4,y)) if len(set(g.at(i,k2) for k2 in g.cols))>1 and not any(getval(t,g.at(i,k2)) is not None for k2 in range(2,x+1)))
            label=selectlabel(reversed(path))
            if label and TOTAL.search(v(label)):continue
            items.append((label,k))
        yield from pack(items,'가로 부문 열',6 if '외부' in row else 2)
    if not TOTAL.search(row):return
    if '제품과용역' in header and y>=3 and g.val(g.at(y-1,1))=='매출할인' and g.val(g.at(y-2,1)) in row:
        discount=g.at(y-1,x)
        subtotal=g.at(y-2,x)
        if (getval(t,discount) or 0)<0 and getval(t,subtotal):
            pieces=[(g.at(2,j),g.at(y-2,j)) for j in range(2,x) if v(g.at(3,j))=='누적']
            if pieces and all(getval(t,k)!=None for _,k in pieces) and abs(sum(getval(t,k) for _,k in pieces)-getval(t,subtotal))*2<=len(pieces)*SCALES[t.unit]:
                yield from pack(pieces+[(g.at(y-1,1),discount)],'품목 및 매출할인',8)
    parts=[]
    for i in range(1,y):
        k=g.at(i,x)
        if not k or not g.current(k) or getval(t,k) is None or k==key or pos(k)!=(i,x):continue
        path=textkeys(g.at(i,j) for j in range(1,x))
        if not path:continue
        if any(BAD.search(v(l)) for l in path):continue
        parts.append((path,k))
    if not parts:return
    grouped=[(p[0],k) for p,k in parts if len(p)>1 and v(p[1])=='부문합계' and not TOTAL.search(v(p[0]))]
    if len(grouped)>=2:
        yield from pack(grouped,'부문별 순액 소계',12)
    if len(parts)==1 and len(parts[0][0])==1 and re.fullmatch('(상품|제품|용역)매출액?',v(parts[0][0][0])):
        yield from pack([(parts[0][0][0],parts[0][1])],'단일 수익유형')
    if ('매출액' in row or '영업수익' in row) and '순매출액' not in row:
        parts=[(p,k) for p,k in parts if '매출액' in [v(l) for l in p] or '영업수익' in [v(l) for l in p]]
    # Enumerate physical text columns. Header text is for display only.
    first_data=min((pos(k)[0] for _,k in parts),default=1)
    label_columns={}
    for col in sorted({pos(k)[1] for path,_ in parts for k in path}):
        headers=textkeys(g.at(h,col) for h in range(1,first_data))
        title=v(headers[-1]) if headers else ''
        mode=(title+' 열') if title and len(title)<=24 else f'C{col} 열'
        if mode in label_columns:
            mode+=f' C{col}'
        label_columns[mode]=col
    for mode in ['상위 부문',*label_columns,'세부 항목','품목별 소계']:
        items=[]
        for path,k in parts:
            sub=any(TOTAL.search(v(l)) for l in path)
            if sub!=(mode=='품목별 소계'):continue
            if mode=='품목별 소계':path=[l for l in path if not TOTAL.search(v(l))]
            adj=next((l for l in path if ADJ.search(v(l))),None)
            label=adj or selectlabel(reversed(path) if mode=='세부 항목' else path)
            if mode in label_columns and not adj:
                candidate=g.at(pos(k)[0],label_columns[mode])
                label=candidate if candidate in path else None
            items.append((label,k))
        yield from pack(items,mode,4 if mode=='상위 부문' else 7 if mode=='품목별 소계' and '부문합계' in flat(t.text) else 0)
def recover(a):
    f=Filing(a['code'],a['receipt'],extra_revenue=True)
    assert a['sha']==f.sha
    st=a['statement'];target=st.get('TQA',st.get('HYA'))
    hits=[];opts=[]
    if target and target>0 and target!=st.get('TQQ',st.get('HYQ')):
        for t in f.tables.values():
            title=f.sections[t.section][0]
            if st['scope']=='연결' and t.section.startswith('N') and '연결' not in f.sections['N0'][0]:continue
            for key in cells(t,target):
                hits.append(dict(table=t.id,cell=key,section=t.section,title=title,pre=t.pre[-110:],text=t.text[:160],unit=t.unit,raw=t.cells[key]))
                opts.extend(candidates(t,key,target))
    # A gross segment note and its reconciliation must share scope, period, unit and exact gross.
    for hit in hits:
        t=f.tables[hit['table']]
        if not t.section.startswith('N') or '조정' not in t.text or '누적' not in ' '.join(t.grid):continue
        y,x=pos(hit['cell'])
        if x!=4 or flat(t.cells.get(f'R{y}C1','')) not in ['수익','매출액','영업수익']:continue
        gross=getval(t,f'R{y}C2');adj=getval(t,f'R{y}C3')
        if not gross or not adj or adj>=0 or abs(gross+adj-target)*2>2*SCALES[t.unit]:continue
        for other in f.tables.values():
            if other.section!=t.section or other.unit!=t.unit or '보고부문' not in other.text:continue
            for k in cells(other,gross):
                y2,x2=pos(k)
                if flat(other.cells.get(f'R{y2}C1','')) not in ['수익','매출액','영업수익']:continue
                grid=Grid(other)
                for r in range(y2-1,0,-1):
                    labels=[grid.at(r,j) for j in range(2,x2)]
                    if len(set(labels))<2 or not all(grid.val(l).endswith('부문') for l in labels):continue
                    rs=[]
                    for j,l in enumerate(labels,2):
                        val=grid.at(y2,j)
                        if not grid.current(val) or getval(other,val) is None:break
                        rs.append(dict(name=other.cells[l],label=l,value=val,table=other.id,raw=other.cells[val],krw=getval(other,val)))
                    if len(rs)!=len(labels) or abs(sum(d['krw'] for d in rs)-gross)*2>len(rs)*SCALES[t.unit]:continue
                    val=f'R{y}C3'
                    rs.append(dict(name='연결조정',label='조정내역',table=t.id,value=val,raw=t.cells[val],krw=adj))
                    amount=sum(d['krw'] for d in rs)
                    if abs(amount-target)*2<=len(rs)*SCALES[t.unit]:
                        opts.append(dict(table=other.id+'+'+t.id,ref=hit['cell'],unit=t.unit,rows=rs,amount=amount,method='보고부문과 조정표 결합',scope='사업부',score=57))
                    break
    opts.sort(key=lambda x:-x['score'])
    return dict(code=a['code'],company=a['company'],receipt=a['receipt'],hits=hits,options=opts,approved=False,allow_theme=False)
def pipeline():
    DEST.mkdir(exist_ok=True)
    next_stage=s.read(ROOT/'downstream.json')
    for p in (ROOT/'python').glob('*.json'):
        a=s.read(p)
        if a.get('reason')!='누적 일치 표 미확보':continue
        record=recover(a)
        s.save(DEST/p.name,record)
        prev=next_stage[p.stem]
        if not record['options'] or prev.get('rows') and prev['state']!='재추출 잠정':continue
        best=record['options'][0]
        next_stage[p.stem]={**prev,**best,'state':'추가 탐색 잠정','approved':False,'allow_theme':False}
        next_stage[p.stem].pop('reason',None)
    s.save(ROOT/'downstream_recovery.json',next_stage)
    print(Counter(bool(s.read(p)['options']) for p in DEST.glob('*.json')))
if __name__=='__main__':pipeline()

