"""Offline stage 1 discovery, no rankings or product attribution."""
from pipeline_paths import EXPERIMENTS, CODE_DIR as HERE, DART_XML as ROOT, RESULTS as BASE, CANDIDATES as OUT
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json, os, re, sys

from detail_limits import rounding_limit,total_scale


KP = '5bc83290c4e633eac67e2b8100df2d5e765e60e8bd46e81452259bc5218ebad3'
KD = 'f4ca8d2fa57f5e4aef368ac057dc881660e4e6d1d3bc78562161d4af0fac3282'
INPUTS = (BASE/'q3_828_axis_audit/v2'/KP/'evidence.jsonl', BASE/'dart_q3_statement'/(KD+'.json'))


def guard(event, args):
    if event.startswith('socket.'):
        raise PermissionError(event)
    if event != 'open' or not isinstance(args[0], str):
        return
    p = Path(os.path.abspath(args[0]))
    if p in INPUTS or p.is_relative_to(OUT) or (p.is_relative_to(ROOT) and p.suffix=='.xml'):
        return
    if p.is_relative_to(BASE) or p.suffix.lower() not in ('.py','.pyc','.pyd','.zip','.dll'):
        raise PermissionError(p)

if __name__ in ('__main__','__mp_main__') or '--all-tables' in sys.argv:
    sys.addaudithook(guard)

from table_search50 import Table, clean, SCALES, flat, reporting_unit, currency_of
from revenue_text_search import find_tables
from extract_selected import Grid
from verify_selected import won, pos
from revenue_rescue import cells, candidates
from stage1_axes import parse, CON
from segment_axis_rules import alternate_segments

ADJ = re.compile('조정|제거|내부거래|상계|Reconciling|Elimination|Unallocated')
SUB = re.compile(r'^(?:총|소|합|연결|단순|부문|보고부문|영업부문|계속영업)*(?:계|합계|소계|총계)(?:\(|$)|^(?:전사|연결후금액|Total|Subtotal)')
SEG = re.compile('사업부|영업부문|보고부문|사업구분|사업별|부문별|SegmentsAxis|Of(?:Business|Operating|Reportable)Segments?Member')
OTHER = re.compile('Geograph|Customer.*Axis|TimingOfTransfer|ProductsAndServicesAxis|PerformanceObligation|CounterpartiesAxis|지역별|국가별|고객별|판매경로별|품목별|수익인식시점')
SALE = re.compile('매출|수익|판매실적|Revenue|Sales|Turnover|Income|외부고객')
BAD_DATE = re.compile('전년|전기말|전분기|전반기|202[0-5][년./]|3개월|직전분기')
LABEL_SKIP = re.compile(r'^(?:구분|당기|당분기|금액|누적|3개월|매출액?|수익|영업수익|부문|사업부문|영업부문|보고부문|비중|비율|합산전|제\d+기.*|20\d\d.*|[\d.,()%\-]+)$')
TABLES = re.compile(r'<TABLE(?=[\s>])[^>]*>.*?</TABLE>',re.S)
UNITS = re.compile(r'단\s*위\s*[:：]?\s*(백만원|천원|억원|원)')
NUM = re.compile(r'>\s*[\(\-△−]?\s*\d[\d,.]*\)?\s*<')

def label_for(g,y,x,vertical,span=None):
    """Read left for a column of amounts and up for a row of amounts."""
    keys = (g.at(y,j) for j in range(1,x)) if vertical else (g.at(i,x) for i in range(1,y))
    for k in dict.fromkeys(keys):
        v=g.val(k)
        if (not v or len(v)>=110 or LABEL_SKIP.fullmatch(v) or re.match(r'^[\[(（【]?단위[:：]',v)
                or re.fullmatch(r'\(?주석?\d+\)?[.:]?|[*※]\d+\)?',v)):
            continue
        if v in ('주요부문','기업전체','부문의합계','제품과용역','제품및서비스'):
            continue
        # Only skip a shared cell covering the entire group, not a parent
        # spanning a subset of the products under one business segment.
        if span and span[0]!=span[1]:
            i,j=pos(k)
            if all((g.at(a,j) if vertical else g.at(i,a))==k for a in span):
                continue
        return k,v
    return '',''

def label_span(coords,vertical):
    axis=[y if vertical else x for y,x in coords]
    return min(axis),max(axis)

def text_fields(grid,y,x,vertical):
    """All aligned text cells with their original coordinates, including merged parents."""
    keys=(grid.at(y,j) for j in range(1,x)) if vertical else (grid.at(i,x) for i in range(1,y))
    fields={}
    for k in dict.fromkeys(keys):
        val=grid.val(k)
        if not val or len(val)>250 or not any(c.isalpha() for c in val):
            continue
        if LABEL_SKIP.fullmatch(val) or UNITS.search(val):
            continue
        fields[k]=grid.t.cells[k]
    return fields

def structural_groups(g,values,vertical):
    """Only consider complete cross-sections, never fit subsets of numbers."""
    if len(values)<2:
        return
    edge=min(v[3 if vertical else 2] for v in values)
    first=min(v[2 if vertical else 3] for v in values)
    paths=[text_fields(g,y,x,vertical) for _,_,y,x in values]
    for i in range(1,edge):
        items=[]
        for (k,amount,y,x),fields in zip(values,paths):
            key=g.at(y,i) if vertical else g.at(i,x)
            if key not in fields:
                break
            name=g.val(key)
            if SUB.search(name):
                continue
            if len(name)>100 or re.fullmatch(r'\(?주석?\d+\)?[.:]?|[*※]\d+\)?',name):
                break
            if amount>0 and name in ('내부거래제거','내부거래차감'):
                amount=-amount
            items.append((k,name,amount,key))
        else:
            if len({a[1] for a in items})<2:
                continue
            titles=[g.val(g.at(j,i) if vertical else g.at(i,j)) for j in range(1,first)]
            caption=next((v for v in reversed(titles) if v and len(v)<35),'')
            yield ('C' if vertical else 'R')+str(i)+' '+caption,items

def classify(axis, context, rows, hint):
    names = [flat(r['name']) for r in rows if not r['adj']]
    if OTHER.search(axis) or (not axis and OTHER.search(context)):
        return '다른 분류 단서'
    if not SALE.search(context+hint) and not SEG.search(axis):
        return '계정 확인'
    if SEG.search(axis+hint) or sum(bool(re.search('사업|부문',n)) for n in names)>=2:
        return '사업부 단서'
    if SEG.search(context):
        return '사업부 단서'
    return '분류 확인'

def inspect(t, st, counts):
    g = Grid(t)
    scale = SCALES[t.unit]
    target = st.get('TQA') or 0
    scope = st.get('scope')
    context = flat(t.pre[-135:]+' '+t.text[:220])
    xml = defaultdict(list)
    groups = defaultdict(list)
    result = {}
    def emit(source, method, rows, axis='', hint='', anchor='', fixed=(), basis=''):
        if len(rows)<2 or len({r['cell'] for r in rows})!=len(rows):
            return
        parts = [r for r in rows if not r['adj'] and r['won']>0]
        if len(parts)<2 or len({r['member'] or r['name'] for r in parts})<2:
            return
        amount = sum(r['won'] for r in rows)
        gap = amount-target if target>0 else None
        limit = rounding_limit(total_scale(st), (scale for _ in rows))
        if gap is not None and abs(gap)>limit and abs(gap)*100>=target:
            return
        if gap is None and not (SALE.search(context+hint) and SEG.search(context+axis+hint)):
            return
        status = '미검산' if gap is None else '표시단위 이내' if abs(gap)<=limit else '1% 미만'
        key = (source,axis.split('_',1)[-1],tuple(sorted((r['cell'],r['won'],r['name']) for r in rows)))
        kind = classify(axis,context,rows,hint+' '.join(r['member'] for r in rows))
        if key in result and basis:
            result[key]['basis']=basis
        if key not in result:
            result[key] = dict(source=source,table=t.id,method=method,unit=t.unit,axis=axis,
                concept=hint,fixed=fixed,anchor=anchor,basis=basis,kind=kind,amount=amount,
                gap=gap,status=status,rows=rows,context=context)
    def row(k,name,value,label='',member=''):
        return dict(cell=k,name=name,won=value,label=label,member=member,
                    adj=bool(ADJ.search(name+member)),raw=t.cells[k])
    for k,meta in t.meta.items():
        ctx=meta.get('ACONTEXT','')
        if ctx and not ctx.startswith('CFY2026dTQA_'):
            continue
        try:
            value=won(t,k,t.unit)
        except (ValueError,ArithmeticError):
            continue
        y,x=pos(k)
        if ctx:
            try:
                _,pairs=parse(ctx)
            except ValueError:
                counts['unsupported_context']+=1
                continue
            bound=[m for _,a,_,m in pairs if a==CON]
            if bound and bound!=[{'연결':'ConsolidatedMember','별도':'SeparateMember'}.get(scope)]:
                continue
            dims=sorted((ns+'_'+a,mns+'_'+m) for ns,a,mns,m in pairs if a!=CON)
            if meta.get('ANEGATED')=='Y':
                value=-value
            for i,(axis,member) in enumerate(dims):
                fixed=tuple(dims[:i]+dims[i+1:])
                groups[axis,fixed,meta.get('ACODE','')].append((k,member,value,y,x))
        elif not meta.get('ACODE'):
            for vertical in (True,False):
                xml[vertical,x if vertical else y].append((k,value,y,x))
    for (axis,fixed,code),facts in groups.items():
        if len(facts)<2:
            continue
        vertical=len({v[4] for v in facts})==1
        span=label_span(((v[3],v[4]) for v in facts),vertical)
        rows=[]
        seen=set()
        for k,member,value,y,x in facts:
            if member in seen:
                break
            seen.add(member)
            label,name=label_for(g,y,x,vertical,span)
            rows.append(row(k,name or member,value,label,member))
        else:
            emit('XBRL','축별',rows,axis,code,fixed=fixed)
            leaves=[r for r in rows if not SUB.search(r['name'])]
            if len(leaves)!=len(rows):
                emit('XBRL','소계 제외',leaves,axis,code,fixed=fixed)
    if st.get('TQA') and target>0 and 'CFY2026dTQA_' in t.raw:
        for _,_,group,_ in alternate_segments(g,st):
            rows=[]
            coords=[pos(f['cell']) for f in group['parts']+group['adjustments']]
            vertical=len({pos(v['cell'])[1] for v in group['parts']})==1
            span=label_span(coords,vertical)
            for f in group['parts']+group['adjustments']:
                k=f['cell']
                y,x=pos(k)
                label,name=label_for(g,y,x,vertical,span)
                member=next(iter(f['dims'].values()),'')
                if f.get('deduct'):
                    name='내부거래 차감'
                rows.append(row(k,name or member,-f['won'] if f.get('deduct') else f['won'],label,member))
            axis=next(iter(group['parts'][0]['dims']))
            emit('XBRL','부문 조정 검증',rows,axis,group['code'],basis=group['basis'])
    if scope=='연결' and re.search('별도기준|별도재무제표|개별기준',context):
        return list(result.values())
    if target>0 and xml:
        for key in cells(t,target):
            for option in candidates(t,key,target):
                if any(t.meta[r['value']].get('ACONTEXT') or t.meta[r['value']].get('ACODE') for r in option['rows']):
                    continue
                rows=[row(r['value'],r['name'],r['krw'],r['label']) for r in option['rows']]
                emit('XML',option['method'],rows,hint=option['scope'],anchor=key)
    for (vertical,index),values in xml.items():
        if len(values)<2:
            continue
        first=values[0]
        header=''.join(g.val(g.at(i,index) if vertical else g.at(index,i))
                       for i in range(1,first[2 if vertical else 3]))
        if BAD_DATE.search(header) or re.search('비중|비율|증감률|수량|단가',header):
            continue
        rows=[]
        span=label_span(((v[2],v[3]) for v in values),vertical)
        for k,value,y,x in values:
            label,name=label_for(g,y,x,vertical,span)
            if not name or SUB.search(name):
                continue
            if value>0 and re.fullmatch('내부거래제거|내부거래차감',name):
                value=-value
            rows.append(row(k,name,value,label))
        emit('XML','열 전체' if vertical else '행 전체',rows,hint=header[:120])
        if target>0 and sum(abs(v[1]) for v in values)*100>=target*99:
            for title,items in structural_groups(g,values,vertical):
                emit('XML','구조 '+title,[row(*item) for item in items],hint=header[:120])
    for candidate in result.values():
        if candidate['source']!='XML':
            continue
        rows=candidate['rows']
        vertical=len({pos(r['cell'])[1] for r in rows})==1
        for r in rows:
            r['fields']=text_fields(g,*pos(r['cell']),vertical)
    return list(result.values())

def table_unit(block,pre):
    # Column declarations can be longer than the old 500-character prefix.
    header=block.partition('</THEAD>')[0] if '</THEAD>' in block else '</TR>'.join(block.split('</TR>',2)[:2])
    units=UNITS.findall(flat(clean(header)))
    if not units:
        units=UNITS.findall(flat(pre))
    return units[-1] if units else ''

def scan(job):
    market,c,name,n,digest,st=job
    counts=Counter()
    out=dict(market=market,code=c,name=name,receipt=n,sha=digest,statement=st,
             counts=counts,candidates=[],errors=[],state='본문 없음')
    if not n:
        return out
    raw=(ROOT/c/(n+'.xml')).read_bytes()
    if not st or sha256(raw).hexdigest()!=digest:
        out['state']='검증 제외'
        return out
    s=raw.decode('utf-8-sig')
    out['amount_tables']=find_tables(s,st.get('TQA'))
    currency=st.get('currency','KRW')
    if currency!='KRW':
        matches=[]
        for item in out['amount_tables']:
            start=item['start']
            t=Table(0,s[start:item['end']],'',clean(s[max(0,start-1400):start]),'')
            unit=reporting_unit(t)
            if currency_of(unit)!=currency:continue
            hits=[dict(h,units=[unit]) for h in item['hits'] if unit in h['units']]
            if hits:matches.append(dict(item,hits=hits))
        out['amount_tables']=matches
    out['state']='탐색'
    for i,m in enumerate(TABLES.finditer(s),1):
        counts['tables']+=1
        block=m[0]
        if '<TR' not in block or not NUM.search(block):
            continue
        counts['numeric']+=1
        pre=clean(s[max(0,m.start()-1400):m.start()])[-370:]
        unit=table_unit(block,pre)
        if currency!='KRW':
            unit=reporting_unit(Table(i,block,'',pre,''))
            if currency_of(unit)!=currency:continue
        if not unit:
            counts['no_unit']+=1
            continue
        t=Table(i,block,'',pre,clean(s[m.end():m.end()+450])[:180])
        t.unit=unit
        try:
            counts['parsed']+=1
            out['candidates'].extend(inspect(t,st,counts))
        except (ValueError,ArithmeticError,KeyError,IndexError) as exc:
            out['errors'].append([t.id,type(exc).__name__,str(exc)[:80]])
    return out

def jobs():
    for market,path,key in zip(('KOSPI','KOSDAQ'),INPUTS,(KP,KD)):
        raw=path.read_bytes()
        if sha256(raw).hexdigest()!=key:
            raise ValueError('공시 입력 해시 불일치')
        data=map(json.loads,raw.splitlines()) if market=='KOSPI' else json.loads(raw)['rows']
        for d in data:
            yield market,d['code'],d['name'],d['receipt'],d.get('sha',''),d.get('st',{})

def main():
    work=list(jobs())
    assert len({x[1] for x in work})==len(work)==2663
    OUT.mkdir(exist_ok=True)
    config=dict(inputs=[KP,KD],period='2026.09 TQA',retries=0,model=False,
                files={n:sha256(((EXPERIMENTS if n == 'discover_filing_axes.py' else HERE) / n).read_bytes()).hexdigest() for n in
                       ('all_table_candidates.py','revenue_text_search.py','discover_filing_axes.py','segment_axis_rules.py',
                        'table_search50.py','extract_selected.py','verify_selected.py','revenue_rescue.py','axis828_report.py')})
    stage=OUT/('run-'+str(os.getpid())+'.tmp')
    with stage.open('xb') as fp, ProcessPoolExecutor(12) as pool:
        for i,r in enumerate(pool.map(scan,work,chunksize=2),1):
            fp.write((json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n').encode())
            if i%200==0:
                print(i,flush=True)
    digest=sha256(stage.read_bytes()).hexdigest()
    dest=OUT/digest
    dest.mkdir(exist_ok=True)
    if not (dest/'filings.jsonl').exists():
        stage.rename(dest/'filings.jsonl')
    else:
        if sha256((dest/'filings.jsonl').read_bytes()).hexdigest()!=digest:
            raise ValueError('후보 파일 해시 불일치')
        stage.unlink()
    config['sha256']=digest
    meta=json.dumps(config,sort_keys=True,indent=2).encode()
    (dest/(sha256(meta).hexdigest()+'.json')).write_bytes(meta)
    print(dest)

if __name__=='__main__':
    main()
