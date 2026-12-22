"""Inventory ALL dimension/member pairs in verified DART body contexts. No API or classification data."""
from pipeline_paths import DART_XML
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import csv, json, re
from review_route_audit import HERE, SEG, EVIDENCE, paired_inputs
from segment_axis_audit import CONTEXT
from axis828_report import CON, CODES
from theme_ledger import freeze

OUT=HERE/'results/filing_axes'
NS=re.compile(r'_(full_ifrs-depr|ifrs-full|dart|entity\d+|ifrs-smes|ifrs|dart-gcd|dei)_')
REVENUE=re.compile(r'Revenue|Sales|Turnover|OperatingIncome|RentalIncome',re.I)


def parse(ctx):
    # Split on namespace boundaries, never on the first underscore inside an extension.
    tokens=NS.split(ctx)
    if len(tokens)%4!=1 or (len(tokens)==1 and '_' in ctx):
        raise ValueError(ctx)
    pairs=[]
    for i in range(1,len(tokens),4):
        ns,axis,mns,member=tokens[i:i+4]
        if not axis.endswith('Axis') or not member or '_full_ifrs-depr_' in member:
            raise ValueError(ctx)
        pairs.append((ns,axis,mns,member))
    return tokens[0],pairs


def scan(job):
    code,name,receipt,h,scope,standard=job
    raw=(DART_XML/code/(receipt+'.xml')).read_bytes()
    if sha256(raw).hexdigest()!=h:
        raise ValueError(code)
    text=raw.decode('utf-8-sig')
    contexts=Counter(CONTEXT.findall(text))
    definitions={}
    unknown=[]
    members=defaultdict(set)
    counts=Counter()
    for ctx,count in contexts.items():
        try:
            period,dims=parse(ctx)
        except ValueError:
            unknown.append(ctx)
            continue
        for ns,a,mns,m in dims:
            key=ns+'_'+a
            members[key].add(mns+'_'+m)
            counts[key]+=count
        definitions[ctx]=(period,dims)
    wanted={'연결':'ConsolidatedMember','별도':'SeparateMember'}.get(scope)
    sales=defaultdict(Counter)
    examples={}
    combos=Counter()
    clues=defaultdict(set)
    accounts=defaultdict(set)
    for i,match in enumerate(re.finditer(r'<TABLE .*?</TABLE>',text,re.S),1):
        block=match[0]
        if 'CFY2026dTQA' not in block:
            continue
        segment_title=bool(re.search('영업부문|보고부문|사업부문|부문별',re.sub(r'\s','',block)))
        for m in re.finditer(r'<T[DEH]\b([^>]*\bACONTEXT\s*=[^>]*)>',block):
            meta=dict(re.findall(r"""(\w+)\s*=\s*["']([^"']*)["']""",m[1]))
            concept=meta.get('ACODE','')
            ctx=meta['ACONTEXT']
            if ctx not in definitions:
                continue
            period,dims=definitions[ctx]
            if period!='CFY2026dTQA' or not any(a==CON and v==wanted for _,a,_,v in dims):
                continue
            extra=[(ns+'_'+a,mem) for ns,a,_,mem in dims if a!=CON]
            if not extra:
                continue
            for a,member in extra:
                accounts[a].add(concept)
                if segment_title or re.search('Segment|BusinessUnit|Division',member,re.I):
                    clues[a].add('T'+str(i))
            if not REVENUE.search(concept):
                continue
            combos[' + '.join(sorted(a for a,_ in extra))]+=1
            for a,member in extra:
                sales[a][concept]+=1
                examples.setdefault(a,[f'T{i}',concept,member])
    return dict(code=code,name=name,receipt=receipt,sha=h,scope=scope,standard=standard,
        context_count=sum(contexts.values()),distinct=len(contexts),unparsed=unknown,
        axes={a:dict(uses=counts[a],members=sorted(v)) for a,v in sorted(members.items())},
        revenue=dict(sales),examples=examples,combos=combos,
        clues={a:sorted(v) for a,v in sorted(clues.items())},
        accounts={a:sorted(v) for a,v in sorted(accounts.items())})


def main():
    jobs=[(s['code'],s['name'],s['receipt'],s['sha'],s['st'].get('scope'),p['seen'][SEG])
          for s,p in paired_inputs() if s['st']]
    with ProcessPoolExecutor(6) as pool:
        rows=list(pool.map(scan,jobs,chunksize=3))
    dest=freeze(OUT,dict(evidence=EVIDENCE,period='all contexts / CFY2026dTQA revenue',companies=rows,
        script=sha256(Path(__file__).read_bytes()).hexdigest()))
    print(dest,len(rows),sum(r['distinct'] for r in rows),sum(len(r['unparsed']) for r in rows))
    print([ctx[:210] for r in rows for ctx in r['unparsed']][:3])
    axes=defaultdict(Counter)
    with (dest/'companies.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(['종목코드','회사','접수번호','표준부문축존재','축','고유멤버수','등장횟수','누적매출관련셀','예시표','예시계정','예시멤버','부문단서표','누적계정수'])
        for r in rows:
            for key,info in r['axes'].items():
                sales=r['revenue'].get(key,{})
                writer.writerow([r['code'],r['name'],r['receipt'],r['standard'],key,len(info['members']),
                    info['uses'],sum(sales.values()),*r['examples'].get(key,['','','']),
                    ' '.join(r['clues'].get(key,[])),len(r['accounts'].get(key,[]))])
                c=axes[key]
                c['all']+=1
                c['rev']+=bool(sales)
                c['standard_rev']+=bool(CODES.intersection(sales))
                c['missing']+=not r['standard']
                c['missing_rev']+=not r['standard'] and bool(sales)
                c['missing_std']+=not r['standard'] and bool(CODES.intersection(sales))
    with (dest/'axes.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(['축','전체기업수','매출관련기업수','표준매출계정기업수','433사전체','433사매출관련','433사표준매출계정'])
        for k,c in sorted(axes.items(),key=lambda x:(-x[1]['missing_std'],-x[1]['all'],x[0])):
            writer.writerow([k,c['all'],c['rev'],c['standard_rev'],c['missing'],c['missing_rev'],c['missing_std']])
    print(len(axes),sum(bool(c['missing']) for c in axes.values()),sum(bool(c['missing_rev']) for c in axes.values()))
    print(Counter({k:v['missing_std'] for k,v in axes.items()}).most_common(20))
    if any(r['unparsed'] for r in rows):
        raise ValueError('Unparsed contexts recorded in frozen.json')


if __name__=='__main__':
    main()
