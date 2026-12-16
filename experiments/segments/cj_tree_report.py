from pathlib import Path
import json
j=Path('results/CJ_2026Q3')
o=j/'tree_luna'
def load(p):return json.loads(p.read_text(encoding='utf8'))
def costs(us):
 x=sum(v['input_tokens'] for v in us);y=sum(v['output_tokens'] for v in us)
 wr=sum(v['input_tokens_details'].get('cache_write_tokens',0) for v in us)
 ca=sum(v['input_tokens_details'].get('cached_tokens',0) for v in us)
 return [len(us),x,y,x+y,wr,ca,round((.1*(x-wr-ca)+.125*wr+.01*ca+.5*y)/1e6,9)]
old=load(j/'explore/all.json')
new=[load(f)['usage'] for f in sorted(o.glob('call*.json'))]
separate=[v for i in range(4) for v in load(j/f'explore/one{i}.json')['usage']]
pricing={'기존 회사 일괄':costs(old['usage']),'기존 사업부별':costs(separate),'신규 2단계':costs(new)}
from html import escape
from collections import Counter
import csv,sqlite3,zipfile
final=load(o/'final.json')
plan=load(o/'plan.json')['children']
facts=load(o/'facts.json')
used=[r for r in final['items'] if r['mode']=='use']
assert len(set(i for r in used for i in r['ids']))==sum(len(r['ids']) for r in used)
assert len(set(r['ref'] for r in used))==len(used)
print(Counter('양쪽' if x['net'] else '총액' if x['gross'] else '미분류' for x in used))
print('ids',sum(len(r['ids']) for r in used),sum(len(r['ids']) for r in used if len(r['ids'])==1))
def csvfile(name,head,rows):
 with (o/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head.split());w.writerows(rows)
def table(head,rows):
 def row(tag,xs):return '<tr>'+''.join(f'<{tag}>'+escape('—' if v is None else f'{v:,}' if type(v)==int else str(v))+f'</{tag}>' for v in xs)+'</tr>'
 return '<div><table>'+row('th',head.split())+''.join(row('td',xs) for xs in rows)+'</table></div>'
names=['식품·식품서비스','생명공학','물류·신유통','엔터테인먼트·미디어','기타']
import sys
sys.path.insert(0,'.')
from cj_luna_tree import parents,verify,Pick
assert verify([type('C',(),i) for i in plan],facts,[Pick.model_validate(r) for r in json.loads(load(o/'call3.json')['text'])['picks']])==load(o/'rounds.json')[-1]
head='방식 호출 입력 출력 합계 캐시쓰기 캐시읽기 예상USD'
costrows=[[k,*v] for k,v in pricing.items()]
csvfile('cost.csv',head,costrows+[[f'신규 호출 {i+1}',*costs([v])] for i,v in enumerate(new)])
page="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CJ | Luna 세부사업 검산</title>
<style>body{background:#f3f6fa;margin:3vw auto;width:94%;max-width:1320px;color:#132f47;font:16px/1.65 'Malgun Gothic',sans-serif}header,section{padding:24px;background:white;margin:16px 0;border-radius:15px}header{background:#102f47;color:white}h2,h1{margin:0 0 10px}div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}th,td{border-bottom:1px solid #d9e2ed;padding:11px;text-align:right;white-space:nowrap}th{color:#236b68;background:#eaf5f4}td:first-child,th:first-child{text-align:left}section td:last-child{white-space:normal;min-width:120px}a{color:#8bf4d9}summary{cursor:pointer;color:#006864}small{color:#536680}b{color:#a54920}</style>
<header>CJ　001040　/　2026년 1~9월 누적　/　단위 백만원<h1>세부 사업을 먼저 분류한 결과</h1>상위 기준 검산 통과 0 / 5　·　세부 사업 31개　·　금액 후보 17건　·　보류 3건<br><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261116001265">CJ 공시 원문 ↗</a></header>
<section><h2>01　실행 비용</h2>"""+table(head,costrows)+"""<small>기존은 4개 사업군의 회사별 탐색, 신규는 기타를 포함한 5개 사업부의 세부 사업 탐색입니다. 기존 호출은 저장된 사용량으로 계산했습니다. 100만 토큰당 일반 입력 $0.10, 캐시 쓰기 $0.125, 읽기 $0.01, 출력 $0.50입니다.</small></section>"""
comparison=[]
for i,x in enumerate(final['checks']):
 a=sum(v['amount'] for v in old['items'] if v['parent']==i and v['status']=='합산') if i<4 else None
 comparison.append([names[i],*parents[i][1:],a,x['net']['subtotal'],x['gross']['subtotal'],x['raw'] or None,len(x['missing'])])
h='사업부 CJ외부 CJ총액 기존혼합합계 신규순매출부분합 신규총매출부분합 신규기준미상 미대응사업수'
csvfile('compare.csv',h,comparison)
page+='<section><h2>02　사업부별 근거 금액 비교</h2><p>기존 합계에는 중복 가능성이 있습니다. 신규는 자회사 기준의 순매출과 총매출, 기준 미상 금액을 분리했습니다. <b>세 열을 더하면 중복됩니다.</b> 금액 후보가 있어도 CJ그룹 기준으로 배분이 확정된 것은 아닙니다.</p>'+table(h,comparison)+'<p>사업군 분류와 금액의 범위가 다릅니다. 예를 들어 핵심소재는 식품과 생명공학에 걸쳐 보류했고 건설은 T8 귀속 충돌로 제외했습니다. 기타의 IT서비스는 CGV 조정 전 수치로 상위 총액과 88,109 차이가 납니다.</p></section>'
rows=[]
for i,n in enumerate(names):
 block=[]
 for r in final['items']:
  if i not in r['p']:continue
  a=['후보' if r['mode']=='use' else '보류',' · '.join(plan[k]['name'] for k in r['ids']),r['net'],r['gross'],r['raw'],r['ref'],r['why']]
  block.append(a)
  if i==min(r['p']):rows.append([' / '.join(names[p] for p in r['p']),*a])
 page+='<section><h2>'+n+'</h2>'+table('상태 세부사업 순매출 총매출 기준미상 선택키 Luna판단',block)+'<small>미대응 또는 보류　'+escape(', '.join(plan[k]['name'] for k in final['checks'][i]['missing']) or '없음')+'</small></section>'
page+='<section><h2>03　실험 한계</h2>사업별 키워드로 검색한 뒤 CJ용으로 사전 검토한 8개 표의 28개 후보 키에서 선택했습니다. 여러 사업이 한 키에 대응하면 금액을 한 번만 저장했습니다. 핵심소재는 위 두 사업부에 참고로 표시하고 CSV에서는 한 번만 보존했습니다. 극장 입장료는 극장 전체 매출을 포괄하지 않습니다. 자회사 공시, 한경 정답지, 비율 배분은 사용하지 않았습니다.</section></html>'
csvfile('selection.csv','사업부 상태 세부사업 순매출백만원 총매출백만원 미분류백만원 선택키 Luna판단',rows)
csvfile('taxonomy.csv','번호 사업부 세부사업 검색어 분류근거',[[i,names[x['p']],x['name'],', '.join(x['keywords']),x['evidence']] for i,x in enumerate(plan)])
(o/'index.html').write_text(page,encoding='utf8')
with sqlite3.connect(o/'results.sqlite') as db:
 db.executescript('CREATE TABLE IF NOT EXISTS detail(id INTEGER PRIMARY KEY,parent TEXT,name TEXT);CREATE TABLE IF NOT EXISTS evidence(ref TEXT PRIMARY KEY,net_won INTEGER,gross_won INTEGER,unknown_won INTEGER,status TEXT,group_verified INTEGER);CREATE TABLE IF NOT EXISTS mapping(id INTEGER,ref TEXT,PRIMARY KEY(id,ref));DELETE FROM mapping;DELETE FROM detail;DELETE FROM evidence;')
 db.executemany('INSERT INTO detail VALUES (?,?,?)',[(i,names[x['p']],x['name']) for i,x in enumerate(plan)])
 for r in final['items']:
  db.execute('INSERT INTO evidence VALUES (?,?,?,?,?,0)',[r['ref'],*[None if r[k]==None else r[k]*1000000 for k in ['net','gross','raw']],r['mode']])
  db.executemany('INSERT INTO mapping VALUES (?,?)',[(i,r['ref']) for i in r['ids']])
 assert db.execute("select count(*) from evidence where status='use'").fetchone()[0]==17
with zipfile.ZipFile(o/'CJ_luna.zip','w',zipfile.ZIP_DEFLATED) as z:
 for name in ('index.html','results.sqlite','compare.csv','selection.csv','cost.csv','taxonomy.csv','rounds.json','final.json','facts.json','ranked.json'):
  z.write(o/name,name)
with zipfile.ZipFile(o/'CJ_luna.zip') as z:assert not z.testzip()
print(comparison,pricing)
