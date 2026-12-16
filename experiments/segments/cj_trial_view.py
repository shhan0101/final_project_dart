from html import escape
import json
def trial(folder,parents):
    src=folder/'explore'
    keys=['all','one0','one1','one2','one3']
    if not all((src/(k+'.json')).exists() for k in keys):return ''
    def get(n):return json.loads((src/(n+'.json')).read_text(encoding='utf8'))
    ds=list(map(get,keys))
    def metric(group,key):return sum(u[key] for d in group for u in d['usage'])
    def money(v):return '—' if v is None else f'{v:,}'
    def amount(rows):
        vs=[x['amount'] for x in rows if x['status']=='합산']
        return sum(vs) if vs else None
    def note(rows):
        lines=[]
        for r in rows:
            refs=' · '.join(f'{t} R{n} ({v:,})' for t,n,v in r['refs'])
            lines.append(f"<details><summary>{escape(r['name'])}　<b>{money(r['amount'])}</b>　{r['status']}</summary>{escape(r['why'])}<small>{refs}</small></details>")
        return ''.join(lines) or '<em>최종 결과 없음</em>'
    top=body=logs=''
    for label,group in [('일괄',ds[:1]),('개별',ds[1:])]:
        vals=[metric(group,k) for k in ['input_tokens','output_tokens','total_tokens']]
        count=sum(r['amount'] is not None for d in group for r in d['items'])
        top+=f'<tr><th>{label}</th><td>{sum(len(d["usage"]) for d in group)}</td>'+''.join(f'<td>{v:,}</td>' for v in vals)+f'<td>{count}</td></tr>'
    for i,p in enumerate(parents):
        net=p['순매출']
        body+=f'<tr><th>{escape(p["사업부"])}<small>총매출 {money(p["총매출"])}<br>순매출 {money(net)}</small></th>'
        for d in (ds[0],ds[i+1]):
            items=[x for x in d['items'] if x['parent']==i]
            v=amount(items)
            gap=f'순매출 대비 {v-net:+,}' if v is not None else '비교 불가'
            body+=f'<td><b>{money(v)}</b>　<em>{gap}</em>{note(items)}</td>'
        body+='</tr>'
    for k,d in zip(keys,ds):
        title='전체 일괄' if k=='all' else parents[int(k[-1])]['사업부']
        logs+=f'<details><summary>{title} · 요청과 도구 응답</summary>'
        for i,r in enumerate(d['log']):
            logs+=f'<h4>탐색 {i+1}차</h4><pre>'+escape(get(k+'_'+str(i))['text'])+'</pre>'
            logs+=''.join('<pre>'+escape(v)+'</pre>' for v in r['responses'])
        logs+='</details>'
    guide=get('map')
    return f'''<main id="trial" hidden style="overflow:auto">
    <style>#trial td{{text-align:left;vertical-align:top;font-size:14px}}#trial summary{{cursor:pointer;padding:6px 0}}#trial details{{border-top:1px solid #d7e4ed;margin:6px 0}}#trial th{{text-align:left;padding-left:12px}}#trial td:last-child{{color:inherit;background:#f2f8ff}}</style>
    <h2>Luna 탐색 비교　·　CJ 4개 사업부</h2>
    <section>2026년 1~9월 누적　·　백만원　·　방식별 탐색 2회 + 제출 1회　·　회사명을 누르면 판단 이유와 표 번호가 열립니다.</section>
    <table><thead><tr><th>실행 단위</th><th>API 호출</th><th>입력 토큰</th><th>출력 토큰</th><th>총 토큰</th><th>금액 확인 행</th></tr></thead>{top}</table>
    <h3>모델이 합산 대상으로 선택한 금액</h3>
    <section>표에서 확인한 금액 행에는 참고도 포함됩니다. 소계에는 합산 표시만 반영했습니다. 같은 행에 숫자가 있는지 확인했으며 귀속·연결 범위는 미확정입니다.</section>
    <table><thead><tr><th>사업부 기준액</th><th>4개 일괄</th><th>사업부별 개별</th></tr></thead>{body}</table>
    <h3>해석할 때 주의할 점</h3>
    <p>식품은 두 방식 모두 SCHWAN’S를 더해 중복 가능성이 있습니다. 물류 일괄 결과는 대한통운 건설을 포함하고 미국 법인도 별도 합산했습니다. 개별 생명공학은 2차 탐색 때 소재 매출을 제시했지만 최종 답이 비어 있습니다. 이 실행의 결과를 정답으로 사용하지 마세요.</p>
    <h3>탐색 기록</h3><details><summary>전체 목차와 추천 표</summary><pre>{escape(chr(10).join(guide['toc']+guide['suggest']))}</pre></details>{logs}</main>'''
