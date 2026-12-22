"""Offline supplemental evidence. Never change the primary axis or feed Epic into extraction."""
from verified_tables import ROOT,DEST,load,read,tables,number,compact,c,line_node,check,dump
from contextlib import closing
import re,sqlite3

def split_rows(t,target):
    """Only explicit gross / signed internal / net or external + grant = total rows."""
    g=t.grid
    if not t.scale:return
    for i in range(1,len(g)-2):
        head,a,b,d=g[i-1:i+3]
        if len({len(row) for row in (head,a,b,d)})!=1 or len(a)<4:continue
        if (compact(t,a[0]),compact(t,b[0]),compact(t,d[0])) in [
                ('총매출액','내부매출액','순매출액'),('총매출','내부매출','순매출')]:
            if not re.fullmatch('2026년3분기|당분기누적',compact(t,head[0])):continue
            if compact(t,head[-2])!='연결조정' or '조정후' not in compact(t,head[-1]):continue
            cols=range(1,len(head)-2)
            first,delta,last=a,b,d
            kind='gross_internal_net'
        elif [compact(t,row[1]) for row in (a,b,d)]==['매출액및기타수익','외부고객으로부터의수익','정부보조금수익']:
            cols=range(2,len(head)-1)
            first,delta,last=b,d,a
            kind='external_grant_total'
        else:continue
        if not all(number(t,row[j]) is not None for row in (first,delta,last) for j in cols):continue
        if number(t,a[-1]) is None or (kind=='gross_internal_net' and number(t,d[-1]) is None):continue
        if kind=='external_grant_total' and any(number(t,row[-1]) is None for row in [b,d]):continue
        if any(abs(number(t,row[-1])-target)>t.scale*(len(cols)+1) for row in ([a,d] if kind=='gross_internal_net' else [a])):continue
        if kind=='gross_internal_net' and (number(t,a[-2]) is None or abs(number(t,a[-2])-sum(number(t,b[j]) for j in cols))>t.scale*len(cols)):continue
        if kind=='external_grant_total' and any(abs(number(t,row[-1])-sum(number(t,row[j]) for j in cols))>t.scale*len(cols) for row in [b,d]):continue
        rows=[[line_node(t,head[j],[row[j]]) for row in (first,delta,last)] for j in cols]
        if any(abs(x['krw']+y['krw']-z['krw'])>t.scale for x,y,z in rows):continue
        if check([z for x,y,z in rows],[],target) and check([x for x,y,z in rows],[y for x,y,z in rows],target):
            yield kind,rows

def derive(x,report):
    result=[]
    for p in x['plans']:
        r,b=p['roots'],p['bridges']
        if not b:continue
        kind='mixed_other_adjustment' if any('기타' in z['name'] and '조정' in z['name'] for z in b) else 'separate_adjustment'
        if len(r)==len(b) and all(u['name']==v['name'] for u,v in zip(r,b)):
            pairs=[[u,v,dict(name=u['name'],krw=u['krw']+v['krw'],cells=u['cells']+v['cells'])] for u,v in zip(r,b)]
            if check([w for u,v,w in pairs],[],x['target']):
                result.append((p['table'],'segment_adjustment',pairs))
                continue
        result.append((p['table'],kind,dict(roots=r,bridges=b)))
    n=x['receipt']
    xml=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_text(encoding='utf-8-sig')
    chosen={p['table'] for p in x['plans']}
    # Include untagged note tables, even if absent from the initial XBRL index.
    candidates={j for j,m in enumerate(re.finditer(r'<TABLE ',xml),1)
                if '총매출' in xml[m.start():m.start()+8000].split('</TABLE>',1)[0]}
    for t in tables(report,chosen|candidates):
        for kind,rows in split_rows(t,x['target']):
            if kind=='external_grant_total' and t.number not in chosen:continue
            result.append((t.number,kind,rows))
    return result

def run():
    reports={r['receipt']:r for r in read(ROOT/'results/2026Q3/reports.csv')}
    records=[]
    for x in load(DEST/'classified.json'):
        for num,kind,detail in derive(x,reports[x['receipt']]):
            records.append((x['receipt'],num,kind,dump(detail)))
            if isinstance(detail,list):print(x['name'],num,kind,sum(y['krw'] for _,y,_ in detail))
    with closing(sqlite3.connect(DEST/'filing_first/review.sqlite')) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS revenue_basis(receipt TEXT,table_no INTEGER,basis TEXT,payload TEXT)')
        db.execute('DELETE FROM revenue_basis')
        db.executemany('INSERT INTO revenue_basis VALUES(?,?,?,?)',records)
        print(len(records))
if __name__=='__main__':run()
