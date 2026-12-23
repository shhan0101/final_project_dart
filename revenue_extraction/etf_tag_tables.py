from etf_tag_report import *
CONT='ContinuingAndDiscontinuedOperationsAxis'
def cross(fs,ref,*,defer_discontinued=False):
    groups=defaultdict(list)
    for f in fs:
        d=f['dims']
        if (SEG not in d or SC in d or item_table(f) or not concept(f) or len(d)<2
            or not set(d)<={SEG,PROD,'GeographicalAreasAxis','TimingOfTransferOfGoodsOrServicesAxis',CONT}):continue
        groups[f['table'],f['code'],tuple(sorted(d))].append(f)
    out=[]
    for (tid,code,axes),rows in groups.items():
        if not all(ok(f) for f in rows) or len({f['ctx'] for f in rows})!=len(rows):continue
        ad=[]
        notes=['교차표에서 부문별 집계']
        if CONT in axes and not defer_discontinued:
            bridges=[f for f in fs if f['code']==code and f['dims']=={CONT:'DiscontinuedOperationsMember'} and ok(f)]
            for b in bridges:
                if any(x['table']==b['table'] and x['code']==code and set(x['dims'])=={CONT} and x['dims'][CONT]==rows[0]['dims'][CONT] and ok(x) and near(rows,x) for x in fs):
                    ad=[b]
                    notes.append('동일 합계의 조정표에서 중단영업 차감')
                    break
        out.append(dict(table=tid,code=code,parts=rows,adjustments=ad,extra=[],excluded=[],anchors=[],
                        passed=bool(ref and near(rows+ad,ref)),gap=value(rows+ad)-ref['won'] if ref else None,
                        notes=notes,reason='',alt=False))
    return sorted(out,key=lambda x:not x['passed'])

def headers(f):
    return [v for p in f['paths'] for _,v in p]

SKIP=re.compile(r'^(?:부문|부문의합계|보고부문|주요부문|영업부문|사업부문|재화나용역의이전시기합계|부문합계|공시금액|수익|영업수익|매출액?|순매출액|총매출액|총부문수익|외부매출액|부문간수익|고객과의계약에서생기는수익|누적|3개월|당분기|구분|연결|합계|제품과용역합계|보고부문의합계|기업전체|부문의합계합계|중요한조정사항)$')
AXIS={SEG:('부문','보고부문','사업부문','영업부문'),PROD:('제품과용역','제품및서비스','제품과서비스','제품및용역','제품이나용역'),OB:('수행의무','수행의무의식별')}
AXIS[PROD]+= ('재화와용역매출','주요제품','주요재화및용역')
def name(f,axis,deep=False):
    for path in f['paths']:
        if axis==PROD and SEG not in f['dims'] and any(flat(v)=='보고부문' for _,v in path):
            idx=next(i for i,(_,v) in enumerate(path) if flat(v)=='보고부문')
            if idx+2<len(path):return ' / '.join(v for _,v in path[idx+1:idx+3])
        start=[i for i,(_,v) in enumerate(path) if flat(v) in AXIS[axis]]
        if not start:continue
        choices=[]
        for k,v in path[start[-1]+1:]:
            s=flat(v)
            if s in ('지역','재화나용역의이전시기','부문의합계','판매망','판매경로') or any(s in ts for ax,ts in AXIS.items() if ax!=axis):break
            if axis==SEG and '사업부는' in v:return v.split('사업부는')[0]+'사업부'
            if not SKIP.fullmatch(s) and '합계' not in s and not s.startswith('계속영업(') and len(v)<55:choices.append(v)
        if choices:
            if deep and len(choices)>1:return ' / '.join(dict.fromkeys(choices[:2]))
            return choices[0 if axis==SEG else -1]
    if axis==SEG:
        if title(f)=='구분' and len(f['paths'][0])>1:return f['paths'][0][-1][1]
        for path in f['paths']:
            for k,v in path:
                if not SKIP.fullmatch(flat(v)) and not re.search('합계|수익|매출|계속영업|지역$|재화나용역|제품과용역|^당기|^주요재화',flat(v)) and len(v)<50:return v
    if axis==PROD and SEG not in f['dims']:
        names=[v for v in headers(f) if not SKIP.fullmatch(flat(v)) and '합계' not in v and len(v)<55]
        if names:return names[-1]
    member=f['dims'].get(axis,'명칭 미확인')
    if member in ('ReportableSegmentsMember','OperatingSegmentsMember'):return '보고부문 (상세명 미기재)'
    return member.split('Member')[0][:55] or '명칭 미확인'

def segment_names(rows):
    labels={r['dims'][SEG]:name(r,SEG) for r in rows}
    counts=Counter(labels.values())
    for r in rows:
        k=r['dims'][SEG]
        if counts.get(labels[k],0)>1:labels[k]=name(r,SEG,True)
    return labels

def cause(h):
    if h['reason']:return h['reason']
    if h['gap'] is None:return '전사 매출 태그 미확정'
    if h['passed']:return '. '.join(h['notes']) or '공시 표시단위 내 일치'
    f=h['parts'][0]
    text=flat(f['head']+f['pre'][-80:])
    if 'ContractsWithCustomers' in h['code']:return '고객계약수익 기준. 전사와 범위 차이 확인 필요'
    if 'TotalRevenue' in h['code'] or 'NotEliminated' in h['code']:return '총매출 또는 내부거래 제거 전 금액'
    if '부문계' in text or '소계' in text:return '소계와 하위 항목 중복 가능'
    if '부문간내부매출' in text:return '부문간 내부매출 조정표'
    if '비금융사업부' in text:return '비금융사업부에 한정'
    if h['code'].startswith('entity'):return '기업 확장 태그의 수익 항목 범위 확인 필요'
    if '지역' in text:return '지역별 표의 부문 범위와 연결조정 확인 필요'
    return '사업부 범위 또는 연결조정 확인 필요'

def details(fs,ref):
    groups=defaultdict(list)
    for f in fs:
        if not concept(f) or not ok(f):continue
        d=f['dims']
        if PROD in d:axis=PROD
        elif OB in d:axis=OB
        elif SEG in d and item_table(f) and set(d)=={SEG}:axis=SEG
        else:continue
        if SC in d and d[SC]!=OP:continue
        if any(TOTAL.match(v) or adjustment(v) for v in d.values()):continue
        role='수행의무' if axis==OB else '품목' if axis==SEG else '제품서비스'
        if SEG in d and axis!=SEG:role='사업부별 '+role
        groups[role,axis,f['table'],f['code'],tuple(sorted(d))].append(f)
    by_role=defaultdict(list)
    for (role,axis,tid,code,axes),rows in groups.items():
        if len({f['ctx'] for f in rows})!=len(rows):continue
        # Collapse geography/timing within a single view only.
        cells=defaultdict(list)
        for f in rows:
            d=f['dims']
            cells[d.get(SEG,'') if axis!=SEG else '',d[axis]].append(f)
        valid=bool(ref and near(rows,ref))
        rank=(not valid,SC in axes,len(axes),code!='ifrs-full_Revenue',-len(cells))
        by_role[role].append((rank,axis,cells,rows))
    return {r:min(gs,key=lambda v:v[0]) for r,gs in by_role.items()}

def run():
    companies=[];segments=[];products=[];obligations=[];cases=[];evidence=[]
    for a in load():
        scope,ref,fs=company(a)
        gs=split(fs,ref) or cross(fs,ref)
        g=gs[0] if gs else None
        ds=details(fs,ref)
        unit=currency_of(ref['unit']) if ref else 'KRW'
        ident=[a['stock'],a['name']]
        total=ref and ref['won']
        why=[]
        groups={}
        labels={}
        if not a['kind']:why.append('9월 보고서 미수집')
        elif a['kind']!='분기':why.append('반기 보고서만 있어 기간 제외')
        elif not ref:
            first=next((f for f in a['facts'] if f['stmt'] and f['scope']==scope),None)
            why.append('전사 매출 태그 미확정. 첫 항목 '+(title(first) if first else '미확인'))
        def evidence_rows(role,rows):
            for f in rows:evidence.append(ident+[role,unit,f['won'],address(f),f['unit'],f['raw'],f['code'],f['ctx'],' / '.join(headers(f)),a['receipt']])
        if ref:evidence_rows('전사',[ref])
        base=adjust=extra=gap=tol=count=rawgap=None
        status='부문 미확보' if ref else '전사 미확보'
        if not a['kind'] or a['kind']!='분기':status='기간 제외'
        if g:
            ps,ad,ex=g['parts'],g['adjustments'],g['extra']
            groups=defaultdict(list)
            for f in ps:groups[f['dims'][SEG]].append(f)
            labels=segment_names(ps)
            for f in ex:groups[next(iter(f['dims'].values()))].append(f)
            count=len(groups)
            base=value(ps);adjust=value(ad);extra=value(ex)
            used=ps+ad+ex
            assert len({address(f) for f in used})==len(used)
            if ref:
                gap=g['gap'];rawgap=base-total
                tol=(sum(f['scale'] for f in used)+ref['scale'])//2
                status='불일치' if not g['passed'] else '조정 후 일치' if not near(ps,ref) else '단순합 일치'
                assert gap==base+adjust+extra-total and (abs(gap)<=tol)==g['passed']
            why.extend(g['notes'])
            if ad:
                why.append('공시 조정 '+', '.join(dict.fromkeys(adjname(f) for f in ad)))
            if len(gs)>1 and any(not h['passed'] and h['gap'] is not None for h in gs[1:]):
                why.append('다른 매출 기준은 후보표 참조')
            for m,rows in groups.items():
                segments.append(ident+[labels[m],unit,value(rows),', '.join(map(address,rows)),status,scope])
            for role,rows in [('부문',ps),('추가수익',ex),('공시조정',ad),('제외',g['excluded']),('조정근거',g['anchors'])]:evidence_rows(role,rows)
            for j,h in enumerate(gs):
                cases.append(ident+['채택' if not j else '비교',h['table'],unit,value(h['parts']),value(h['extra']),value(h['adjustments']),h['gap'],h['reason'] or ('전사 미확보' if not ref else '일치' if h['passed'] else '차이'),cause(h),h['code'],', '.join(address(f) for f in h['parts']+h['adjustments']+h['extra'])])
        elif ref:why.append('동일 범위 부문 매출 조합 미확보')
        for role,(rank,axis,cells,rows) in ds.items():
            target=obligations if axis==OB else products
            check='전사 미확보' if not ref else '전사합 일치' if not rank[0] else '범위 확인'
            subnames=segment_names(rows) if '사업부별' in role else {}
            for (seg,key),rr in cells.items():
                f=rr[0]
                sub=subnames.get(seg)
                links=[m for m,n in labels.items() if m==seg or (sub and flat(n)==flat(sub))]
                delta=None
                if seg and len(links)==1:
                    block=[r for r in rows if r['dims'][SEG]==seg]
                    delta=value(block)-value(groups[links[0]])
                item=name(f,axis)
                kind='제품표 조정' if re.search('연결조정|부문간제거',flat(item)) else role
                target.append(ident+[kind,sub,item,unit,value(rr),check,', '.join(map(address,rr)),scope,delta])
            evidence_rows(role,rows)
        companies.append(ident+[scope,unit if ref or g or ds else None,total,count,base,rawgap,extra,adjust,gap,tol,status,
            sum(len(v[2]) for k,v in ds.items() if '수행의무' not in k) or None,
            sum(len(v[2]) for k,v in ds.items() if '수행의무' in k) or None,
            '. '.join(why),a['receipt'],address(ref) if ref else None,g and g['table']])
    return dict(기업별검산=companies,사업부=segments,제품서비스=products,수행의무=obligations,후보표=cases,셀근거=evidence)

def adjname(f):
    d=f['dims']
    m=d.get(SC,d.get(SEG,d.get(CONT,'')))
    if 'Discontinued' in m:return '중단영업'
    if 'Intersegment' in m:return '부문간 제거'
    if 'Unallocated' in m:return '미배분'
    return '연결 및 기타 조정'

if __name__=='__main__':
    report=run()
    for k,v in report.items():print(k,len(v),len({r[0] for r in v}))
    print(Counter(r[12] for r in report['기업별검산']))
    for r in report['기업별검산']:
        if r[12]=='불일치':print(r)
    p=OUT/'tables.json'
    p.write_text(json.dumps(report,ensure_ascii=False),encoding='utf8')
    paths=[OUT/n for n in ('settings.json','facts.jsonl','tables.json')]
    paths.extend(Path(n+'.py') for n in ('etf_tag_scan','etf_tag_report','etf_tag_tables','stage1_axes','axis828_reconcile','table_search50','extract_selected','verify_selected'))
    manifest={f.name:sha(f.read_bytes()) for f in paths}
    (OUT/('frozen-'+manifest[p.name]+'.json')).write_text(json.dumps(manifest,indent=2),encoding='utf8')
