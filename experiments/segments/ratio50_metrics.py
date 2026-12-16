from pathlib import Path
from collections import Counter
import statistics,csv,json,html
root=Path('results/ratio50_v3')
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def stats(label,rows):
    t=[int(r['상위원']) for r in rows]
    dif=[int(r['하위합원'])-x for r,x in zip(rows,t)]
    rates=[abs(d)/x for d,x in zip(dif,t)]
    return [label,len(t),len(set(r['코드'] for r in rows)),sum(d==0 for d in dif),sum(abs(d)*100<x for d,x in zip(dif,t)),*[format(x,'.6%') for x in [statistics.mean(rates),statistics.median(rates),sum(map(abs,dif))/sum(t),max(rates)]]] if t else [label,0,0,0,0,'','','','']
def make():
    d=read(root/'detail.csv')
    assert len(read(root/'companies.csv'))==50
    a=[r for r in d if r['판정'].startswith('1%')]
    b=[r for r in d if r['하위합원']]
    assert all((abs(int(r['하위합원'])-int(r['상위원']))*100<int(r['상위원']))==(r['판정']=='1% 미만') for r in a)
    def key(r):return (r['코드'],r['번호'],r['상위항목'])
    v2=read(root.parent/'ratio50_v2/detail.csv')
    common={key(r) for r in a}&{key(r) for r in v2 if r['판정'].startswith('1%')}
    data=[stats('기준 대조 가능 전체',a),stats('외부 상위 명시·산출',[r for r in a if r['비교기준'] in ('외부 검산','외부 명시')]),stats('외부 추정',[r for r in a if r['비교기준']=='외부 추정']),stats('조정 전',[r for r in a if r['비교기준']=='조정 전']),stats('참고 · 기준 보류 등 포함',b),stats('이전 공통 항목',[r for r in v2 if key(r) in common]),stats('이번 공통 항목',[r for r in a if key(r) in common])]
    headers='집계 행수 기업수 정확일치 1%미만 평균절대오차율 중앙값 금액가중오차율 최대절대오차율'.split()
    with (root/'metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows([headers]+data)
    print(*data,sep='\n')
    print('hold',[(r['기업'],r['번호'],r['판정'],int(r['하위합원'])/int(r['상위원'])-1) for r in b if r not in a])
    print('dual',[(r['기업'],r['상위항목'],r['외부대비참고'],r['조정전대비참고']) for r in read(root/'dual.csv') if r['하위합원']])
    page=(root/'index.html').read_text(encoding='utf8')
    rows=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in r)+'</tr>' for r in [headers]+data)
    page=page.replace('</h1>','</h1><h2>비례 배분 전 오차</h2><div><table>'+rows+'</table></div><p>평균은 각 행의 절대 차이를 상위 금액으로 나눈 비율의 산술평균입니다. 금액가중은 절대 차이 합계를 상위 금액 합계로 나눕니다. 참고 행은 하위 합계를 읽은 뒤 보류된 비교까지 포함합니다. 공통 항목은 직전 실행과 이번 실행 모두 판정한 행입니다.</p>')
    (root/'report.html').write_text(page,encoding='utf8')
if __name__=='__main__':make()
