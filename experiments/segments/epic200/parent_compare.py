"""Read-only assessment after parent_only.py. Outputs a standalone, offline page."""
from score_repeat import read_refs,load_workbook,won,loadset
from verified_tables import DEST,ROOT,load
from semantic_check import relation
from grade_tree import close
from contextlib import closing
from collections import Counter
from pathlib import Path
import csv,json,sqlite3

base=DEST.parent/'parent_only'
def run():
    data=[]
    old=loadset(DEST)
    with (base/'initial_coverage.csv').open(encoding='utf-8-sig') as f:
        previous={r['code']:r for r in csv.DictReader(f)}
    with closing(sqlite3.connect((base/'parent.sqlite').as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect((base.parent/'reconcile.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for code,name,status,total,n,source,note in src.execute('select * from coverage order by company'):
            assert old[code]['receipt']==n
            dart=src.execute('select segment,revenue_krw,cells from segments where code=?',(code,)).fetchall()
            assert bool(dart)==(status=='부문별 검산')
            if status=='대체 후보':
                dart=src.execute('select segment,revenue_krw,cells from alternatives where code=?',(code,)).fetchall()
                assert dart
            assert previous[code]['receipt']==n
            refs=read_refs(db,code)
            path=ROOT/db.execute('select source_file from epic_company where code=?',(code,)).fetchone()[0]
            with closing(load_workbook(path,read_only=True,data_only=True)) as wb:
                q=list(wb['FS-Q'].values)
            cols=[j for j,d in enumerate(q[6]) if getattr(d,'year',0)==2026 and d.month in (3,6,9)]
            amounts=[won(q[8][j]) for j in cols]
            et=sum(amounts) if None not in amounts and '매출액' in q[8][:6] else None
            ct=old[code]['target']
            basis={ (True,True):'양쪽 근접',(True,False):'별도 근접',(False,True):'연결 근접',(False,False):'판단 유보'}[close(et,total),close(et,ct)]
            txt=load(base.parent/'tree50_repeat01'/(code+'.input.json'))['text']
            opts=[[j for j,(b,v) in enumerate(refs) if relation(a,b,txt)] for a,_,_ in dart]
            used=set();rows=[]
            for (a,v,k),js in zip(dart,opts):
                if len(js)==1 and sum(js[0] in x for x in opts)==1:
                    j=js[0];used.add(j)
                    b,w=refs[j];rows.append([a,v,k,b,w,'일치' if close(w,v) else '금액 차이'])
                else:rows.append([a,v,k,None,None,'미대응'])
            rows.extend([None,None,None,b,w,'미대응' if dart else '비교 보류'] for j,(b,w) in enumerate(refs) if j not in used)
            score=('전 행 일치' if all(r[-1]=='일치' for r in rows) else '금액 차이 포함' if any(r[-1]=='금액 차이' for r in rows) else '명칭·분류 차이') if dart else '비교 보류'
            money=bool(dart) and len(dart)==len(refs) and all(close(w,v) for w,v in zip(sorted(z[1] for z in refs),sorted(z[1] for z in dart)))
            data.append(dict(code=code,name=name,status=status,total=total,et=et,ct=ct,basis=basis,n=n,source=source,note=note,rows=rows,score=score,money=money))
            data[-1]['previous']=previous[code]['status']
    assert len(data)==len({x['code'] for x in data})==50
    print(Counter(x['score'] for x in data),Counter(x['basis'] for x in data),sum(x['money'] for x in data))
    for x in data:
        if x['status']=='부문별 검산':print(x['name'],x['score'],x['basis'],x['money'])
        if not x['et']:print('missing total',x['name'])
    with (base/'comparison.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['기업','종목코드','추출 상태','전사 매출 비교','별도 총액(원)','에픽 총액(원)','공시 사업부','별도 매출(원)','공시 셀','에픽 사업부','에픽 매출(원)','행 비교','기업 비교'])
        for x in data:
            for row in x['rows']:w.writerow([x[k] for k in ('name','code','status','basis','total','et')]+row+[x['score']])
    audit={}
    for line in Path(__file__).with_name('parent_audit.txt').read_text('utf8').splitlines():
        code,reason,memo=line.split('|')
        audit[code]=(reason,memo)
    with (base/'audit.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['종목코드','기업','접수번호','검토 분류','공시 근거 (기본 단위 백만원)'])
        for x in data:
            if x['status']=='미확정' and x['code'] in audit:
                x['reason'],x['audit']=audit[x['code']]
                w.writerow([x['code'],x['name'],x['n'],x['reason'],x['audit']])
    print(Counter(x.get('reason') for x in data))
    tpl=Path(__file__).with_name('parent_compare.html')
    if tpl.exists():
        html=tpl.read_text('utf8').replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c'))
        (base/'index.html').write_text(html,'utf8')
if __name__=='__main__':run()
