"""EVALUATION ONLY. Reads two immutable statement runs and local Epic FS-Q."""
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import csv, json
import openpyxl

BASE = Path(__file__).resolve().parent/'results'
KP = '5bc83290c4e633eac67e2b8100df2d5e765e60e8bd46e81452259bc5218ebad3'
KD = 'f4ca8d2fa57f5e4aef368ac057dc881660e4e6d1d3bc78562161d4af0fac3282'
OUT = BASE/'evaluation_only/q3_totals'
MONTHS = (3,6,9)
def pinned(path, key):
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=key:
        raise ValueError(path)
    return raw

def compare(job):
    market, r, folder = job
    st = r.get('st',{})
    amt = st.get('TQA')
    f = folder/(r['code']+'.xlsx')
    row = dict(시장=market,종목코드=r['code'],회사=r['name'],접수번호=r['receipt'],
               공시범위=st.get('scope'),공시누적원=amt,공시상태='확보' if amt else '누적 0' if amt==0 else r.get('status') or
               ('전사액 미확보' if r['receipt'] else '본문 없음'),한경상태='파일 없음',
               한경범위='미확인',한경계정='',한경1분기원=None,한경2분기원=None,한경3분기원=None,
               한경누적원=None,차이원=None,절대오차율퍼센트=None,판정='비교 불가',
               공시3분기원=st.get('TQQ'),분기차이원=None,파일해시='')
    if not f.exists():
        return row
    raw=f.read_bytes()
    row['파일해시']=sha256(raw).hexdigest()
    w=openpyxl.load_workbook(BytesIO(raw),data_only=True,read_only=True)
    try:
        if str(w['Cover']['D9'].value).removeprefix('A')!=r['code']:
            row['한경상태']='코드 불일치'
            return row
        head=list(w['FS-Q'].iter_rows(max_row=9,values_only=True))
    finally:
        w.close()
    label=str(head[8][1]).strip()
    row['한경계정']=label
    if '백만원' not in str(head[6][1]) or label not in ('매출액','영업수익'):
        if label=='보험손익':
            row['한경상태']='보험손익'
        else:
            row['한경상태']='단위·계정 확인 필요'
        return row
    for field,mo in enumerate(MONTHS,1):
        idx=[i for i,x in enumerate(head[6]) if getattr(x,'year',None)==2026 and x.month==mo]
        if len(idx)==1:
            v=head[8][idx[0]]
            if type(v) in (int,float):
                row[f'한경{field}분기원']=round(Decimal(str(v))*1000000)
    q=[row[f'한경{i}분기원'] for i in (1,2,3)]
    if None in q:
        row['한경상태']='분기 누락'
        return row
    b=sum(q)
    row.update(한경누적원=b,한경상태='확보' if b else '누적 0')
    if amt and b:
        diff=amt-b
        a=abs(diff)
        verdict=('원 일치' if not a else '1.5만원 이내' if a<=15000 else '150만원 이내' if a<=1500000
                 else '0.1% 이내' if a*1000<=abs(b) else '1% 이내' if a*100<=abs(b) else '1% 초과')
        row.update(차이원=diff,절대오차율퍼센트=100*a/abs(b),판정=verdict,
                   분기차이원=st['TQQ']-q[2] if 'TQQ' in st else None)
    return row

if __name__=='__main__':
    kp=[json.loads(x) for x in pinned(BASE/'q3_828_axis_audit/v2'/KP/'evidence.jsonl',KP).splitlines()]
    kd=json.loads(pinned(BASE/'dart_q3_statement'/(KD+'.json'),KD))['rows']
    jobs=[]
    for m,ds,suffix,n in [('KOSPI',kp,'',828),('KOSDAQ',kd,'_kosdaq',1835)]:
        folder=BASE/('epic_excel'+suffix)
        codes={r['code'] for r in ds}
        assert len(ds)==len(codes)==n and all(p.stem in codes for p in folder.glob('*.xlsx'))
        jobs.extend((m,r,folder) for r in ds)
    with ProcessPoolExecutor(5) as pool:
        rows=list(pool.map(compare,jobs,chunksize=10))
    OUT.mkdir(parents=True,exist_ok=True)
    dest=OUT/'comparison.csv'
    with dest.open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    print(Counter(r['한경상태'] for r in rows),Counter(r['판정'] for r in rows))
    (OUT/'manifest.json').write_text(json.dumps(dict(kospi=KP,kosdaq=KD,
        comparison=sha256(dest.read_bytes()).hexdigest(),script=sha256(Path(__file__).read_bytes()).hexdigest()),indent=2))
