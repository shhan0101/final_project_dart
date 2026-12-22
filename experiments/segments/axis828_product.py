"""Two-stage product reconciliation and independent verification of untagged body tables."""
from axis828_v2 import BASE, ROOT, collect, digest, ProcessPoolExecutor
from axis828_report import SEG, PROD, SC, SCALE, ADJ, CON, audit, tags, fallback
from axis828_reconcile import reconcile, near, value, OP
from collections import defaultdict, Counter
from pathlib import Path
import re, json, csv, sys, hashlib

REV = 'ifrs-full_Revenue'
CONTRACT = REV+'FromContractsWithCustomers'
REPORT = '_ifrs-full_CarryingAmountAccumulatedDepreciationAmortisationAndImpairmentAndGrossCarryingAmountAxis_dart_ReportedAmountMember'
EXTRA = re.compile('OtherRevenue$|RentalIncome|LeaseRevenue|ServicesRental|ShareOfProfitLossOfAssociates|'
                   'ShareOfProfitLossOfEquity|EquityMethodProfit|HedgeGains|GainsLossesOnHedges|'
                   'GainsLossesOnFairValueAdjustmentBiologicalAssets|RevenueFromOtherSources|'
                   'RevenueFromOtherThanContracts|Totalrevenuefromothersources', re.I)
DIM = re.compile(r'_(?:ifrs-full|dart|entity\d+)_([A-Za-z0-9]+Axis)_(?:ifrs-full|dart|entity\d+)_(.+?)(?=_(?:ifrs-full|dart|entity\d+)_[A-Za-z0-9]+Axis_|$)')


def dimensions(tail):
    if tail in ('', REPORT):
        return {}
    matches = list(DIM.finditer(tail))
    dims = dict(m.groups() for m in matches)
    if ''.join(m[0] for m in matches)!=tail or len(matches)!=len(dims):
        return None
    return dims


def read_facts(t, tid, prefix):
    from axis828_reread import won
    if t.unit not in SCALE:
        return
    for cell, attr in t.meta.items():
        ctx = attr.get('ACONTEXT','')
        if not ctx.startswith(prefix) or attr.get('ANEGATED')=='Y':
            continue
        dims = dimensions(ctx[len(prefix):])
        if dims is None or set(dims)-{PROD,SC}:
            continue
        code = attr.get('ACODE','')
        if not (code in (REV,CONTRACT) or EXTRA.search(code) or
                re.search('RevenueFromSaleOfGoods|FinanceIncomeOnNetInvestmentInFinanceLease|OperatingLeaseIncome',code)):
            continue
        amount = won(t.cells[cell], t.unit)
        if amount is None or t.cells[cell].strip() in ('-','–','—'):
            continue
        yield dict(table=tid,cell=cell,code=code,ctx=ctx,dims=dims,won=amount,
                   scale=SCALE[t.unit],raw=t.cells[cell],line=t.line,paths=t.paths(cell))


def bridges(ref, facts):
    """A single disclosed revenue composition, never a subset search for a residual."""
    by_table = defaultdict(list)
    for f in facts:
        if not f['dims']:
            by_table[f['table']].append(f)
    choices = {}
    for rows in by_table.values():
        extras = [f for f in rows if EXTRA.search(f['code'])]
        if not extras:
            continue
        # Verify the disclosed subtotal against all its components before counting it once.
        totals = [f for f in extras if 'totalrevenuefromothersources' in f['code'].lower()]
        if totals:
            children = [f for f in rows if f not in totals and f['code'] not in (REV,CONTRACT)]
            if len(totals)!=1 or not children or not near(children,totals[0]):
                continue
            extras = totals
        biological = [f for f in extras if 'BiologicalAssets' in f['code']]
        if biological:
            sales = [f for f in rows if 'RevenueFromSaleOfGoods' in f['code'] or f['code']=='ifrs-full_OtherRevenue']
            if not sales or not near(sales,ref):
                continue
            extras = biological
        if len(set(f['code'] for f in extras))!=len(extras):
            continue
        contracts = [f for f in rows if f['code']==CONTRACT]
        revenues = [f for f in rows if f['code']==REV]
        if contracts:
            if len(contracts)!=1 or not near([ref],contracts[0]):
                continue
            if len(revenues)>1 or (revenues and not near(contracts+extras,revenues[0])):
                continue
        elif not (len(extras)==1 and (
                'totalrevenuefromothersources' in extras[0]['code'].lower() or
                ('BiologicalAssets' in extras[0]['code'] and len(revenues)==1
                 and near([ref]+extras,revenues[0])))):
            continue
        choices[tuple(sorted((f['code'],f['won']) for f in extras))] = extras
    outside = [f for f in facts if f['code']==REV and set(f['dims'])=={PROD}
               and re.search('NotIncludedInRevenueFromContractsWithCustomers',f['dims'][PROD],re.I)]
    if outside and len(set(f['ctx'] for f in outside))==len(outside):
        choices['outside'] = outside
    if len(choices)>1:
        raise ValueError('상충하는 조정 근거')
    return next(iter(choices.values()),[])


def products(facts, target):
    groups = defaultdict(list)
    for f in facts:
        if (PROD in f['dims'] and f['dims'].get(SC,OP)==OP and f['code'] in (REV,CONTRACT)):
            groups[f['table'],f['code'],SC in f['dims']].append(f)
    checks = []
    for (tid,code,gross),rows in groups.items():
        if sum(f['won']>0 for f in rows)<2:
            continue
        g = dict(table=tid,code=code,gross=gross,parts=rows,ok=False,stage1=False)
        checks.append(g)
        try:
            totals = [f for f in rows if re.match(r'^(TotalProductsAndServices|SubtotalOfProductsAndServices)Member',f['dims'][PROD])]
            parts = [f for f in rows if f not in totals]
            if len(totals)>1 or (totals and not near(parts,totals[0])):
                raise ValueError('소계 충돌')
            if sum(f['won']>0 for f in parts)<2 or len(set(f['ctx'] for f in parts))!=len(parts):
                raise ValueError('독립 항목 부족 또는 중복')
            adjustments = [f for f in facts if gross and f['table']==tid and f['code']==code
                           and f['dims'].get(SC) in ADJ]
            if len({f['ctx'] for f in adjustments})!=len(adjustments):
                raise ValueError('조정 중복')
            if any(PROD in f['dims'] for f in adjustments) and any(PROD not in f['dims'] for f in adjustments):
                raise ValueError('조정 합계와 세부 혼재')
            base = parts+adjustments
            g.update(parts=parts,excluded=totals,adjustments=adjustments,base=value(base))
            refs = [f for f in facts if not f['dims'] and f['code']==code]
            local = [f for f in refs if f['table']==tid]
            # Prefer a breakdown explicitly connecting contracts and other income to revenue.
            compositions = [f for f in refs if code==CONTRACT and any(
                x['table']==f['table'] and not x['dims'] and x['code']==REV for x in facts)
                and any(x['table']==f['table'] and not x['dims'] and EXTRA.search(x['code']) for x in facts)]
            candidates = local or compositions or refs
            if not candidates or any(not near(base,f) for f in candidates):
                raise ValueError('동일 계정 합계 미확보 또는 불일치')
            ref = candidates[0]
            g.update(stage1=True,ref=ref)
            extra = bridges(ref,facts) if code==CONTRACT else []
            diff = value(base+extra)-target
            g.update(extra=extra,diff=diff,ok=abs(diff)*100<target,
                     exact=2*abs(diff)<=sum(f['scale'] for f in base+extra))
        except ValueError as e:
            g['reason'] = str(e)
    return checks


def check_xml(d, axis, o, tables):
    from axis828_reread import compact, won, pos
    reasons = []
    entries = []
    labels = set()
    target = d['st']['TQA']
    for row in o['rows']:
        tid = row.get('table',o['table'])
        t = tables[tid]
        k, label = row['value'], row['label']
        raw = t.cells.get(k,'')
        name = compact(t.cells.get(label,''))
        amount = won(raw,o['unit'])
        if amount is not None and row.get('sign') and re.search('내부거래제거|내부거래차감',name):
            amount = -abs(amount)
        meta = t.meta.get(k,{})
        if meta.get('ACONTEXT') or meta.get('ACODE'):
            reasons.append('태그 혼재')
        if not name or name!=compact(row['name']) or amount!=row['krw'] or t.unit!=o['unit']:
            reasons.append('원문 셀·단위 대조')
        def headings(key):
            y,x = pos(key)
            return '/'.join(dict.fromkeys(compact(t.cells.get(t.refs.get((i,x)),'')) for i in range(1,min(5,y))))
        head = headings(label)
        vh = headings(k)
        pre = compact(t.pre[-130:])
        context = pre+o['header']
        if re.search('지역별|국가별|판매경로별|수익인식시점별|주요고객별|고객별매출',context):
            reasons.append('타 분류')
        if d['st']['scope']=='연결' and re.search('별도재무제표|별도기준|개별기준',context):
            reasons.append('연결 범위')
        if not re.search('매출|판매실적|영업수익|수익',context):
            reasons.append('매출 제목')
        if (re.search('3개월|전분기|직전분기|전년동기|2025년',vh)
                or not re.search('당분기|당기|2026|26[./]0?1|누적|3분기',vh+pre)):
            reasons.append('기간 확인')
        if amount and amount>0 and not re.search('합계|소계|조정|상계|제거|내부거래|^기타$|^계$',name):
            if (re.fullmatch(r'(제품|상품|용역|재화|서비스)(의)?(판매|제공|매출액?)?|내수|수출',name)
                    or (axis==SEG and compact(d['name']) in name)):
                reasons.append('유형 또는 법인명')
            if re.search('회사명|기업명|법인명|사업회사|사업장',head) or re.search(
                    r'㈜|주식회사|\(주\)|Ltd|종속회사|^국내|^해외|^수출|^내수|^한국|^미국|^중국|^제품$|^상품$|^용역$|^매출',name):
                reasons.append('법인·지역·유형 혼재')
            elif ((axis==SEG and (re.search('사업부|영업부문|보고부문|사업구분|^부문',head)
                                 or re.search('사업부|부문$',name)))
                  or (axis==PROD and re.search('품목|제품명|주요제품|제품군|주요상품',head))):
                labels.add(name)
        entries.append(dict(table=tid,line=t.line,cell=k,label=label,name=name,raw=raw,won=amount,
                            label_head=head,value_head=vh,pre=pre))
    if len(labels)<2:
        reasons.append('구분 근거 부족')
    if len({(e['table'],e['cell']) for e in entries})<len(entries):
        reasons.append('중복')
    diff = sum(e['won'] or 0 for e in entries)-target
    if abs(diff)*2>len(entries)*SCALE[o['unit']]:
        reasons.append('전사액 불일치')
    return dict(axis=axis,table=o['table'],unit=o['unit'],method=o['method'],entries=entries,
                diff=diff,reasons=sorted(set(reasons)),ok=not reasons)


def scan(d):
    from axis828_reread import Grid
    fs = tags(d)
    old = audit(d,PROD,fs)
    seg = audit(d,SEG,fs)
    checks, _ = reconcile(d)
    if seg['checks']:
        seg['status'] = '통과' if any(g['ok'] for g in checks) else '검토'
    st = d.get('st',{})
    target = st.get('TQA') or 0
    result = dict(code=d['code'],name=d['name'],receipt=d['receipt'],sha=d.get('sha'),st=st,
                  seen=d.get('axis_seen',{}),segment=seg['status'],before=old['status'],groups=[],xml=[])
    if target<=0:
        return result
    options = fallback(d)
    if not options and not old['hits']:
        return result
    path = ROOT/'main'/d['code']/(d['receipt']+'.xml')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=d['sha']:
        raise ValueError('공시 변경')
    s = data.decode('utf-8-sig')
    scope = 'ConsolidatedMember' if st['scope']=='연결' else 'SeparateMember'
    prefix = 'CFY2026dTQA_ifrs-full_'+CON+'_ifrs-full_'+scope
    ids = {r.get('table',o['table']) for _,o in options for r in o['rows']}
    facts = []
    tables = {}
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
        tid = 'T'+str(i)
        tagged = old['hits'] and prefix in m[0] and ('Revenue' in m[0] or 'revenue' in m[0])
        if tagged or tid in ids:
            table = Grid(m,s)
            if tagged:
                facts.extend(read_facts(table,tid,prefix))
            if tid in ids:
                tables[tid] = table
    result['groups'] = products(facts,target)
    result['xml'] = [check_xml(d,a,o,tables) for a,o in options]
    return result


def run(folder):
    evidence = folder/'evidence.jsonl'
    if digest(evidence)!=folder.name:
        raise ValueError('Evidence hash mismatch')
    jobs = [json.loads(l) for l in evidence.read_text(encoding='utf8').splitlines()]
    if len({d['code'] for d in jobs})!=828 or len(jobs)!=828:
        raise ValueError('Unexpected cohort')
    with ProcessPoolExecutor(8) as pool:
        results = list(pool.map(scan,jobs,chunksize=5))
    return results


def publish(folder):
    inputs = {n:digest(Path(n+'.py')) for n in ('axis828_product','axis828_report','axis828_reconcile',
              'axis828_v2','axis828_reread','axis828_extract')}
    inputs['evidence.jsonl'] = folder.name
    inputs['inputs.json'] = digest(folder/'inputs.json')
    out = BASE/'product_xml'/hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:20]
    out.mkdir(exist_ok=True,parents=True)
    results = run(folder)
    companies = [['code','name','receipt','TQA','segment','product_before','product_stage1',
                  'product_after','segment_xml_candidates','segment_xml_checked','product_xml_candidates',
                  'product_xml_checked','segment_axis_seen','product_axis_seen']]
    cells = [['code','name','receipt','source','axis','group','status','role','table','line','cell','label_hint',
              'raw','scale','won','context','diff','review']]
    for r in results:
        ident = [r['code'],r['name'],r['receipt']]
        gs = r['groups']
        xml = r['xml']
        after = '통과' if any(g['ok'] for g in gs) else '검토' if gs or r['before'] in ('통과','검토') else r['before']
        r['after'] = after
        counts = []
        for a in (SEG,PROD):
            opts = [x for x in xml if x['axis']==a]
            counts.extend([len(opts),sum(x['ok'] for x in opts)])
        companies.append(ident+[r['st'].get('TQA'),r['segment'],r['before'],any(g['stage1'] for g in gs),
                                after]+counts+[r['seen'].get(a) for a in (SEG,PROD)])
        for i,g in enumerate(gs,1):
            for role in ('parts','adjustments','excluded','ref','extra'):
                for f in ([g['ref']] if role=='ref' and 'ref' in g else g.get(role,[])):
                    hint = ' / '.join(v for path in f['paths'] for k,v in path)[:320]
                    cells.append(ident+['XBRL',PROD,i,g['ok'],role,f['table'],f['line'],f['cell'],hint,
                                        f['raw'],f['scale'],f['won'],f['ctx'],g.get('diff'),g.get('reason','')])
        for i,x in enumerate(xml,1):
            for e in x['entries']:
                cells.append(ident+['XML',x['axis'],i,x['ok'],'row',e['table'],e['line'],e['cell'],e['name'],
                                    e['raw'],SCALE[x['unit']],e['won'],e['label'],x['diff'],' / '.join(x['reasons'])])
    for name,rows in [('companies.csv',companies),('cells.csv',cells)]:
        with (out/name).open('w',encoding='utf-8-sig',newline='') as fp:
            csv.writer(fp).writerows([["'"+v if isinstance(v,str) and v.startswith(('=','+','@')) else v
                                        for v in row] for row in rows])
    (out/'checks.json').write_text(json.dumps(results,ensure_ascii=False),encoding='utf8')
    outputs = {n:digest(out/n) for n in ('companies.csv','cells.csv','checks.json')}
    manifest = dict(inputs=inputs,outputs=outputs,period='CFY2026dTQA',source='DART main XML',
                    attempts=1,threshold='abs(diff)*100 < TQA',llm=False)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(out, digest(out/'manifest.json'),flush=True)
    print(Counter((r['before'],r['after']) for r in results))


if __name__=='__main__':
    folder = BASE/sys.argv[1] if len(sys.argv)>1 else collect()
    publish(folder)
