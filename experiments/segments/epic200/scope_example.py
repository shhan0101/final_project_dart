"""Offline pilot. Analyst supplies scope and table references, XML supplies all values."""
from pathlib import Path
from verified_tables import ROOT,DEST,tables,load,read,compact,number
import re,sqlite3,json
from contextlib import closing

def require(ok,reason):
    if not ok:raise ValueError(reason)

def val(t,key):
    raw=compact(t,key)
    if raw=='-':return None
    require(re.fullmatch(r'[\d,]+',raw),raw)
    return int(raw.replace(',',''))

def extract(p,s,period):
    require(p.scale==1000000 and compact(p,p.grid[0][4])=='매출액','product units')
    require(compact(s,s.grid[0][5])==period and compact(s,s.grid[1][5])=='금액','period/column')
    require([compact(s,k) for k in s.grid[0][:3]]==['사업부문','매출유형','품목'],'sales headers')
    by_item={}
    for row in s.grid[2:]:
        key=tuple(compact(s,k) for k in (row[0],row[2]))
        label=compact(s,row[3])
        d=by_item.setdefault(key,{})
        require(label in ('수출','내수','합계') and label not in d,'duplicate or unknown direction')
        d[label]=row[5]
    def consume(key,total):
        d=by_item.pop(key)
        out,local,both=[val(s,d[k]) for k in ('수출','내수','합계')]
        require(both==total and (out or 0)+(local or 0)==both and (out is not None or local is not None),'sales mismatch')
        return out,local,d
    groups={};seen=[];rows=[];summed=0
    for row in p.grid[1:]:
        k=compact(p,row[0]);amount=val(p,row[4])
        if k=='합계':
            require(not seen and amount==summed and row==p.grid[-1],'grand total')
            consume((k,k),amount)
            break
        if k=='소계':
            require(seen and abs(sum(seen)-amount)<=1 and segment not in groups,'subtotal')
            groups[segment]=amount;seen=[];summed+=amount
            continue
        section=re.sub('제조판매.*','',k)
        candidates=[a for a,b in by_item if re.sub('부문$','',a)==section and b==compact(p,row[1])]
        require(len(candidates)==1,'ambiguous product')
        require(not seen or segment==candidates[0],'missing subtotal')
        segment=candidates[0]
        out,local,d=consume((segment,compact(p,row[1])),amount)
        seen.append(amount)
        rows.append((segment,p.cells[row[1]],p.cells[row[3]],amount,out,local,
                     f'T{p.number}:{row[4]}',f'T{s.number}:'+','.join(d[l] for l in ['수출','내수','합계'])))
    else:raise ValueError('no total')
    require(not by_item,'unmatched sales')
    return rows,groups

def run():
    cfg=load(Path(__file__).with_name('scope_example.json'))
    n=cfg['receipt']
    report=next(r for r in read(ROOT/'results/2026Q3/reports.csv') if r['receipt']==n)
    filing=next(r for r in load(DEST/'filing_first/filings.json') if r['receipt']==n)
    ids={cfg['segment'],cfg['income'],cfg['other_axis']}
    for scope in cfg['scopes']:ids.update(scope[k] for k in ('product','sales','note') if k in scope)
    ts={t.number:t for t in tables(report,ids)}
    doc=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_text(encoding='utf-8-sig').split('<TABLE ')
    t=ts[cfg['segment']]
    require(t.scale==1000000 and compact(t,t.grid[0][1])=='당분기','current period')
    require([compact(t,row[0]) for row in t.grid[2:5]]==['총부문수익','부문간수익','외부고객으로부터의수익'],'basis')
    lines=[f"# {report['name']} · 2026년 1~9월 매출 추적",'',f'[공시 XML](../../../../../../data/legacy_input/{n}/{n}.xml) · [에픽 원본](../../../epic_excel/{report["code"]}.xlsx) · 금액 단위 백만원',
           '', '연결 기준은 주석의 외부고객 수익이다. 법인별 품목표는 별도로 검산한다. 표 번호와 법인명은 사람이 지정했다. 금액과 셀 주소는 XML에서 읽었다.',
           '',f"## 연결 영업부문 T{t.number}",'','|사업부|총부문수익|부문 간 수익|외부고객 수익|','|---|---:|---:|---:|']
    vals=[]
    for j,k in enumerate(t.grid[1][1:],1):
        a,b,z=[number(t,row[j]) for row in t.grid[2:5]]
        require(a+b==z,'bridge')
        vals.append((a,b,z))
        lines.append('|'+t.cells[k]+'|'+ '|'.join(f'{v//1000000:,}' for v in (a,b,z))+'|')
    require(tuple(map(sum,zip(*vals[:-1])))==vals[-1],'segments')
    require(vals[-1][-1]==filing['net'] and abs(filing['net']-filing['target'])<1000000,'consolidation')
    require(any(compact(ts[cfg['income']],k).replace(',','')==str(filing['target']) for row in ts[cfg['income']].grid for k in row),'statement')
    lines+=['',f"연결 손익계산서 T{cfg['income']} 누적 {filing['target']:,}원과 주석 차이는 {filing['target']-filing['net']:,}원이다. 주석 표시 단위 이내다.",
            '',f"T{cfg['other_axis']}은 제품매출·상품매출·임대수익 등 수익 유형별 구분이다. 영업부문과 중복 합산하지 않는다."]
    records=[]
    for scope in cfg['scopes']:
        p,s=[ts[scope[k]] for k in ['product','sales']]
        for t in [p,s]:
            pre=''.join(re.sub('<[^>]*>','',doc[t.number-2].split('</TABLE>')[-1]+doc[t.number-1]).split())
            require(''.join(scope['marker'].split()) in pre and '백만원' in pre,'entity or units')
        rows,groups=extract(p,s,cfg['period'])
        if 'note' in scope:
            note=ts[scope['note']]
            ext=next(row for row in note.grid if compact(note,row[0])=='외부고객으로부터의수익')
            require({compact(note,k).replace('사업부','부문'):val(note,ext[j]) for j,k in enumerate(note.grid[1][1:-1],1)}==groups,'separate note')
        lines+=['',f"## {scope['name']} · T{p.number} 및 T{s.number}",'',
                ' / '.join(f'{k} {v:,}' for k,v in groups.items())+f" / 합계 {sum(groups.values()):,}",
                '','|부문|품목|주요 상표 원문|품목 매출|수출|내수|품목 셀|매출 셀|','|---|---|---|---:|---:|---:|---|---|']
        for row in rows:
            lines.append('|'+'|'.join('—' if x is None else f'{x:,}' if isinstance(x,int) else x for x in row)+'|')
            records.append((n,scope['name'],*row))
        delta=sum(groups.values())-sum(r[3] for r in rows)
        lines+=['',f'공시 소계 합과 품목 합의 차이 {delta:,}백만원. '+(f"별도 주석 T{scope['note']}과 두 부문 모두 일치한다." if 'note' in scope else '자회사 공시 표 두 개를 대조했다.')]
    lines+=['','상표별 금액은 미확인이다. 대시는 원문 표기를 보존하며 합산 검증에서만 0으로 계산한다. 본사와 자회사 사이의 내부거래를 분리할 수 없어 두 표를 연결 품목 매출로 합산하지 않는다.']
    with closing(sqlite3.connect(DEST/'scope_example.sqlite')) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS products(receipt,entity,segment,product,brand_examples,amount_million,export_million,domestic_million,product_cell,sales_cells,PRIMARY KEY(receipt,entity,segment,product))')
        db.execute('DELETE FROM products WHERE receipt=?',(n,))
        db.executemany('INSERT INTO products VALUES(?,?,?,?,?,?,?,?,?,?)',records)
    (DEST/'scope_example.md').write_text('\n'.join(lines),encoding='utf8')
    print(len(records))
if __name__=='__main__':run()
