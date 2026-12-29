"""Read pinned outputs only after both experimental runs finish."""
from collections import Counter
from hashlib import sha256
from html import escape
from pathlib import Path
import json
import re
import sys

from pipeline_paths import PIPELINE33, DART_XML, PROJECT_ROOT

NAMES={'baseline':'기존 파이프라인','supervisor_v2':'멀티 · 문자열 검증','supervisor_v3':'멀티 · 에이전트 귀속','supervisor_v4':'멀티 · 귀속 및 부분 채택 보완'}
RATE=(0.10,0.50)


def read(p):
    data=p.read_bytes()
    if not p.stem.endswith(sha256(data).hexdigest()):
        raise ValueError(p.name)
    return json.loads(data)


def one(d,pattern):
    p,=d.glob(pattern)
    return p


def usage(calls):
    u=[c['usage'] for c in calls]
    inp,out,tot=[sum(c[k] for c in u) for k in ('input_tokens','output_tokens','total_tokens')]
    if inp+out!=tot:
        raise ValueError('token mismatch')
    cached=sum(c['input_tokens_details']['cached_tokens'] for c in u)
    return dict(calls=len(u),input=inp,output=out,total=tot,cached=cached,
                usd=round((inp*RATE[0]+out*RATE[1])/1e6,8))


def describe(d,x,baseline):
    result=x if baseline else x['result']
    if baseline:
        calls=x['first_calls']+x['calls']
        for c in x['first_calls']:
            assert read(one(d,c['key']+'-*.json'))['usage']==c['usage']
    else:
        calls=x['calls']
    for c in x['calls']:
        folder=d/'calls' if baseline else d/'calls'/x['code']
        assert read(folder/c['file'])['usage']==c['usage']
    products=[]
    breakdown=[]
    if baseline and x.get('product_checked'):
        products=[(n,v,x['final_table']+':'+ref) for n,v,ref,*_ in x['projection'][0]]
    elif result['level']=='SEGMENT':
        if baseline:
            data=read(one(d/'composition'/x['code'],'frozen-*.json'))
            assert data['filing_sha']==x['filing_sha'] and data['estimate_usd']==0
            for g in data['composition']['groups']:
                for p in g['parts']:
                    if p['amount'] is not None:
                        breakdown.append((g['name'],p['label'],p['amount'],p['ref']))
        else:
            for g in result['details']:
                parent=result['parents'][int(g['parent'][1:])-1]['name']
                breakdown.extend((parent,p['name'],p['krw'],p['table']+':'+p['value']) for p in g['parts'])
    else:
        merged={}
        for p in result['parents']:
            item=merged.setdefault(p['name'],[0,[]])
            item[0]+=p['krw']
            item[1].append(p['value'])
        products=[(k,v,','.join(keys)) for k,(v,keys) in merged.items()]
    parents=[(p['name'],p['krw'],p['table']+':'+p['value']) for p in result['parents']] if result['level']=='SEGMENT' else []
    gap=sum(v for _,v,_ in products+parents)-x['total'] if products or parents else None
    assert gap==result.get('product_gap',result.get('gap'))
    return dict(level=result['level'],parents=parents,products=products,details=breakdown,gap=gap,
                usage=usage(calls),history=x.get('history',[]),decision=x.get('plan',{}),
                evidence=[dict(parent=g['parent'],reason=g['reason'],link=g['link_evidence'],residual=g['residual'])
                          for g in result.get('details',[]) if g.get('link_evidence')],
                failure=x.get('failure'),errors=result.get('errors',[])),calls


def collect(run):
    arms=['baseline']
    if (PIPELINE33/(run+'_supervisor_v2')).exists():
        arms.append('supervisor_v2')
    if (PIPELINE33/(run+'_supervisor_v3')).exists():
        arms.append('supervisor_v3')
    arms.append('supervisor_v4')
    ds=[PIPELINE33/(run+'_'+a) for a in arms]
    paths=[one(ds[0],'config-*/frozen-*.json')]+[one(d,'frozen-*.json') for d in ds[1:]]
    batches=[read(p) for p in paths]
    settings=[read(p.parent.parent/b['settings'] if i==0 else p.parent/b['settings'])
              for i,(p,b) in enumerate(zip(paths,batches))]
    cfg=[settings[0]['cohort'],*settings[1:]]
    assert len({(v['period'],v['model'],v['input_file']) for v in cfg})==1
    packets=read(PIPELINE33/(run+'_inputs')/cfg[0]['input_file'])
    all_calls=[[] for _ in ds]
    companies=[]
    for p,*xs in zip(packets,*(b['results'] for b in batches),strict=True):
        r=p['revenue']
        assert all(all(x[k]==r[k] for k in ('code','company','total','receipt','filing_sha','scope','currency')) for x in xs)
        assert sha256((DART_XML/r['code']/(r['receipt']+'.xml')).read_bytes()).hexdigest()==r['filing_sha']
        results=[]
        for i,x in enumerate(xs):
            detail,calls=describe(ds[i],x,i==0)
            results.append(detail)
            all_calls[i].extend(calls)
        companies.append(dict(company=r['company'],code=r['code'],total=r['total'],
            scope=r['scope'],receipt=r['receipt'],source=r['total_source'],results=results))
    for i,d in enumerate(ds):
        assert len(all_calls[i])==len(list((d/'calls').rglob('*.json')))+(sum(len(x['first_calls']) for x in batches[0]['results']) if i==0 else 0)
    return dict(companies=companies,model=cfg[0]['model'],period=cfg[0]['period'],rates=RATE,arms=arms,
                source=[str(p.relative_to(PIPELINE33)) for p in paths],totals=[usage(c) for c in all_calls])

def render(data):
    e=escape
    totals=data['totals']
    prior=data['arms'].index('supervisor_v2') if 'supervisor_v2' in data['arms'] else 0
    diff=lambda k: (totals[-1][k]/totals[prior][k]-1)*100
    page="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>매출 추출 비교 · 2026 반기</title>
    <style>
    *{box-sizing:border-box}body{background:#f1f5f8;color:#162d44;font:15px/1.6 system-ui;word-break:keep-all;margin:0}
    main{max-width:1120px;margin:auto;padding:32px 3%}header{background:#112e47;color:white;padding:3%;border-radius:16px}
    h1,h2,h3,p{margin:.35em 0}header small{color:#84ead3;letter-spacing:.1em}section{margin:18px 0;padding:2.5%;background:white;border-radius:15px}
    .scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
    th,td{text-align:right;padding:9px 11px;border-bottom:1px solid #e3e8ec}th{color:#53687c;font-size:13px}td:first-child,th:first-child{text-align:left}
    .grid{display:grid;gap:16px;grid-template-columns:1fr 1fr}.panel{border:1px solid #e2ebf2;border-radius:12px;padding:14px;min-width:0}
    .bar{display:inline-block;height:8px;background:#5079a9;margin-right:10px;border-radius:4px}.new{background:#109586}
    nav{display:flex;flex-wrap:wrap;gap:14px;margin:12px 0}a,b{color:#006d65;text-decoration:none}details{margin:12px 0}summary{cursor:pointer;color:#075c75}
    small,footer{color:#516678;overflow-wrap:anywhere}li{margin-bottom:8px}footer{font-size:12px}
    @media(max-width:760px){.grid{grid-template-columns:1fr}h1{font-size:24px}body{font-size:14px}.bar{display:none}}
    </style><main id="top"><header><small>DART　 /　 2026.01–06　 /　 GPT-6 LUNA</small>
    <h1>매출 추출 비교 · 5개사</h1>"""
    page+=f'<p>변경 전 대비 토큰 {diff("total"):+.1f}% · 추정 비용 {diff("usd"):+.1f}%</p></header>'
    names=[NAMES[k] for k in data['arms']]
    def table(head,rows):
        return ('<div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in head)+'</tr></thead><tbody>'+
                ''.join('<tr>'+''.join('<td>'+x+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>')
    page+='<section><h2>실행별 사용량</h2>'
    page+=table(['방식','호출','입력','캐시 입력¹','출력','총 토큰','추정 비용'],
                [[name,*[f'{t[k]:,}' for k in ('calls','input','cached','output','total')],f'${t["usd"]:.5f}']
                 for name,t in zip(names,totals)])
    page+='<small>¹ 캐시 입력은 입력 토큰에 포함. 프로젝트 추정 단가 100만 토큰당 입력 $0.10, 출력 $0.50 적용. 할인, 세금, 테마 매칭 제외. 실제 청구액과 다를 수 있습니다.</small>'
    if prior:
        page+='<p>아래 상세 비교는 같은 5개사에서 문자열 검증을 적용한 직전 멀티에이전트와, 귀속을 에이전트가 판단하는 새 실행입니다. 각 방식은 1회 실행했습니다.</p>'
    page+='</section>'
    page+='<section><h2>기업별 비교</h2>'
    peak=max(x['usage']['total'] for v in data['companies'] for x in v['results'])
    def token(u,new):
        cls='bar new' if new else 'bar'
        return f'<span class="{cls}" style="width:{u["total"]*125/peak:.0f}px"></span>{u["total"]:,}'
    rows=[]
    for v in data['companies']:
        x,y=v['results'][prior],v['results'][-1]
        rows.append([f'<a href="#s{v["code"]}">{e(v["company"])}</a>',token(x['usage'],False),token(y['usage'],True),
                     f'${x["usage"]["usd"]:.5f}',f'${y["usage"]["usd"]:.5f}',
                     f'{len(x["products"]+x["details"])} → {len(y["products"]+y["details"])}'])
    page+=table(['기업','변경 전 토큰','변경 후 토큰','변경 전 비용','변경 후 비용','품목 수'],rows)
    page+='<small>품목 수는 제품표 항목 또는 채택된 사업부 하위 항목 수입니다. 상위 사업부 유지와 미분류 잔여는 제외합니다. 정답률을 의미하지 않습니다.</small></section>'
    for v in data['companies']:
        page+=f'<section id="s{v["code"]}"><a href="#top">목록 ↑</a><h2>{e(v["company"])} · {v["scope"]} {v["total"]:,}원</h2>'
        page+=f'<small>DART {v["receipt"]}　·　{v["source"]["table"]} {v["source"]["cell"]}　·　금액 단위 원</small><div class="grid">'
        for index in (prior,-1):
            x=v['results'][index]
            page+=f'<div class="panel"><h3>{names[index]} · {x["level"]}</h3>'
            if x['gap'] is not None:
                page+=f'<p>공시 원표 합계 − 전사 매출　<b>{x["gap"]:+,}원</b></p>'
            for title,ls in [('상위 매출과 조정',x['parents']),('제품',x['products']),
                             ('세부 매출',[(p+' / '+n,a,k) for p,n,a,k in x['details']])]:
                if ls:
                    page+=table([title,'매출액'],[[e(n)+'<br><small>'+e(k)+'</small>',f'{amt:,}'] for n,amt,k in ls])
            if x['parents'] and not x['details']:
                page+='<p>세부 품목 미채택 · 상위 매출 유지</p>'
            page+='</div>'
        page+='</div>'
        x=v['results'][-1]
        for ev in x['evidence']:
            link=ev['link']
            page+='<p><b>'+e(ev['parent']+' · '+link['table']+' '+link['cell'])+'</b> '+'모델 판단 · '+e(ev['reason'])+f' · 미분류 잔여 {ev["residual"]:,}원<br><small>원문 행 · '+e(' | '.join(link['cells'].values()))+'</small></p>'
        if 'supervisor_v3' in data['arms']:
            initial=v['results'][data['arms'].index('supervisor_v3')]
            page+='<details><summary>귀속 변경 직후 첫 실행 결과</summary><p>'+e(initial['decision'].get('reason',''))+'</p>'
            for h in initial['history']:
                page+='<small>'+e(str(h['tables'])+' · '+h['search'])+'</small><br>'
            page+='</details>'
        page+='<details><summary>수정 후 탐색 기록과 검산 결과</summary><ol>'
        for h in x['history']:
            page+='<li>'+e(h['task'])+'<br><b>'+e(', '.join(h['tables']))+'</b> '+e(h['search'])+'<br><small>'+e(str(h['checks']))+'</small></li>'
        page+='</ol>최종 판단 · '+e(x['decision'].get('reason',''))+'</details></section>'
    page+='<footer>두 방식의 동일한 원표 기준으로 대조합니다. 기존 3차의 외부매출 변환과 테마 비중은 비교 대상에서 제외했습니다.<br>'+ '<br>'.join(map(e,data['source']))+'</footer></main></html>'
    return page


if __name__=='__main__':
    run=sys.argv[1]
    if not re.fullmatch('[a-zA-Z0-9_-]+',run):
        raise ValueError('invalid run')
    data=collect(run)
    out=PROJECT_ROOT/'outputs'/'period10_1225'
    out.mkdir(parents=True,exist_ok=True)
    run+='-agent'
    raw=json.dumps(data,ensure_ascii=False,indent=2).encode()
    (out/(run+'-'+sha256(raw).hexdigest()+'.json')).write_bytes(raw)
    (out/(run+'.html')).write_text(render(data),encoding='utf8')
    print(data['totals'])
    for v in data['companies']:
        print(v['company'],[(x['level'],x['usage']['total'],x['usage']['usd'],len(x['products']),len(x['details']),x['gap']) for x in v['results']])
