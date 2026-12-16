"""Read-only benchmark after freezing DART. Match by amounts independent of name and order."""
from consolidated_score50 import OUT,readcsv,close,load,ROOT,closing,sqlite3,csv
from score_repeat import read_refs,won,load_workbook
from collections import Counter
def identical(a,b):
    return len(a)==len(b)>0 and all(close(x,y) for x,y in zip(sorted(a),sorted(b)))
def run():
    data=load(OUT/'evidence.json');review=load(OUT/'manual_review.json')
    comp=readcsv(OUT/'comparison.csv');rows=[]
    with closing(sqlite3.connect((OUT.parent/'reconcile.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for d,b in zip(data,comp):
            code=d['code'];assert code==b['code']
            ref=read_refs(db,code)
            path=ROOT/db.execute('select source_file from epic_company where code=?',(code,)).fetchone()[0]
            with closing(load_workbook(path,read_only=True,data_only=True)) as wb:
                q=list(wb['FS-Q'].values)
            cols=[j for j,u in enumerate(q[6]) if getattr(u,'year',0)==2026 and u.month in (3,6,9)]
            assert len(cols)==3 and '매출액' in q[8][:6]
            total=sum(won(q[8][j]) for j in cols)
            assert total==int(b['epic_total']) and len(ref)==int(b['reference_rows'])
            a=[v for name,v in ref]
            idx=review[d['receipt']]['choice']
            p=d['plans'][int(idx)-1] if idx.isdigit() else None
            x=[z['krw'] for z in p['roots']] if p else []
            assert identical(x,a)==(b['current_money']=='True')
            status=b['current_status']
            if status!='전 행 일치' and identical(x,a):status='금액만 전 행 일치'
            alt=[str(v['table']) for v in d['plans'] if identical([z['krw'] for z in v['roots']],a) and not identical(x,a)]
            rows.append([code,d['name'],status,d['total'],total,total-d['total'],close(d['total'],total),sum(a),sum(a)-total,len(a),len(x),b['current_hits'],b['division_labels'],b['epic_labels'],','.join(alt)])
            if alt:print(d['name'],alt)
    assert len(rows)==50
    print(Counter(r[2] for r in rows),sum(r[6] for r in rows),sum(close(r[7],r[4]) for r in rows))
    with (OUT/'epic_recheck.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow('종목코드,회사,결과,DART연결매출,한경전체매출,한경전체-DART,전사0.1%이내,한경분류행합계,한경분류행합계-한경전체,한경행수,DART행수,명칭금액일치행,DART분류,한경분류,금액일치다른표번호'.split(','));w.writerows(rows)
if __name__=='__main__':run()
