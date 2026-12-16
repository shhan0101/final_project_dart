"""Supplementary amount-only scoring. No changes to reference rows or extractions."""
from hk100_source import out,csv
from collections import Counter,defaultdict
from html import escape
def read(name):
    with (out/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def near(a,b):return abs(a-b)*1000<=abs(b)
def show(v):return f'{v:,}' if isinstance(v,int) else escape(str(v or '—'))
lookup=defaultdict(list)
for r in read('comparison.csv'):lookup[r['코드']].append(r)
data=[];pairs=[];cards=[];stats=Counter()
for r in read('summary.csv'):
    c=r['코드'];n=r['기업'];rows=lookup[c];detail=[]
    score=r['사업부평가'];matched=None
    if r['평가대상']=='예':
        h=sorted((int(x['한경누적']),x['한경명칭']) for x in rows if x['한경명칭'])
        d=sorted((int(x['추출합계']),x['추출명칭']) for x in rows if x['추출명칭'])
        assert len(h)==int(r['한경행수']) and len(d)==int(r['추출고유명칭수'])
        links=[[j for j,(v,_) in enumerate(d) if near(v,t)] for t,_ in h]
        # One-to-one maximum matching; ambiguous equal amounts are not proof of identity.
        dest={}
        def pair(i,seen):
            for j in links[i]:
                if j in seen:continue
                seen.add(j)
                if j not in dest or pair(dest[j],seen):
                    dest[j]=i;return True
            return False
        for i in range(len(h)):pair(i,set())
        src={i:j for j,i in dest.items()}
        matched=len(src)
        all_ok=matched==len(h)==len(d)
        assert all_ok==(r['금액목록일치']=='예')
        if all_ok:score='명칭·금액 일치' if r['사업부평가']=='전 행 일치' else '금액 일치 · 명칭 차이'
        elif r['전사평가']!='일치':score='전사 금액 차이'
        elif len(h)!=len(d):score='총액 일치 · 행 수 차이'
        else:score='총액 일치 · 배분 차이'
        for i,j in [(i,src.get(i)) for i in range(len(h))]+[(None,j) for j in range(len(d)) if j not in dest]:
            hv,hn=h[i] if i!=None else (None,None)
            dv,dn=d[j] if j!=None else (None,None)
            status='한경만' if j==None else '추출만' if i==None else '복수 후보' if len(links[i])>1 or sum(j in l for l in links)>1 else '금액 대응'
            detail.append(dict(한경명칭=hn,한경금액=hv,추출명칭=dn,추출금액=dv,차이=dv-hv if i!=None and j!=None else None,금액판정=status))
        pairs.extend(dict(기업=n,코드=c,**x) for x in detail)
    stats[score]+=1
    data.append(dict(기업=n,코드=c,판정=score,전사=r['전사평가'],한경행수=r['한경행수'],추출고유명칭수=r['추출고유명칭수'],명칭금액일치=r['명칭금액일치'],금액대응행수=matched,한경전사=r['한경전사'],추출합계=r['추출합계']))
    body=''
    if detail:
        body='<table><tr>'+''.join('<th>'+k+'</th>' for k in detail[0])+'</tr>'+''.join('<tr>'+''.join('<td>'+show(v)+'</td>' for v in row.values())+'</tr>' for row in detail)+'</table>'
    cards.append(f"""<details data-flag="{score}" data-name="{show(n)} {c}"><summary><b>{show(n)}</b>　{score}　|　한경 {r['한경행수']}행 · 추출 {r['추출고유명칭수']}개 명칭</summary><p>전사 매출 {r['전사평가']}　·　한경 {show(int(r['한경전사']) if r['한경전사'] else None)}원　·　추출 {show(int(r['추출합계']) if r['추출합계'] else None)}원</p><div>{body}</div></details>""")
save('amount_summary.csv',data);save('amount_pairs.csv',pairs)
print(stats,Counter(r['금액판정'] for r in pairs))
opts=''.join(f'<option value="{k}">{k} ({v})</option>' for k,v in stats.items())
(out/'amounts.html').write_text("""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>한경 금액 기준 재평가</title><style>body{max-width:1160px;margin:36px auto;padding:10px;font:16px/1.6 Malgun Gothic,sans-serif;color:#183852;background:#f0f5f9}nav,details,input,select{background:white;border:1px solid #dae3ea;padding:14px;border-radius:10px;margin:8px 0}nav{position:sticky;top:0}summary{cursor:pointer}b{font-size:20px}table{width:100%;white-space:nowrap}td,th{padding:8px;text-align:right;border-bottom:1px solid #ddd}td:nth-child(odd){text-align:left}div{overflow:auto}a{color:#006951}</style><h1>한경에이셀 · 금액 기준 재평가</h1>
<p>2026년 1~9월 사업부 비교가 가능한 74개사에서 전사 총액 일치 66개사, 모든 항목 금액 일치 26개사, 명칭까지 일치 11개사입니다.</p>
<p>기존 100개사 결과를 유지했습니다. 한경 상위 항목과 조정 행을 추출 명칭별 합계에 한 번씩 대응시킵니다. 0.1% 이내 금액만 연결하며 금액 대응은 같은 사업이라는 보증이 아닙니다. 명칭과 사업 범위는 원표에서 확인해야 합니다.</p><nav><input id="q" placeholder="기업 검색"> <select id="s"><option value="">전체 100개사</option>"""+opts+"""</select>　<a href="index.html">명칭 기준 비교</a>　<a href="amount_pairs.csv">금액 대응 CSV</a></nav>"""+''.join(cards)+"""<script>document.oninput=()=>{const s=document.querySelector('#s').value,q=document.querySelector('#q').value.toLowerCase();for(let d of document.querySelectorAll('details'))d.hidden=!!s&&d.dataset.flag!==s||!d.dataset.name.toLowerCase().includes(q)}</script></html>""",encoding='utf8')

