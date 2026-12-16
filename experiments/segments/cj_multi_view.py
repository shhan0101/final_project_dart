"""Reconcile retained CJ disclosures without duplicating amounts on tag joins."""
from pathlib import Path
from html import escape
import json,csv,sqlite3
from cj_cd import read,w,code,dest

folder=dest.parent/'tree_multi'
folder.mkdir(exist_ok=True)
source=folder if (folder/'final.json').exists() else dest.parent/'tree_luna'
plan=read(source/'plan.json')['children']
items=read(source/('reviewed.json' if (source/'reviewed.json').exists() else 'final.json'))['items']
parents=read(w/'sales_pair/revenue_pairs.json')[code]['parts']
other={i for i,p in enumerate(parents) if '기타' in p['name']}
assert len(other)==1
db=sqlite3.connect(folder/'multi.sqlite')
db.executescript("""
CREATE TABLE IF NOT EXISTS parent(id INTEGER PRIMARY KEY,name TEXT,external_won INTEGER,gross_won INTEGER,internal_won INTEGER,detail INTEGER);
CREATE TABLE IF NOT EXISTS amount(ref TEXT PRIMARY KEY,category TEXT,net_won INTEGER,gross_won INTEGER,unknown_won INTEGER);
CREATE TABLE IF NOT EXISTS tag(ref TEXT,p INTEGER,label TEXT,PRIMARY KEY(ref,p,label));
CREATE VIEW IF NOT EXISTS candidates AS SELECT a.*,x.p FROM amount a JOIN
 (SELECT ref,min(p) AS p FROM tag GROUP BY ref HAVING count(distinct p)=1) x ON a.ref=x.ref WHERE category IN ('단일','부문 내 복수');
BEGIN;
DELETE FROM tag;DELETE FROM amount;DELETE FROM parent;
""")
for i,p in enumerate(parents):
    assert p['gross_won']-p['internal_won']==p['external_won']
    db.execute('INSERT INTO parent VALUES(?,?,?,?,?,?)',(i,p['name'],p['external_won'],p['gross_won'],p['internal_won'],int(i not in other)))
rows=[]
for r in items:
    tags=sorted({(plan[k]['p'],plan[k]['name']) for k in r['ids'] if plan[k]['p'] not in other})
    if r.get('tags')==['기타']:tags=[(i,'기타') for i in r['p'] if i not in other]
    if not tags:continue
    cross=len(set(r['p']))>1
    cat='부문 간 미배분' if cross else '보류' if r['mode']!='use' else '부문 내 복수' if len(tags)>1 else '단일'
    amounts=[r[k] for k in ('net','gross','raw')]
    db.execute('INSERT INTO amount VALUES(?,?,?,?,?)',[r['ref'],cat,*[v*1000000 if v!=None else None for v in amounts]])
    db.executemany('INSERT INTO tag VALUES(?,?,?)',[(r['ref'],*t) for t in tags])
    rows.append([cat,' / '.join(parents[i]['name'] for i in sorted(set(i for i,_ in tags))),' · '.join(n for _,n in tags),*amounts,r['ref']])
assert db.execute('SELECT sum(external_won),sum(gross_won) FROM parent').fetchone()==(34621217000000,41413651000000)
assert db.execute('SELECT count(*) FROM candidates').fetchone()[0]==sum(r[0] in ('단일','부문 내 복수') for r in rows)
db.execute('CREATE TABLE IF NOT EXISTS scope(ref TEXT PRIMARY KEY,reporting_scope TEXT,why TEXT)')
db.execute('DELETE FROM scope')
db.executemany('INSERT INTO scope VALUES (?,?,?)',[(r['ref'],r['scope'],r['why']) for r in items if 'scope' in r])
db.execute('CREATE TABLE IF NOT EXISTS reconciliation(p INTEGER,basis TEXT,status TEXT,delta_won INTEGER,unresolved_won INTEGER,PRIMARY KEY(p,basis))')
db.execute('DELETE FROM reconciliation')
for x in read(source/'reviewed.json')['checks'] if (source/'reviewed.json').exists() else []:
    for basis in ('net','gross'):
        v=x[basis]
        if 'status' in v:db.execute('INSERT INTO reconciliation VALUES (?,?,?,?,?)',(x['p'],basis,v['status'],None if v['delta'] is None else v['delta']*10**6,v['unresolved']*10**6))
db.commit()
def table(header,lines):
    def row(tag,cells):return '<tr>'+''.join(f'<{tag}>'+escape('—' if v is None else f'{v:,}' if type(v)==int else str(v))+f'</{tag}>' for v in cells)+'</tr>'
    return '<div><table>'+row('th',header.split())+''.join(row('td',r) for r in lines)+'</table></div>'
intro="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CJ 매출과 복수 태그</title>
<style>body{background:#f3f6fa;color:#153248;max-width:1250px;margin:4vw auto;padding:0 16px;font:16px/1.65 'Malgun Gothic',sans-serif}section{background:white;padding:20px;border-radius:16px;margin:18px 0}div{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px}td,th{padding:12px;text-align:right;border-bottom:1px solid #dde6ed;white-space:nowrap}td:first-child,th:first-child{text-align:left}td:nth-child(3){white-space:normal;min-width:120px}th{background:#eaf4f5}button{border:1px solid #afc2cd;background:white;border-radius:10px;font:inherit;padding:9px 16px;margin:4px;cursor:pointer}button.on{background:#006957;color:white}</style>
<b>CJ　·　2026년 3분기 누적　·　백만원</b><h1>사업부 매출과 복수 태그</h1>
<section>기타는 전사 합계에 포함하고 세부 분류에서 제외합니다."""
intro+=table('사업부 외부매출 총매출 내부차감 세부탐색',[[n,x//10**6,y//10**6,z//10**6,'대상' if b else '제외'] for n,x,y,z,b in db.execute('SELECT name,external_won,gross_won,internal_won,detail FROM parent')]+[['전사 합계',34621217,41413651,6792434,'—']])+'</section>'
h='분류 상위사업부 세부사업태그 회사순매출 회사총매출 기준미상 근거키'
with (folder/'tags.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(h.split());writer.writerows(rows)
page=intro+'<p>세부 금액은 하위 회사 기준입니다. 복수 태그는 같은 금액을 공유합니다. 부문 간 미배분과 보류는 개별 사업부 합산에서 제외했습니다.</p>'
blocks=''
for i,label in enumerate(['복수 태그','단일','보류','전체']):
    subset=[r for r in rows if label=='전체' or r[0]==label or label=='복수 태그' and r[0] in ('부문 내 복수','부문 간 미배분')]
    page+=f'<button onclick="tab({i})">{label} · {len(subset)}</button>'
    blocks+='<section class="panel">'+table(h,subset)+'</section>'
page+=blocks+"""<script>function tab(i){document.querySelectorAll('.panel').forEach((x,j)=>x.hidden=i!==j);document.querySelectorAll('button').forEach((x,j)=>x.classList.toggle('on',i===j))}tab(0)</script></html>"""
(folder/'index.html').write_text(page,encoding='utf8')
print(list(db.execute('SELECT category,count(*) FROM amount GROUP BY category')))
db.close()
