import sqlite3
from types import SimpleNamespace
import pytest
import filing_first as ff

def grid(rows):
    cells={}
    layout=[]
    for i,row in enumerate(rows):
        keys=[]
        for j,v in enumerate(row):
            k=f'R{i+1}C{j+1}'
            if v is None:k=layout[-1][j]
            else: cells[k]=v
            keys.append(k)
        layout.append(keys)
    return SimpleNamespace(grid=layout,cells=cells,scale=1,number=1)

def test_merged_and_negative():
    t=grid([['사업부문','품목','매출액'],['A','a','50'],[None,'b','60'],['연결조정','-','▲10'],['합 계','-','100']])
    roots,adj,_=ff.vertical(t,100)
    assert [k['krw'] for k in roots[0]['children']]==[50,60]
    assert (roots[0]['krw'],adj[0]['krw'])==(110,-10)
    assert ff.vertical(t,120) is None

def test_shared_amount_is_not_duplicated():
    t=grid([['사업부문','품목','매출액'],['A','a','100'],[None,'b',None],['합계','-','100']])
    assert ff.vertical(t,100) is None

def test_net_requires_arithmetic():
    t=grid([['','A','A','A'],['','외부매출액','연결조정','합계'],['수익','100','(20)','80']])
    roots=[ff.node('A',100,['T1:R3C2'])]
    assert ff.horizontal(t,roots,80)[0][0]['krw']==80
    t.cells['R3C3']='(10)'
    assert ff.horizontal(t,roots,80) is None

def test_other_income_bridge():
    t=grid([['매출액 및 기타수익','150'],['외부고객수익','100'],['정부보조금 수익','50']])
    t.grid.insert(0,t.grid[0])
    assert ff.horizontal(t,[ff.node('A',100,['T1:R2C2'])],150)[1][0]['krw']==50

def test_review_preserves_decisions(tmp_path,monkeypatch):
    if not (ff.DEST/"filings.json").exists(): pytest.skip("local pilot not available")
    data=ff.load(ff.DEST/'filings.json')
    assert len(data)==50 and all(x['dart_check']=='BALANCED' for x in data)
    assert all('epic' not in z for x in data for z in x['roots'])
    monkeypatch.setattr(ff,'DEST',tmp_path)
    ff.publish(data)
    with sqlite3.connect(tmp_path/'review.sqlite') as db:
        r=db.execute('select receipt,digest from human_review limit 1').fetchone()
        db.execute("insert into decision values (?,?,'DONE','test')",r)
    db.close()
    ff.publish(data)
    with sqlite3.connect(tmp_path/'review.sqlite') as db:
        assert db.execute("select count(*) from human_review where review_status='DONE'").fetchone()[0]==1
    db.close()
    next(x for x in data if x['receipt']==r[0])['method']='new'
    ff.publish(data)
    with sqlite3.connect(tmp_path/'review.sqlite') as db:
        assert db.execute("select count(*) from human_review where review_status='DONE'").fetchone()[0]==0
    db.close()
