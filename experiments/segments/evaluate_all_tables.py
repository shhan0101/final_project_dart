"""Evaluation-only company mask. Never import in extraction."""
import csv, json, io
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256

ROOT=Path(__file__).resolve().parent/'results'
EVAL=ROOT/'evaluation_only/q3_totals'
RUN='7440a7fdb0f285fe44a46a2f55ff3bd8b0946433cabf5cad4aab749e2e399cf2'
POOL='e2e163c3cc49e28d39d1afa5d59c3fd245b9c1bb3b57cba3b130560f647ea3c0'
DEST=EVAL/'file_holders'/POOL

def read(path,key):
    data=path.read_bytes()
    if sha256(data).hexdigest()!=key:
        raise ValueError(path)
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))

def write(name,rows):
    with (DEST/name).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def main():
    base=ROOT/'all_table_candidates'/RUN
    data=read(base/(POOL+'.csv'),POOL)
    raw=(base/'filings.jsonl').read_bytes()
    assert sha256(raw).hexdigest()==RUN
    filings={r['code']:r for r in map(json.loads,raw.splitlines())}
    manifest=json.loads((EVAL/'manifest.json').read_text())
    holders=[r for r in read(EVAL/'comparison.csv',manifest['comparison']) if r['파일해시']]
    universe={r['종목코드'] for r in holders}
    assert len(holders)==len(universe)==2571
    pool=[r for r in data if r['종목코드'] in universe]
    checked=[r for r in pool if r['검산']!='미검산']
    focus=[r for r in pool if r['분류']=='우선 검토']
    bycode=defaultdict(list)
    for r in pool:
        bycode[r['종목코드']].append(r)
    DEST.mkdir(parents=True,exist_ok=True)
    write('candidates.csv',pool)
    write('priority.csv',focus)
    for r in holders:
        c=r['종목코드']
        f=filings[c]
        assert f['receipt']==r['접수번호'] and str(f['statement'].get('TQA',''))==r['공시누적원']
        a=bycode[c]
        b=[x for x in a if x['분류']=='우선 검토']
        r.update(본문표수=f['counts'].get('tables',0),금액표해석수=f['counts'].get('parsed',0),
                 단위미확인=f['counts'].get('no_unit',0),
                 검산후보수=sum(x['검산']!='미검산' for x in a),우선후보수=len(b),
                 우선표수=len({x['표'] for x in b}),우선출처='+'.join(sorted({x['출처'] for x in b})) or '없음')
    write('companies.csv',holders)
    print(len(pool),len(checked),len(focus),Counter(r['분류'] for r in pool))
    for m in ('KOSPI','KOSDAQ',''):
        u=[r for r in holders if r['시장'].startswith(m)]
        print(m,len(u),sum(bool(r['검산후보수']) for r in u),sum(bool(r['우선표수']) for r in u),
              Counter(r['우선출처'] for r in u),sum(r['우선표수']==1 for r in u),
              sum(r['본문표수'] for r in u),sum(r['금액표해석수'] for r in u),sum(r['단위미확인'] for r in u))
        print('tables',len({(r['종목코드'],r['표']) for r in focus if r['시장'].startswith(m)}))
    print(DEST)
if __name__=='__main__':
    main()
