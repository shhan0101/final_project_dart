"""Compare frozen Q3 outputs. Run separately after bench_batch33.py finishes."""
from .compare_supervisor import PIPELINE33, DART_XML, PROJECT_ROOT, read, one, usage
from hashlib import sha256
from decimal import Decimal
from collections import Counter
from html import escape as esc
import csv
import sys

sol='--sol' in sys.argv
luna='--luna' in sys.argv
if sol and luna:
    raise SystemExit('Choose one experiment')
stem='q3-33-luna' if luna else 'q3-33-sol' if sol else 'q3-33-v2'


def priced(calls, sol=sol):
    z=usage(calls)
    if sol:
        supervisor=usage([c for c in calls if c['role']=='supervisor'])
        z['usd']=round(z['usd']+19*supervisor['usd'],8)
    return z

source=PIPELINE33/'product_combined33_01'
display=one(source,'display-*/frozen-*.json')
data=read(display)
settings=read(source/data['settings'])
original=read(source/settings['source_frozen'])
previous=data['results']
basecalls=[]
stagecalls=[]
arm={}
for name in ('product_replay31_01','product_live2_02'):
    folder=PIPELINE33/name
    frozen=one(folder,'config-*/frozen-*.json')
    assert any(s.endswith(frozen.name) for s in original['sources'])
    packet=read(frozen)
    config=read(folder/packet['settings'])['cohort']
    assert config['source']=='DART XML' and config['model']=='gpt-6-luna' and config['period']=='CFY2026dTQA'
    for item in packet['results']:
        assert item in original['results']
        arm[item['code']]=folder

def prepare(x):
    code=x['code']
    calls=x['first_calls']+x['calls']
    for c in x['first_calls']:
        assert read(one(PIPELINE33/'fresh33_basis_01',c['key']+'-*.json'))['usage']==c['usage']
    for c in x['calls']:
        assert read(arm[code]/'calls'/c['file'])['usage']==c['usage']
    basecalls.extend(calls)
    stage=x.get('stage_three')
    if stage:
        f=one(PIPELINE33/'fresh33_basis_01'/'composition'/code,'frozen-*.json')
        assert read(f)==stage and f.stem.endswith(x['stage_three_hash']) and stage['filing_sha']==x['filing_sha']
        stagecalls.append(stage)
        calls=calls+[stage]
    if x.get('product_checked'):
        parents=[dict(name=n,krw=v,table=x['final_table'],value=ref,adjustment=False) for n,v,ref,*_ in x['projection'][0]]
        groups=[]
    else:
        parents=x['parents']
        groups=[dict(parent='S'+str(1+parents.index(g['parent'])),parts=g['children'],residual=g['unallocated']) for g in x['details'] if g['children']]
    gap=sum(p['krw'] for p in parents)-x['total']
    assert gap==x.get('product_gap',x.get('gap')), (code,gap)
    return dict(x,stats=usage(calls),elapsed_s=None,result=dict(level=x['level'],parents=parents,details=groups,gap=gap))

old=[prepare(x) for x in previous]
ot=usage(basecalls+stagecalls)
print('old',usage(basecalls),ot)


prior_dir=PIPELINE33/('q3_batch_search33_sol01' if luna else 'q3_batch_search33_02' if sol else 'q3_batch_search33_01')
prior_file=one(prior_dir,'frozen-*.json')
prior=read(prior_file)
prior_cfg=read(prior_dir/prior['settings'])
prior_stats=dict(priced([c for b in prior['results'] for c in b['calls']],sol=luna),elapsed_s=prior['elapsed_s'])
dest=PIPELINE33/('q3_batch_search33_luna01' if luna else 'q3_batch_search33_sol01' if sol else 'q3_batch_search33_02')
nf=one(dest,'frozen-*.json')
newdata=read(nf)
cfg=read(dest/newdata['settings'])
assert cfg['period']=='CFY2026dTQA' and cfg['model']=='gpt-6-luna'
assert all(prior_cfg[k]==cfg[k] for k in ('input_file','period','cohort','model','rounds','token_budget','company_workers','max_tables','retries'))
new=newdata['results']
assert len(new)==len(old)==len(arm)==33
pairs=list(zip(old,new,strict=True))
for (a,b),before in zip(pairs,prior['results'],strict=True):
    assert before['filing_sha']==b['filing_sha'] and before['code']==b['code']
    assert all(a[k]==b[k] for k in ('code','receipt','scope','currency','filing_sha','total'))
    assert sha256((DART_XML/b['code']/(b['receipt']+'.xml')).read_bytes()).hexdigest()==b['filing_sha']
    cs=[read(dest/'calls'/b['code']/c['file']) for c in b['calls']]
    assert len(cs)==len(list((dest/'calls'/b['code']).glob('*.json')))
    assert usage(cs)==usage(b['calls'])
    if sol or luna:
        assert all(c['model']==('gpt-6-sol' if sol and c['role']=='supervisor' else 'gpt-6-luna') for c in cs)
        assert b.get('segment_attempts',0)<=2
    b.update(stats=priced(cs),incomplete=sum(c['status']!='completed' for c in cs))
all_new=[c for b in new for c in b['calls']]
nt=dict(priced(all_new),elapsed_s=newdata['elapsed_s'])
print('new',nt)

def isseg(x):return x['result']['level']=='SEGMENT'
def count(x):return sum(len(g['parts']) for g in x['result']['details'])
def short(x):
    r=x['result']
    if x.get('failure'):return '실행 오류'
    if not r['parents']:return '미확보'
    if not isseg(x):return '전사 품목 '+str(len(r['parents']))+'개'
    return '세부 '+str(count(x))+'개' if count(x) else '사업부 유지'
def sig(x):
    r=x['result']
    norm=lambda s: ''.join(s.split())
    top=sorted((norm(p['name']),p['krw']) for p in r['parents'])
    parts=sorted((norm(r['parents'][int(g['parent'][1:])-1]['name']),norm(p['name']),p['krw']) for g in r['details'] for p in g['parts'])
    return isseg(x),top,parts
def verdict(a,b):
    if not b['result']['parents']:return short(b)
    m,n=sig(a),sig(b)
    if m==n:return '동일'
    if m[0]!=n[0]:return '구조 변경'
    if not m[0] and sorted(v for _,v in m[1])==sorted(v for _,v in n[1]):return '품목명 차이'
    if m[1]!=n[1]:return '상위 항목 차이' if m[0] else '품목 차이'
    return '세부 차이'
print(Counter(verdict(a,b) for a,b in pairs))
for a,b in pairs:
    print(a['company'],short(a),short(b),verdict(a,b),b['stats']['total'],b['incomplete'])

def fmt(v):return f'{Decimal(v)/100000000:,.2f}'
def td(v):return '<td>'+esc(str(v))+'</td>'
def table(fields, rows):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+esc(s)+'</th>' for s in fields.split('|'))+'</tr></thead><tbody>'+''.join('<tr>'+''.join(map(td,row))+'</tr>' for row in rows)+'</tbody></table></div>'
def stats(z):
 return [z['calls'],f"{z['input']:,}",f"{z['output']:,}",f"{z['total']:,}",f"${z['usd']:.7f}",f"{z['elapsed_s']:.1f}초" if z.get('elapsed_s') else '미기록']
def summary(x):return dict(x['stats'],elapsed_s=x['elapsed_s'])
def nodes(x):
 r=x['result']
 subs={g['parent']:g for g in r['details']}
 buf=''
 def line(label,amount,kind='',hint=''):
  return f'<div class="line {kind}" title="{esc(hint,quote=True)}"><span>{esc(label)}</span><strong>{fmt(amount) if amount!=None else ""}</strong></div>'
 for i,p in enumerate(r['parents'],1):
  sid='S'+str(i)
  buf+=f'<div class="branch" data-name="{esc(p["name"])}">'
  buf+=line(p['name'],p['krw'],'neg' if p['krw']<0 else 'main',p['table']+' '+p['value'])
  if sid in subs:
   g=subs[sid]
   for item in g['parts']:
    buf+=line('↳ '+item['name'],item['krw'],'sub',item['table']+' '+item['value'])
   if g.get('residual'):buf+=line('↳ 미분류 잔여',g['residual'],'sub')
  elif r['level']=='SEGMENT' and not p['adjustment']:
   buf+=line('↳ 세부 미확보',None,'sub')
  buf+='</div>'
 if r['parents']:
  buf+=line('전사 매출',x['total'],'sum')
 return buf or '<p>세부 및 상위표 미확보</p>'+line('전사 매출 기준',x['total'],'sum')

def panel(x,tag):
    s=f'<article><h3>{tag} · {short(x)}</h3>'
    z=x['stats']
    s+=f"""<small>{z['calls']}회　{z['total']:,} 토큰　${z['usd']:.7f}　{stats(summary(x))[-1]}</small>"""
    s+=nodes(x)
    gap=x['result'].get('gap')
    if gap is not None:s+=f'<small>상위 합계 − 전사 매출　{gap:+,}원</small>'
    if x.get('stage_three'):
        s+='<details><summary>기존 3차 통합 결과 · 추정 포함</summary><small>3차 구성비의 기준액과 원표 금액입니다. 법인 구성 추정은 사업부 실측 매출과 별도로 봐야 합니다.</small>'
        for g in x['stage_three']['composition']['groups']:
            s+=f"""<p><b>{esc(g['name'])} · {esc(g['status'])}</b>　기준 {fmt(g['denominator'])}</p>"""
            for p in g['parts']:
                val=p.get('amount') if p.get('amount') is not None else p.get('computed_amount')
                s+='<div class="line sub"><span>'+esc((p.get('owner') or '')+' '+p['label'])+'</span><strong>'+(fmt(val) if val is not None else '—')+'</strong></div>'
        s+='</details>'
    if x.get('failure'):s+='<p>'+esc(x['failure'])+'</p>'
    if x.get('incomplete'):s+=f"<p>미완료 응답 {x['incomplete']}회</p>"
    if x.get('history'):
        s+='<details><summary>신규 탐색 이력과 종료 근거</summary>'
        for h in x['history']:
            s+='<p>'+('상위표' if h['role']=='select' else '세부')+' · '+esc(', '.join(h['tables']) or '선택 없음')+f" · 추가 후보 {h.get('extra_count',0)}개</p>"
            for c in h['checks']:s+='<small>'+esc(' · '.join(map(str,c)))+'</small>'
        s+='<p>모델 설명　'+esc(x.get('plan',{}).get('reason',''))+'</p>'
        s+='<p>실제 채택 결과　'+esc(short(x))+'</p></details>'
    return s+'</article>'
html="""<!doctype html><html lang="ko"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>매출 추출 · 3분기 33개사 비교</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f9;font:14px/1.55 system-ui;color:#172f48;word-break:keep-all;font-variant-numeric:tabular-nums}main{max-width:1170px;margin:auto;padding:24px 2.5% 70px}header{background:#112e48;border-radius:17px;color:#fff;padding:22px 26px}header b{color:#83e5cd}h1{font-size:clamp(21px,3.5vw,32px);margin:8px 0}h2{font-size:21px;margin:26px 0 9px}h3{font-size:16px;margin:0;color:#284e76}article+article h3{color:#057060}.scroll{overflow:auto;background:white;border-radius:12px}table{border-collapse:collapse;white-space:nowrap;width:100%}td,th{padding:10px 12px;border-bottom:1px solid #e4edf1;text-align:right}th{background:#e1ebf4;font-weight:600}td:first-child,th:first-child{text-align:left}small{display:block;color:#54697d;margin:6px 0;overflow-wrap:anywhere}.split{display:grid;grid-template-columns:1fr 1fr;gap:12px}article{padding:16px;background:white;border-top:4px solid #477ab2;border-radius:12px;min-width:0}article+article{border-color:#118677}.line{display:flex;justify-content:space-between;gap:7px;align-items:baseline;padding:6px 2px;border-top:1px solid #eef1f4}.sub{font-size:13px;color:#506781;padding:3px 2px 3px 14px;border:none}.sub strong{font-weight:400}.neg{color:#a53d2c}.sum{background:#e8f5f3;font-weight:bold;padding:8px;margin-top:8px}summary{cursor:pointer;color:#086755}details{margin-top:15px}nav{display:flex;flex-wrap:wrap;gap:12px;margin:14px 0}a{color:#08695b;text-decoration:none;font-weight:600}p{margin:8px 0}section{scroll-margin-top:14px}strong{white-space:nowrap}@media(max-width:710px){article{padding:8px}.split{gap:5px}.line{flex-wrap:wrap;gap:0}.line strong{width:100%;text-align:right}.sub{padding-left:5px}h3{font-size:14px}body{font-size:13px}}nav{position:sticky;top:0;background:#f2f5f9;padding:10px 0;z-index:5}input,select,button{padding:9px;border-radius:8px;border:1px solid #afc5cc;background:white;color:#16485b}section{scroll-margin-top:120px}section h2 small{display:inline;font-size:13px}button{cursor:pointer}tbody tr:hover{background:#edf9f5}article{overflow-wrap:anywhere}th{position:sticky;top:0}.list .scroll{max-height:490px}a:hover{text-decoration:underline}</style>

<main><header id="top"><b>2026년 1~9월 누적　 /　 GPT-6 Luna　 /　 DART 공시</b><h1>33개사 매출 추출 비교</h1>왼쪽은 기존 파이프라인, 오른쪽은 일괄 탐색과 선택적 재탐색을 적용한 멀티에이전트입니다.</header>"""
out=PROJECT_ROOT/'outputs'/'period10_1225'
out.mkdir(parents=True,exist_ok=True)
missing=[x for x in new if not x['result']['parents']]
period_hits=sum(any(c[-1]=='no current period' for h in x.get('history',[]) for c in h['checks']) for x in missing)
html+=f"""<div style="padding:16px;background:#fff4dd;border-radius:12px;margin-top:16px"><b>신규에서 33개사 중 {33-len(missing)}개사의 매출 구성을 확보했습니다.</b><br>미확보 {len(missing)}개사는 전사 매출까지만 확인됐습니다. 이 중 {period_hits}개사에서 기간 확인 실패가 최소 한 번 기록됐습니다. 미확보 기업에 사용한 토큰은 {sum(x['stats']['total'] for x in missing):,}개입니다.</div>"""
if luna:
    v2=read(one(PIPELINE33/'q3_batch_search33_02','frozen-*.json'))['results']
    assert all(a['filing_sha']==b['filing_sha'] for a,b in zip(old,v2,strict=True))
    experiments=[('고정 파이프라인',old,ot),('이전 Luna',v2,usage([c for x in v2 for c in x['calls']])),
                 ('사업부 우선 · Sol + Luna',prior['results'],prior_stats),('사업부 우선 · Luna',new,nt)]
    html+='<h2>33개사 비교</h2>'+table('실행|매출 구성 확보|사업부 구조|상위 일치 / 14|세부 확보 기업|세부 항목|토큰|추정 비용',[
        [name,sum(bool(x['result']['parents']) for x in rows),sum(map(isseg,rows)),
         sum(isseg(a) and isseg(x) and sig(a)[1]==sig(x)[1] for a,x in zip(old,rows)),
         sum(count(x)>0 for x in rows),sum(map(count,rows)),f"{cost['total']:,}",f"${cost['usd']:.5f}"]
        for name,rows,cost in experiments])
    html+='<small>상위 일치는 기존 14개사의 사업부·조정 이름과 금액이 같은 경우입니다. 세부 항목 수는 3차 추정 전 기준입니다. 확보 여부는 정확도와 구분합니다.</small>'
    rejected=[]
    for before,after in zip(prior['results'],new):
        if before['result']['parents']:
            continue
        turns=[read(prior_dir/'calls'/before['code']/c['file']) for c in before['calls'] if c['role']=='supervisor']
        assert turns[-1]['schema']['properties']['action']['enum']==['finish']
        reasons=set()
        for h in before['history']:
            for check in h['checks']:
                reason=check[-1]
                if isinstance(reason,str):
                    reasons.add('전사 합계 불일치' if reason.startswith('gap ') else
                                {'no current period':'기간 확인 실패','cell or label mismatch':'셀·이름 불일치'}.get(reason,reason))
        rejected.append([before['company'],len(before['history']),', '.join(sorted(reasons)),short(after)])
    html+='<h2>Sol 실행에서 매출 구성을 확보하지 못한 기업</h2>'+table('회사|탐색 횟수|검산 기록|이번 Luna 결과',rejected)
    html+='<small>이 회사들의 마지막 판단에서는 코드가 종료만 허용했습니다. 첫 시도 후 사업부 단서가 없거나 두 번의 사업부 탐색을 마치면 추가 검색을 요청할 수 없습니다.</small>'
html+='<h2>전체 사용량</h2>'
html+=table('실행|호출|입력|출력|전체 토큰|추정 비용|시간',[[label,*stats(z)] for label,z in [('기존 1·2차',usage(basecalls)),('기존 3차 포함',ot),('멀티 수정 전',prior_stats),('멀티 수정 후',nt)]])
if sol or luna:
    models=[(name,priced([c for c in all_new if (c['role']=='supervisor')==flag]))
            for name,flag in [('Sol · 오케스트레이터' if sol else 'Luna · 오케스트레이터',True),('Luna · 검색과 추출',False)]]
    print(models)
    html+='<h2>모델별 사용량</h2>'+table('역할|호출|입력|출력|토큰 합계|추정 비용',[[name,*stats(z)[:-1]] for name,z in models])
    link='q3-luna-side.html' if luna else 'q3-sol-side.html'
    html+=f'<p><a href="{link}">항목별 좌우 대조표 열기 →</a></p>'
    html+='<h2>기존 사업부 구조 유지 여부</h2>'
    def match(a,x):
        if not isseg(x):return short(x)
        return '사업부·금액 동일' if sig(a)[1]==sig(x)[1] else '사업부 표 차이'
    targets=[(a,p,b) for (a,b),p in zip(pairs,prior['results']) if isseg(a)]
    html+=table('기업|기존|이전 실행|이번 실행|이번 세부 결과',[
        [a['company'],short(a),match(a,p),match(a,b),short(b)] for a,p,b in targets])
    html+='<small>사업부·금액 동일은 조정 행을 포함해 공백과 순서를 제외한 상위 이름과 금액이 모두 일치하는 경우입니다.</small>'
else:
    html+='<h2>기간 검증과 그룹 합산 수정 전후</h2>'
html+=table('구분|구성 확보 기업|사업부 하위 항목|전사 품목표 기업|사업부만 유지',[
    [label,sum(bool(x['result']['parents']) for x in rows),sum(map(count,rows)),
     sum(bool(x['result']['parents']) and not isseg(x) for x in rows),
     sum(isseg(x) and not count(x) for x in rows)]
    for label,rows in [('기존 파이프라인',old),('멀티 수정 전',prior['results']),('멀티 수정 후',new)]])
html+='<details><summary>수정 전 미확보 기업별 변화</summary>'+table('회사|수정 전|수정 후|기존 파이프라인',[
    [b['company'],short(pr),short(b),short(a)] for (a,b),pr in zip(pairs,prior['results']) if not pr['result']['parents']])+'</details>'
html+=f"""<p>기존 3차 포함 대비　토큰 {(nt['total']/ot['total']-1)*100:+.1f}%　·　추정 비용 {(nt['usd']/ot['usd']-1)*100:+.1f}%</p>
<small>기존 31개사 저장 응답과 2개사 재실행을 합산했습니다. 기존 3차 포함 행에는 8개사의 구성비 산출도 들어갑니다. 신규는 최대 5개사 동시 실행, 공통 입력 준비 시간 제외입니다. 비용은 입력 $0.10, 출력 $0.50 / 100만 토큰을 일괄 적용한 추정값입니다. 테마 매칭 제외.</small>"""
summary_rows=[]
sections=''
for a,b in pairs:
    tag=verdict(a,b)
    code=a['code']
    summary_rows.append([a['company'],tag,short(a),short(b),f"{a['stats']['total']:,}",f"{b['stats']['total']:,}",f"${a['stats']['usd']:.7f}",f"${b['stats']['usd']:.7f}",f"{b['elapsed_s']:.1f}초"])
    sections+=f"""<section id="c{code}" data-tag="{tag}" data-name="{esc(a['company'])} {code}"><h2>{esc(a['company'])}　<small>{tag} · {code} · {a['scope']} · 접수 {a['receipt']}</small>　<a href="#top">↑</a></h2><div class="split">"""+panel(a,'기존 파이프라인')+panel(b,'신규 에이전트')+'</div></section>'
labels=Counter(row[1] for row in summary_rows)
html+='<h2>추출 결과</h2><p>'+'　·　'.join(f'{k} {n}개사' for k,n in labels.items())+'</p>'
html+='<small>동일 여부는 3차 통합 전 사업부·품목·세부 항목의 이름과 원 단위 금액을 비교합니다. 공백과 순서는 무시하며 정확도 판정은 하지 않습니다. 품목명 차이는 금액 목록이 일치하는 경우입니다. 기존 3차 구성비와 추정 내역은 해당 회사 왼쪽에서 펼칠 수 있습니다.</small>'
html+='<nav><input type="search" id="query" placeholder="회사명 또는 종목코드" aria-label="회사 검색"><select id="filter" aria-label="비교 필터"><option value="">전체</option><option>차이만</option>'+''.join(f'<option>{k}</option>' for k in labels)+'</select><button id="reset">초기화</button><a download href="q3-33.csv">측정 CSV ↓</a><a download href="q3-33-items.csv">매출 CSV ↓</a><span id="num"></span></nav>'
grid=table('회사|비교|기존 결과|신규 결과|기존 토큰|신규 토큰|기존 비용|신규 비용|신규 시간',summary_rows)
for a,b in pairs:
    title=esc(a['company'])
    grid=grid.replace('<td>'+title+'</td>',f"""<td><a href="#c{a['code']}">{title}</a></td>""")
html+='<div class="list">'+grid+'</div><h2>최종 매출표 · 억원</h2><small>회사명을 누르면 해당 표로 이동합니다. 각 행에 마우스를 올리면 공시 표와 셀 번호가 표시됩니다. 미분류 잔여는 계산값입니다. 조정액은 원표의 부호를 유지합니다.</small>'+sections
html+=f'<details><summary>결과 파일 SHA-256</summary><small>기존 {display.name}<br>수정 전 {prior_file.name}<br>수정 후 {nf.name}</small></details></main></html>'
html=html.replace('</main>',"""</main><script>
function align(){
for(const grid of document.querySelectorAll('.split')){
const [a,b]=Array.from(grid.children,x=>Array.from(x.querySelectorAll('.branch')));
for(const e of [...a,...b])e.style.minHeight='';
for(let i=0;i<a.length;i++){
if(!b[i]||a[i].dataset.name!==b[i].dataset.name) break;
const h=Math.ceil(Math.max(a[i].getBoundingClientRect().height,b[i].getBoundingClientRect().height));
a[i].style.minHeight=b[i].style.minHeight=h+'px';
}
}
}
const query=document.querySelector('#query'),filter=document.querySelector('#filter'),rows=document.querySelectorAll('.list tbody tr');
function refresh(){
let n=0;
document.querySelectorAll('section').forEach((s,i)=>{
const v=filter.value;
const ok=s.dataset.name.toLowerCase().includes(query.value.trim().toLowerCase())&&(!v||(v==='차이만'?s.dataset.tag!=='동일':s.dataset.tag===v));
s.hidden=rows[i].hidden=!ok;if(ok)n++;
});
document.querySelector('#num').textContent=n+' / 33';align();
}
query.oninput=filter.onchange=refresh;document.querySelector('#reset').onclick=()=>{query.value=filter.value='';refresh()};refresh();
window.addEventListener('resize',align);document.fonts.ready.then(align);align()
</script>""")

html=html.replace('q3-33',stem)
if luna:
    html=html.replace('멀티 수정 전','사업부 우선 · Sol + Luna').replace('멀티 수정 후','사업부 우선 · Luna')
    html=html.replace('신규 에이전트','사업부 우선 Luna').replace('일괄 탐색과 선택적 재탐색을 적용한','Luna가 사업부 확보를 우선하는')
    html=html.replace('비용은 입력 $0.10, 출력 $0.50 / 100만 토큰을 일괄 적용한 추정값입니다.', '입력·출력 100만 토큰당 Luna $0.10·$0.50, Sol $2·$10 기준입니다. 캐시 가감은 제외했습니다.')
    html=html.replace('</header>','</header><p>사업부 우선 전략은 동일합니다. 이번 Luna 실행에만 꺾쇠 기간 표기 보존이 적용돼 모델 단독 비교에는 한계가 있습니다.</p>')
if sol:
    html=html.replace('GPT-6 Luna','GPT-6 Sol + Luna').replace('멀티 수정 전','멀티 · Luna').replace('멀티 수정 후','사업부 우선 · Sol + Luna')
    html=html.replace('일괄 탐색과 선택적 재탐색을 적용한','Sol이 사업부 확보를 우선하는').replace('신규 에이전트','Sol + Luna')
    html=html.replace('비용은 입력 $0.10, 출력 $0.50 / 100만 토큰을 일괄 적용한 추정값입니다.', '100만 토큰당 입력·출력 <a href="https://developers.openai.com/api/docs/models/gpt-6-sol">Sol $2·$10</a>, <a href="https://developers.openai.com/api/docs/models/gpt-6-luna">Luna $0.10·$0.50</a> 기준입니다. 캐시 가감은 제외했습니다.')
(out/(stem+'.html')).write_text(html,encoding='utf8')
with (out/(stem+'.csv')).open('w',encoding='utf-8-sig',newline='') as fp:
    w=csv.writer(fp)
    w.writerow('회사 코드 버전 접수번호 비교 결과 호출수 입력 출력 전체토큰 추정USD 시간초 검산차이원'.split())
    for a,b in pairs:
        for tag,x in [('기존 3차 포함',a),('신규',b)]:
            z=x['stats']
            w.writerow([x['company'],x['code'],tag,x['receipt'],verdict(a,b),short(x),z['calls'],z['input'],z['output'],z['total'],z['usd'],x['elapsed_s'],x['result'].get('gap')])

with (out/(stem+'-items.csv')).open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.writer(fp)
 w.writerow('회사 코드 버전 접수번호 구분 상위명 항목 금액원 표 셀'.split())
 for a,b in pairs:
  for tag,x in [('기존',a),('신규',b)]:
   pre=[x['company'],x['code'],tag,x['receipt']]
   r=x['result']
   groups={g['parent']:g for g in r['details']}
   w.writerow(pre+['전사','','전사 매출',x['total'],'',''])
   for i,p in enumerate(r['parents'],1):
    w.writerow(pre+['조정' if p['adjustment'] else '사업부' if r['level']=='SEGMENT' else '전사 품목','',p['name'],p['krw'],p['table'],p['value']])
    g=groups.get('S'+str(i))
    if g:
     for part in g['parts']:
      w.writerow(pre+['세부',p['name'],part['name'],part['krw'],part['table'],part['value']])
     if g.get('residual'):w.writerow(pre+['계산',p['name'],'미분류 잔여',g['residual'],'',''])
    elif r['level']=='SEGMENT' and not p['adjustment']:w.writerow(pre+['미확보',p['name'],'세부 미확보','','',''])
from lxml.html import fromstring
doc=fromstring(html)
assert len(doc.xpath('//section'))==33 and len(doc.xpath('//article'))==66
for article,x in zip(doc.xpath('//article'),[x for pair in pairs for x in pair],strict=True):
 assert len(article.xpath('./div[@class="branch"]'))==len(x['result']['parents'])
 for item in [*x['result']['parents'],*(p for g in x['result']['details'] for p in g['parts'])]:
  assert item['name'] in article.text_content() and fmt(item['krw']) in article.text_content()
print('verified',out,len(html))
