"""Export source rows and annotate evidence; never change the original 828 checks."""
from axis828_reread import (DEST, DOC, SEG, PROD, SC, ADJ, AXES, SCALE, load, compact, pos,
                            digest, Grid, ROOT)
from collections import Counter,defaultdict
import json,csv,re
DATA=load()
R=json.loads((DEST/'reread.json').read_text(encoding='utf8'))
S=[x for x in R if x['facts']]
X=[x for x in R if x['xml']]
assert len(S)==313 and len(X)==222
def options(x):
    d=DATA[x['code']]
    return d['axes'][SEG]['checks']
def candidate(e,o):
    name=compact(e['name'])
    if not re.search('[가-힣A-Za-z0-9]',name) or re.fullmatch(r'(제품|상품|재화|용역)(의)?(등|공급|판매|수익|매출액?)?|제상품|제품상품|제품/상품|상품외|종속회사|지배회사|별도|연결',name):return False
    if e['won']<=0 or re.search('조정|제거|상계|기타|^계$|^합계|소계|^내수|^수출|^국내|^해외|^보고부문$|^제품$|^상품$|^매출|^사업부문$|^구분$|^용역$|^서비스$|^제[ㆍ·/]?상품$|^합산|고객과의계약',name):return False
    if re.search(r'^(한국|미국|국내|해외|중국|동남아|베트남|일본|미주|아시아|유럽|본사|기타지역)(사업|지역|법인|부문|시장|$)',name):return False
    h=compact(e['lh'])
    if o['axis']==PROD:
        return bool(re.search('품목|제품명|주요제품|제품군|주요상품',h))
    if re.search(r'㈜|주식회사|\(주\)|Co[.,]|Ltd|지배기업|종속기업|연결회사',name,re.I):return False
    if '가로 부문' in o['method']:
        return bool(re.search('부문|사업',name) or re.search('부문별|사업부문|영업부문|보고부문',o['header']+compact(o['pre'][-50:])))
    return bool(re.search('사업부|영업부문|보고부문|사업구분|^부문',h) or re.search('사업부|부문$',name))
def xmlreview(x,o):
    assert not o['errors'],(x['code'],o['errors'])
    es=o['entries']
    axis=o['axis']
    text=compact(o['pre'][-100:]+o['lead'][-200:])
    names={compact(e['name']) for e in es if candidate(e,o)}
    reasons=[]
    if len(names)<2:reasons.append('구분 근거 2개 미만')
    if re.search('지역별|국가별|판매경로별|수익인식시점별|주요고객별|고객별매출',text):reasons.append('다른 구분 혼재')
    if re.search('별도재무제표|별도기준|개별기준',text) and DATA[x['code']]['st']['scope']=='연결':reasons.append('범위 확인')
    if not re.search('매출|판매실적|영업수익|고객과의계약|수익',text+o['header']):reasons.append('매출 제목 확인')
    if any(re.search('3개월|전분기|직전분기|전년동기|2025년',compact(e['vh']).split('/')[0]) for e in es):reasons.append('기간 확인')
    if axis==SEG and any(re.search('회사명|기업명|법인명|사업회사|사업장',compact(e['lh'])) for e in es):reasons.append('법인·사업장 구분 확인')
    if axis==SEG and any(re.search('본사부문|국내법인|^해외법인|^(한국|미국|중국)내|종속회사',n) or compact(DATA[x['code']]['name']) in n for n in names):reasons.append('지역·법인 확인')
    if axis==SEG and any(e['name']=='종속회사' for e in es):reasons.append('법인 혼재')
    return reasons
def keyname(f):
    if SEG not in f['dims']:return '전사 조정', ''
    for path in f['path']:
        for i,(k,v) in enumerate(path):
            if compact(v) in ('부문','영업부문','보고부문','사업부문','영업부문별','보고부문별','구분,부문'):
                for k2,v2 in path[i+1:]:
                    if compact(v2).startswith('계속영업('):continue
                    if not re.fullmatch('보고부문|부문|영업부문|영업부문별|누적|3개월|당분기|당기|주요부문|구분|부문의합계|부문별|주요사업부문',compact(v2)):
                        return v2,k2
    for path in f['path']:
        for k,v in path:
            if len(v)<70 and not re.search('매출|수익|전기|전분기|3개월|누적|당분기|구분|기간에걸쳐|한시점|합계|부문간|영업손익|보고부문$|제품과용역|재화나용역|연결실체|조정사항|^부문$|^영업부문$|^계속영업',compact(v)):
                return v,k
    return '', ''
def role(f,label):
    m=f['dims'].get(SEG,'')
    if not m:return '전사조정'
    if re.search(r'^(?:TotalOf|Subtotal|SegmentsTotal|TotalSegments|SumOf|AllContinuingOperations|TotalReportable|ReportableSegmentsTotal)',m,re.I) or re.search('합계|소계|^전체$|보고부문계$|부문계$',compact(label)):return '소계의심'
    if f['dims'].get(SC) in ADJ or re.search('^(Elimination|ConsolidationAdjustment|Intersegment|MaterialReconciling)',m) or re.search('조정|내부거래|제거',label):return '조정후보'
    if set(f['dims'])-{SEG,SC}:return '교차분류'
    if not label:return '이름확인'
    return '부문후보'

def writecsv(p,cols,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(cols.split())
        for row in rows:
            assert len(row)==len(cols.split()),(p,len(row))
            writer.writerow(["'"+s if isinstance(s,str) and s.startswith(('=','+','@')) else s for s in row])
def url(d):
    return 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+d['receipt']
def common(d):return [d['code'],d['name'],d['receipt'],d['st']['scope'],d['st'].get('TQA','')]
def clean_group(g,fs):
    return [f for k,v in g['cells'] for f in fs if (f['table'],f['cell'],f['won'])==(g['table'],k,v)]
def review_groups(x):
    d=DATA[x['code']]
    sets=[]
    for i,g in enumerate(options(x),1):
        rows=clean_group(g,x['facts'])
        assert len(rows)==len(g['cells'])
        reasons=[]
        if not g['ok']:reasons.append('1% 이상')
        if not g['exact']:reasons.append('반올림 범위 초과')
        if d['axes'][SEG]['mixed']:reasons.append('다른 묶음과 판정 혼재')
        names=[]
        members=[]
        for f in rows:
            label=keyname(f)[0]
            typ=role(f,label)
            if typ=='부문후보':
                names.append(compact(label))
                members.append(f['dims'][SEG])
                if len(label)>36:reasons.append('이름 확인')
            if typ in ['이름확인','소계의심','교차분류']:reasons.append(typ)
            if f['neg']=='Y':reasons.append('부호 확인')
        if len(set(names))<2 or len(set(names))!=len(names):reasons.append('부문명 중복·부족')
        sets.append((g,rows,sorted(set(reasons)),i))
    # One candidate group per issuer. Prefer full revenue over customer-contract revenue.
    eligible=[s for s in sets if not s[2]]
    choice=None
    if eligible:
        eligible.sort(key=lambda s:(s[0]['code']!='ifrs-full_Revenue',int(s[0]['table'][1:])))
        peers=[s for s in eligible if s[0]['code']==eligible[0][0]['code']]
        signatures={tuple(sorted((f['dims'].get(SEG,''),f['won']) for f in s[1])) for s in peers}
        if len(signatures)==1:choice=peers[0][3]
        else:
            for s in eligible:s[2].append('동일 계정 구성 상이')
    return sets,choice

def publish():
    rows=[];selected=[];indexes=[];xmlrows=[];byfirm=[];status=Counter()
    head='코드 기업 접수번호 범위 전사누적원'
    for x in S:
        d=DATA[x['code']]
        groups,choice=review_groups(x)
        refs={}
        for g,fs,warnings,i in groups:
            for f in fs:
                refs.setdefault((f['table'],f['cell']),[]).append((i,warnings,g))
        a=d['axes'][SEG]
        current='대표묶음' if choice else '혼재' if a['mixed'] else '보수적 보류' if a['status']=='통과' else a['status']
        status[current]+=1
        chosen=[s for s in groups if s[3]==choice]
        indexes.append(common(d)+[current,a['status'],a['hits'],len(groups),chosen[0][0]['table'] if choice else '',
            chosen[0][0]['total'] if choice else '',chosen[0][0]['diff'] if choice else '',
            '/'.join(sorted(set(q for g,fs,ws,i in groups for q in ws))) if not choice else '',url(d),d['sha']])
        for f in x['facts']:
            label,loc=keyname(f)
            kind=role(f,label)
            links=refs.get((f['table'],f['cell']),[])
            take=choice in [n for n,_,_ in links]
            row=common(d)+[current,'Y' if take else 'N',kind,label,loc,f['won'],f['unit'],f['original'],f['table'],f['cell'],f['line'],
                f['code'],f['dims'].get(SEG,''),f['dims'].get(SC,''),f['ctx'],f['neg'],
                ';'.join(str(n) for n,_,_ in links),*[' > '.join(v for k,v in p) for p in f['path']],url(d)]
            rows.append(row)
            if take:selected.append(row)
    fh=head+' 기업판정 대표묶음 행역할 부문명후보 이름셀 금액원 단위 원문금액 표 금액셀 표시작행 계정 부문멤버 조정멤버 문맥 부호반전 원검산묶음 위쪽제목 왼쪽제목 공시'
    writecsv(DEST/'all_facts.csv',fh,rows)
    writecsv(DEST/'selected.csv',fh,selected)
    writecsv(DEST/'issuers.csv',head+' 보수판정 원판정 양수태그수 검산묶음수 대표표 대표합계원 차액원 보류사유 공시 XML_SHA256',indexes)
    for x in X:
        d=DATA[x['code']]
        good={}
        problems=set()
        for i,o in enumerate(x['xml'],1):
            reasons=xmlreview(x,o);problems.update(reasons)
            if not reasons:good.setdefault(o['axis'],o)
            for e in o['entries']:
                xmlrows.append(common(d)+[i,AXES[o['axis']],o['table'],o['line'],o['method'],e['name'],e['label'],e['key'],e['raw'],o['unit'],e['won'],o['total'],o['total']-d['st']['TQA'],e['lh'],e['vh'],' / '.join(reasons) or '구분 단서 확인',url(d)])
        bucket='사업부+품목' if len(good)==2 else '사업부' if SEG in good else '품목' if PROD in good else '추가 검토'
        status[bucket]+=1
        o=good.get(SEG,good.get(PROD,x['xml'][0]))
        labels=list(dict.fromkeys(e['name'] for e in o['entries'] if e['won']>0))
        byfirm.append(common(d)+[bucket,len(x['xml']),o['table'],o['line'],' / '.join(labels)[:240],o['total'],o['total']-d['st']['TQA'],
            ' / '.join(sorted(problems)) if not good else '',url(d),d['sha']])
    writecsv(DEST/'xml_222.csv',head+' 구분확인 후보수 예시표 표기준행 항목명예시 합산원 차액원 보류사유 공시 XML_SHA256',byfirm)
    writecsv(DEST/'xml_cells.csv',head+' 후보번호 축 표 표기준행 방식 항목명 이름셀 금액셀 원문금액 단위 금액원 후보합산원 차액원 이름열머리글 금액열머리글 구분검사 공시',xmlrows)
    print(status,len(selected),len(rows),len(xmlrows))
    print(Counter(r[7] for r in selected))
if __name__=='__main__':publish()
