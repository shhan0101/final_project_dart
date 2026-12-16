"""Only Q3 DART tables, after the ordinary parser fails or returns one line."""
from revenue_rescue import Grid,pos,flat,re,SCALES,GEO,getval,cells,ADJ
from table_search50 import clean

def supplement(c,n,st,path):
    if st.get('TQA') or st.get('scope') not in ('연결','별도'):return st
    raw=(path/c/(n+'.xml')).read_text(encoding='utf-8-sig')
    j=2 if st['scope']=='연결' else 4
    linked=raw.partition('AASSOCNOTE="D-0-3-2-0"')[2].partition('AASSOCNOTE="D-0-3-3-0"')[0]
    if j==2 and linked and 'ConsolidatedMember' not in linked and '3개월' not in linked and len(linked)<3000:
        j=4
    sec=raw.partition(f'AASSOCNOTE="D-0-3-{j}-0"')[2].partition(f'AASSOCNOTE="D-0-3-{j+1}-0"')[0]
    for m in re.finditer(r'<TABLE .*?</TABLE>',sec,re.S):
        tab=m[0]
        ctx=flat(clean(sec[max(0,m.start()-1700):m.start()]))
        if not re.search(r'2026\.01\.01.*2026\.09\.30.*단위:원\)$',ctx):continue
        trs=re.findall(r'<TR\b.*?</TR>',tab,re.S)
        if len(trs)<3 or flat(clean(trs[1]))!='3개월누적3개월누적':continue
        header=flat(clean(trs[0]))
        periods=re.fullmatch(r'제(\d+)기3분기제(\d+)기3분기',header)
        if not periods or int(periods[1])!=int(periods[2])+1:continue
        tr=trs[2]
        if not re.match(r'^(?:Ⅰ\.)?(?:제품매출액|순매출액|매출액계|매출액?|영업수익|수익(?:합계)?)(?:\(주[^)]*\))?\d',flat(clean(tr))):continue
        vals=re.findall(r'<TE\b([^>]*)>(.*?)</TE>',tr,re.S)[1:]
        if len(vals)!=4:continue
        member='ConsolidatedMember' if j==2 else 'SeparateMember'
        if any('ACONTEXT=' in a and member not in a for a,v in vals[:2]):continue
        if j==4 and st['scope']=='연결' and not all('ACONTEXT=' in a for a,v in vals[:2]):continue
        if 'udf_IS_' in tr and '영업수익' not in flat(clean(tr)):continue
        if not all(re.search(r'ACODE="(?:ifrs-full_Revenue|entity\d+_SalesOfStatementOfComprehensiveIncomeAbstract|entity\d+_udf_IS_\d+_IncomeStatementAbstract)"',a) and 'ADECIMAL="0"' in a and re.fullmatch('[0-9,]+',clean(v)) for a,v in vals[:2]):continue
        if any('ACONTEXT=' in a and 'CFY2026d'+suffix+'_' not in a for (a,v),suffix in zip(vals,['TQQ','TQA'])):continue
        q,y=[int(clean(v).replace(',','')) for a,v in vals[:2]]
        return dict(st,scope='연결' if j==2 else '별도',TQA=y,TQQ=q,basis='3분기 손익계산서 당기 누적 열')
    return st

def detail(f,st):
    goal=st.get('TQA')
    if not goal or goal==st.get('TQQ'):return
    options=[]
    for t in f.tables.values():
        if st['scope']=='연결' and t.section.startswith('N') and '연결' not in f.sections['N0'][0]:continue
        h=flat(t.text[:110])
        if re.search('수주총액|생산실적|생산능력|지역별|판매경로|수익인식시점|주요고객|영업이익|연구개발비|수익인식기준',h):continue
        if not re.search('사업구분|사업부문|매출유형|매출구분|품목|주요제품|제품매출|기술이전수익|상품매출|공시금액|이전시기합계',h):continue
        for key in cells(t,goal):
            g=Grid(t);y,x=pos(key);v=g.val
            if x<2 or y<2:continue
            def at(i,j):return v(g.at(i,j))
            def prefix(i):return [k for k in dict.fromkeys(g.at(i,j) for j in range(1,x)) if k and v(k) and getval(t,k) is None]
            def pack(pairs,scope,why,score):
                if not pairs or len(set(k for l,k in pairs))!=len(pairs):return
                rs=[]
                for l,k in pairs:
                    if not l or not k or not g.current(k) or getval(t,k) is None:return
                    name=v(l)
                    if GEO.search(name) and not (name=='해외' and at(1,1)=='사업구분' and len(pairs)>3):return
                    if re.search(r'합계|소계|총계|^계$|전사$|연결실체|^매출액?$|^수익$|^영업수익$|^구분$|^제품$|^사업부문$|^영업부문$|^기타$' if len(pairs)==1 else r'합계|소계|총계|^계$|^전사$|연결실체|^매출액?$|^수익$|^영업수익$|^구분$',name):return
                    rs.append(dict(name=t.cells[l],label=l,value=k,table=t.id,raw=t.cells[k],krw=getval(t,k)))
                amount=sum(r['krw'] for r in rs)
                if abs(amount-goal)>SCALES[t.unit]*max(1,len(rs)/2) or abs(amount-getval(t,key))>SCALES[t.unit]*(len(rs)+1)/2:return
                if len(set(r['name'] for r in rs))<min(len(rs),2):return
                options.append(dict(table=t.id,unit=t.unit,rows=rs,amount=amount,scope=scope,method=why,score=score,ref=key))
            path=prefix(y)
            if not path:continue
            if '누적' in h and any(at(i,x)=='누적' for i in range(1,y)):
                types=[]
                for i in g.rows:
                    if i==y:continue
                    labels=[l for l in prefix(i) if re.fullmatch(r'(?:제품|상품|용역|기타)매출액?|기술이전수익|기타수익|재화의판매로인한수익',v(l))]
                    if labels:types.append((labels[-1],g.at(i,x)))
                if len(types)>=2:pack(types,'품목·수익유형','누적 열의 수익유형',61)
            if any(re.fullmatch('계|총합계|합계|매출총계|연결매출액',v(l)) for l in path):
                rows=[(i,g.at(i,x)) for i in range(2,y) if g.at(i,x) and getval(t,g.at(i,x))!=None and pos(g.at(i,x))==(i,x)]
                if at(1,1) in ('사업부문','사업구분'):
                    net=[(g.at(i,1),k) for i,k in rows if at(i,2)=='합계' and at(i,1) not in ('합계','소계','계')]
                    if x>=4 and at(1,3)=='품목':
                        sub=[(g.at(i,3),k) for i,k in rows if at(i,x-1) in ('합계','소계','계') and at(i,1)!='합계']
                        if len(sub)>=2:pack(sub,'품목·수익유형','품목별 내수·수출 소계',68)
                    if x>=5 and '거래처' in h:
                        sub=[(g.at(i,1),k) for i,k in rows if (at(i,3)==at(i,4)=='소계') or at(i,1)=='기타']
                        if len(sub)>=2:pack(sub,'사업부','사업부별 거래처 소계',72)
                    if x==4 and at(y,1)=='연결매출액':
                        sub=[(g.at(i,1) if at(i,1)=='연결조정' else g.at(i,2),k) for i,k in rows if (at(i,3)=='합계' and '합계' not in at(i,2)) or at(i,1)=='연결조정']
                        if len(sub)>=2:pack(sub,'품목·수익유형','매출유형별 소계와 연결조정',63)
                    if len(net)>=2:pack(net,'사업부','부문별 내부거래 차감 후 합계',90)
                    if at(1,1)=='사업구분' and '3분기' in h:
                        pack([(g.at(i,1),k) for i,k in rows if at(i,1)!='소계'],'사업부','사업구분 및 조정',80)
                for j in range(1,x):
                    if at(1,j) not in ('품목','제품명','구분','매출유형','주요품목'):continue
                    pairs=[(g.at(i,j),k) for i,k in rows]
                    if len(pairs)>=2 and (at(1,j)!='구분' or '매출유형' in h or all('매출' in at(i,j) for i,k in rows)):
                        pack(pairs,'품목·수익유형','당기 품목 열 검산',65 if at(1,j)=='품목' else 56)
            elif y in (2,3,4) and pos(path[0])[0]==y and not any(getval(t,g.at(i,x))!=None for i in g.rows if i!=y and g.at(i,x)):
                hd=at(1,1)
                if hd in ('사업부문','품목군','주요제품및서비스','매출구분','매출유형') or re.fullmatch('기술이전수익|제품매출등',v(path[0])):
                    label=next((l for l in path if at(1,pos(l)[1]) in ('품목','제품명') and hd=='매출유형'),path[0])
                    pack([(label,key)],'단일 사업부' if hd=='사업부문' else '단일 품목·수익유형','단일 명시 항목 · 세분 검토',10)
    if options:return max(options,key=lambda a:a['score'])

def choose(f,st,options):
    for opt in options:
        bad=False
        for row in opt['rows']:
            n=flat(row['name'])
            if n in ('총매출액','총매출','특정매입원가','전사','전체','연결실체','영업부문','연결실체,영업부문'):
                bad=True
            if n=='보고부문':
                g=Grid(f.tables[row['table']])
                i,x=pos(row['value']);j=pos(row['label'])[1]+1
                if j>=x or not g.val(g.at(i,j)) or getval(g.t,g.at(i,j))!=None:bad=True
        if not bad:return opt
        t=f.tables[opt['table']]
        if '순매출액' not in flat(t.text) or '소계' not in flat(t.text):continue
        g=Grid(t)
        for key in cells(t,st['TQA']):
            y,x=pos(key)
            if g.val(g.at(y,1))!='순매출액':continue
            for i in range(1,y-1):
                if g.val(g.at(i,2))!='영업부문':continue
                groups={}
                for j in range(2,x):
                    groups.setdefault(g.at(i+1,j),[]).append(j)
                parts=[]
                for label,cols in groups.items():
                    if not label or GEO.search(g.val(label)) or '합계' in g.val(label):break
                    js=cols if len(cols)==1 else [j for j in cols if '소계' in g.val(g.at(i+2,j))]
                    if len(js)!=1:break
                    k=g.at(y,js[0])
                    if not k or not g.current(k) or getval(t,k)==None:break
                    parts.append(dict(name=t.cells[label],label=label,value=k,table=t.id,raw=t.cells[k],krw=getval(t,k)))
                if len(parts)!=len(groups) or len(parts)<2:continue
                amount=sum(r['krw'] for r in parts)
                if abs(amount-st['TQA'])*2<=len(parts)*SCALES[t.unit]:
                    return dict(opt,rows=parts,amount=amount,method='부문별 순매출액 · 하위 소계 선택',scope='사업부',ref=key)


