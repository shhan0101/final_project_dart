"""Rebuild the 2026Q3 pilot from immutable responses. No paid requests."""
import json,re,sqlite3
from pathlib import Path
from collections import Counter,defaultdict
from contextlib import closing
from tree50 import OUT,ROOT,load,sha,c,num,relation
from semantic_check import tables,read
from grade_tree import result,plain,close
from tree_report import rescue

DEST=OUT/'filing_first'
TOTAL={'합계','총계','계','소계','총합계','전체','합계액'}
def addr(t,k): return f'T{t.number}:{k}'
def number(t,k):
    v=num(t.cells[k])
    return None if v is None else int(v*t.scale)
def node(name,krw,cells,children=None):
    return dict(name=name,krw=krw,cells=cells,children=children or [])
def compact(t,k):return c.compact(t.cells[k])

def vertical(t,target):
    """Use one current amount column. Group by physical header identity, never text alone."""
    if len(t.grid)<4 or not t.scale:return
    head=t.grid[0]
    if compact(t,head[0]) not in ('사업부문','구분','보고부문','부문'):return
    cols=[j for j,k in enumerate(head) if compact(t,k)=='매출액']
    start=1
    if not cols:
        cols=[j for j,k in enumerate(t.grid[1]) if compact(t,k)=='매출액']
        start=2
    if not cols or cols[0]<2:return
    j=cols[0]
    if j>=len(head) or re.search('전기|전분기|전년|3개월',compact(t,head[j])):return
    if not any(compact(t,k) in ('주요사업','품목','매출유형') for k in head[1:j]):return
    axes=[0]+[h for h in range(1,j) if compact(t,head[h]) in ('구분','주요사업','매출유형','품목')]
    rows=[]; adjustments=[]; seen=set(); total=None
    for line in t.grid[start:]:
        if len(line)<=j:return
        k=line[j];v=number(t,k)
        if v is None or k in seen:return
        seen.add(k)
        names=[compact(t,q) for q in line[:j]]
        if any(s in TOTAL for s in names):
            if total is not None:return
            total=(v,k); continue
        if total is not None:return
        if any(re.search('연결조정|내부거래제거|조정및제거',s) for s in names):
            adjustments.append(node(t.cells[line[0]],v,[addr(t,k)])); continue
        path=[]
        for h in axes:
            q=line[h]
            if q not in path and compact(t,q) not in ('','-','제품및상품','제품/상품'):path.append(q)
        if not path:return
        rows.append((path,k,v))
    if not total or not rows or not close(total[0],target):return
    if abs(sum(v for _,_,v in rows)+sum(z['krw'] for z in adjustments)-total[0])>t.scale*(len(rows)+1)//2:return
    def group(items):
        by=defaultdict(list)
        for path,k,v in items:by[path[0]].append((path[1:],k,v))
        nodes=[]
        for label,parts in by.items():
            children=group(parts) if all(path for path,_,_ in parts) else []
            z=node(t.cells[label],sum(v for _,_,v in parts),[addr(t,k) for _,k,_ in parts],children)
            z['label_cell']=addr(t,label)
            nodes.append(z)
        return nodes
    roots=group(rows)
    if len(roots)==1 and not adjustments:
        roots[0].update(krw=total[0],cells=[addr(t,total[1])],detail_sum=roots[0]['krw'])
    return roots,adjustments,'MERGED_ROWS'

def horizontal(t,roots,target):
    """Require explicit repeated adjustment columns and row arithmetic, or a subsidy bridge."""
    keys=[z['cells'][0].split(':')[1] for z in roots]
    for y,row in enumerate(t.grid):
        if y<2 or not all(k in row for k in keys):continue
        cols=[row.index(k) for k in keys]
        if not all(len(line)==len(row) for line in t.grid[:y]):continue
        if all(j+2<len(row) and '연결조정' in compact(t,t.grid[y-1][j+1]) and
               '합계' in compact(t,t.grid[y-1][j+2]) for j in cols):
            out=[]
            for j,z in zip(cols,roots):
                k,b,d=row[j:j+3]
                v,w=number(t,b),number(t,d)
                if v is None or w is None or abs(z['krw']+v-w)>t.scale:return
                out.append(dict(z,krw=w,cells=[addr(t,d)],before_adjustment=z['krw'],
                                adjustment=v,adjustment_cell=addr(t,b),original_cell=addr(t,k)))
            if close(sum(z['krw'] for z in out),target):return out,[],'NET_COLUMNS'
        if y+1<len(t.grid) and any('외부고객' in compact(t,q) for q in row[:min(cols)]):
            below=t.grid[y+1];above=t.grid[y-1]
            if len(below)!=len(row) or not any('정부보조금' in compact(t,q) for q in below[:min(cols)]):return
            if not any('기타수익' in compact(t,q) for q in above[:min(cols)]):return
            parts=[]
            for j,z in zip(cols,roots):
                v,w=number(t,below[j]),number(t,above[j])
                if v is None or w is None or abs(z['krw']+v-w)>t.scale:return
                if v:parts.append(node('정부보조금 수익',v,[addr(t,below[j])]))
            if close(sum(z['krw'] for z in roots+parts),target):return roots,parts,'OTHER_INCOME'

def rebuild(r,report):
    code=r['code']
    file=OUT/(code+'.input.json')
    raw=load(OUT/(code+'.response.json'))
    if raw['digest']!=r['digest'] or sha(file.read_bytes())!=r['digest']:raise ValueError(code)
    p=load(file)
    # Do not pass benchmark labels or amounts to the filing parser.
    base=result(r,raw,p,[])
    roots=[node(z['name'],z['krw'],[z['cell']],z['children']) for z in base['roots'] if z['cell'] and z['name']]
    method='MODEL_IDS'
    ids={z['id']:z for z in p['values'].values()}
    adj=[node('조정',ids[k]['krw'],[k]) for k in base['adjustment'] if k in ids]
    if not base['valid'] or len(roots)!=len(base['roots']):
        roots=[node(n,v,[k]) for n,v,k in rescue(dict(r,target=r['total']))]
        adj=[];method='UNTAGGED' if roots else 'NO_RESULT'
    nums={int(k.split(':')[0][1:]) for z in roots+adj for k in z['cells']}
    ts={t.number:t for t in tables(report,nums)}
    for z in roots+adj:
        no,k=z['cells'][0].split(':')
        if number(ts[int(no[1:])],k)!=z['krw']:raise ValueError(code)
    if roots and len(nums)==1:
        t=next(iter(ts.values()))
        rejected=any(c.compact(z['name']) in TOTAL for z in roots)
        if rejected or not base['balanced'] or (len(roots)==1 and roots[0]['children']):
            proposed=vertical(t,r['total'])
            if proposed and (rejected or not base['balanced'] or
                             (len(proposed[0])==1 and c.compact(proposed[0][0]['name'])==c.compact(roots[0]['name']))):
                roots,adj,method=proposed
            elif not base['balanced'] and not adj:
                roots,adj,method=horizontal(t,roots,r['total']) or (roots,adj,method)
    if any(c.compact(z['name']) in TOTAL for z in roots):
        method='REJECT_TOTAL'; roots=[];adj=[]
    total=sum(z['krw'] for z in roots+adj) if roots else None
    keys=[k for z in roots+adj for k in z['cells']]
    if len(keys)!=len(set(keys)):raise ValueError('duplicate source cells')
    return dict(code=code,name=r['name'],receipt=r['receipt'],roots=roots,bridges=adj,method=method,
                target=r['total'],net=total,dart_check='BALANCED' if close(total,r['total']) else 'CHECK_DART',
                before=base['net'],multiple_tables=len(nums)>1)

def build():
    reports={r['receipt']:r for r in read(ROOT/'results/2026Q3/reports.csv')}
    sample=load(OUT/'sample.json')
    assert len(sample)==len(set(r['code'] for r in sample))==50
    data=[rebuild(r,reports[r['receipt']]) for r in sample]
    DEST.mkdir(exist_ok=True)
    (DEST/'filings.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    return data

def compare(x,refs,text):
    """Only flag differences. Never patch a filing value with a reference value."""
    names=defaultdict(list)
    for z in x['roots']:
        for n,v in refs:
            if relation(plain(z['name']),n,text):names[n].append(z)
    tags=[]
    if not refs:tags.append('EPIC_MISSING')
    else:
        if len(names)!=len(refs) or len(names)!=len(x['roots']) or any(len(z)!=1 for z in names.values()) or len({id(z[0]) for z in names.values()})!=len(names):
            tags.append('EPIC_SCOPE')
        if any(len(names[n])==1 and not close(v,names[n][0]['krw']) for n,v in refs):
            tags.append('EPIC_AMOUNT')
    if x['dart_check']!='BALANCED':tags.append('CHECK_DART')
    if x['multiple_tables']:tags.append('MULTIPLE_TABLES')
    return tags

def publish(data):
    # Historical manual notes are displayed separately and cannot enter rebuild().
    ledger={}
    for line in (Path(__file__).with_name('tree50_review.txt')).read_text(encoding='utf8').splitlines():
        code,reason,_,_,memo=line.split('|')
        ledger[code]=(reason,memo)
    records=[];rows=[];detail=[];counts=Counter()
    with closing(sqlite3.connect((OUT.parent/'reconcile.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for x in data:
            code=x['code'];n=x['receipt']
            refs=db.execute("""select label,sum(amount_krw) from epic_segments where code=? and sheet='FS-Q'
              and period in ('2026-03','2026-06','2026-09') group by row_no,label having count(amount_krw)=3 order by row_no""",(code,)).fetchall()
            text=load(OUT/(code+'.input.json'))['text']
            tags=compare(x,refs,text)
            tags.extend(t for t in x.get('review_flags',[]) if t not in tags)
            reason,note=ledger.get(code,('',''))
            if tags and reason=='범위·기간 재검토':tags.append('SCOPE_OR_PERIOD')
            digest=sha(json.dumps([x,refs,tags],ensure_ascii=False,sort_keys=True).encode())
            records.append((n,code,x['name'],x['dart_check'],x['net'],x['target'],x['method'],json.dumps(x,ensure_ascii=False),
                            json.dumps(refs,ensure_ascii=False),','.join(tags),int(bool(tags)),digest,reason,note))
            counts.update(tags)
            diff=f"{x['net']-x['target']:,}" if x['net'] is not None else '미확정'
            net=f"{x['net']:,}원" if x['net'] is not None else '미확정'
            rows.append(f"|[{x['name']}](#s{code})|{diff}|{x['method']}|{', '.join(tags) or '—'}|")
            detail.extend(['',f'<a id="s{code}"></a>',f"### {x['name']} ({code})",
                 f"[공시 XML](../../../../../../../data/legacy_input/{n}/{n}.xml) · [에픽 파일](../../../../epic_excel/{code}.xlsx)",
                 f"공시 기준 합산 {net} / 연결 기준 {x['target']:,}원",''])
            def render(z,depth=0):
                cells=z.get('cells') or [z.get('cell') or '금액 미확인']
                value='—' if z['krw'] is None else f"{z['krw']:,}"
                detail.append('  '*depth+f"- {z['name']} {value} ({', '.join(cells)})")
                for kid in z.get('children',[]):render(kid,depth+1)
                for product in z.get('products',[]):detail.append('  '*(depth+1)+'- '+product)
            for z in x['roots']+x['bridges']:render(z)
            for link in x.get('links',[]):
                detail.append('- AI 계층 후보  '+' → '.join([link['parent'],link['item'],', '.join(link['brands'])]).rstrip(' →'))
            detail.extend(['','에픽 비교 행  '+' / '.join(f'{b} {v:,}' for b,v in refs)])
            if note and tags:detail.extend(['','이전 실험 검토 메모  '+note])
    with closing(sqlite3.connect(DEST/'review.sqlite')) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS filing(
         receipt TEXT PRIMARY KEY,code TEXT,company TEXT,dart_check TEXT,net_krw INTEGER,target_krw INTEGER,
         method TEXT,filing_json TEXT,epic_json TEXT,tags TEXT,needs_review INTEGER,digest TEXT,previous_reason TEXT,previous_note TEXT);
        CREATE TABLE IF NOT EXISTS decision(receipt TEXT,digest TEXT,status TEXT NOT NULL,note TEXT,
         PRIMARY KEY(receipt,digest));
        CREATE VIEW IF NOT EXISTS human_review AS SELECT f.*,coalesce(d.status,'PENDING') AS review_status,d.note
         FROM filing f LEFT JOIN decision d USING(receipt,digest) WHERE f.needs_review=1;
        """)
        db.executemany('INSERT OR REPLACE INTO filing VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',records)
    overview=['# 2026년 3분기 누적 공시 우선 검산','',
       f"50개사 중 연결 합계 오차 0.1% 이내 {sum(x['dart_check']=='BALANCED' for x in data)}개사. 검토 대상 {sum(r[10] for r in records)}개사.",
       '연결 합계 검산은 사업부 귀속과 하위 제품 분류 정확성을 보장하지 않는다. 하위 항목은 후보이며 부모 금액에 다시 더하지 않는다. 금액 단위는 원이다.',
       '공시 수치와 근거는 [공시 결과](filings.json)에, 비교 및 검토 이력은 [SQLite](review.sqlite)의 human_review 뷰에 있다.',
       'EPIC_SCOPE는 명칭·분류 차이, EPIC_AMOUNT는 대응 행 금액 차이, SCOPE_OR_PERIOD는 이전 수동 검토에서 남은 범위·시점 문제, MULTIPLE_TABLES는 여러 표를 합산한 경우다. 태그는 중복될 수 있다.',
       'MERGED_ROWS는 병합 행 재구성, NET_COLUMNS는 부문별 조정 후 금액, OTHER_INCOME은 정부보조금 별도 가산, UNTAGGED는 태그 없는 외부매출 행 복구, MODEL_IDS는 기존 셀 선택이다.',
       '','|기업|합산 − 연결(원)|처리|검토 태그|','|---|---:|---|---|']
    (DEST/'report.md').write_text('\n'.join(overview+rows+detail),encoding='utf8')
    print('tags',counts,'review',sum(r[10] for r in records),'balanced',sum(x['dart_check']=='BALANCED' for x in data))
    print('no tags',[r[2] for r in records if not r[10]])

if __name__=='__main__':publish(build())

