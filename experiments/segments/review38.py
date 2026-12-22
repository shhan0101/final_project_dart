"""Evaluation-only extension for the five fresh filings and the original 33."""
def extend(tpl,data):
    assert len(data)==38 and sum(x['new'] for x in data)==5
    tpl=tpl.replace('33개사','38개사').replace(' / 33',' / 38').replace('review33.csv','review38.csv')
    tpl=tpl.replace('all33-2c4817e7e7b7-v1','all38-48dc532687cb-v1')
    start=tpl.index('const filters=')
    end=tpl.index('filters.forEach',start)
    tpl=tpl[:start]+"""const filters=[['전체',x=>true],['신규 대기업',x=>x.new],['기존 표본',x=>!x.new],['추가 탐색 전체',x=>x.calls>0],['표 재선택',x=>x.trace.length],['사업부 탐색',x=>x.details.length],['그대로 사용',x=>!x.calls],['하위 매출 확보',x=>x.found],['하위 매출 미확보',x=>x.details.length&&!x.found],['한경 상세 행 있음',x=>x.has],['한경 상세 행 없음',x=>!x.has]];
filters.forEach(f=>f[0]+=' '+all.filter(f[1]).length);
""" +tpl[end:]
    tpl=tpl.replace('그대로 사용 17　·　사업부 탐색 14','그대로 사용 18　·　사업부 탐색 18')
    tpl=tpl.replace("x.company+' · '+x.code","(x.new?'신규  ':'')+x.company+' · '+x.code")
    tpl=tpl.replace("x.company+' · '+x.tid","(x.new?'신규 · ':'')+x.company+' · '+x.tid")
    tpl=tpl.replace("let route=['1차 '","let route=['후보 '+x.num+'개','1차 '")
    tpl=tpl.replace("분류 후 '+x.calls+'회 호출","분류 후 '+x.calls+'회 · 총 '+x.usage.calls+'회 · 입력 '+num(x.usage.inputs)+' / 출력 '+num(x.usage.outputs)+' 토큰 · $'+x.usage.usd.toFixed(5)+'")
    tpl=tpl.replace('<th>검토</th>','<th>호출</th><th>비용 USD</th><th>검토</th>').replace("grades[x.code]||'—'","x.usage.calls,x.usage.usd.toFixed(5),grades[x.code]||'—'")
    tpl=tpl.replace('const notes=[];',"""const notes=[];
 if(x.has&&!x.ref.slice(2).some(r=>r[5]!=null))notes.push('한경에 상세 항목명이 있으나 세 분기 모두 채워진 행이 없습니다.');
 if(x.diff!=null&&Math.abs(x.diff)>x.ref[0][5]*.01)notes.push('전사 차이 1% 초과 · 한경 분기 합산과 공시 누적의 기간별 재작성 여부 확인 필요');
 """)
    tpl=tpl.replace('사업부별 탐색 기록 · 후보 수와 모델 판단','사업부별 탐색 기록 · 전달 표, 선택한 셀, 보류 사유')
    tpl=tpl.replace("esc(d.reason||'후보 없음')","esc(d.reason||'후보 없음')+evidence(d)")
    tpl=tpl.replace('function gradeView()',"""function evidence(d){
  const reason={'generic sales type only':'회계상 일반 매출유형만 존재','ambiguous or absent label':'라벨과 원문 셀을 한 곳으로 연결할 수 없음','invalid child':'부모 반복, 음수 또는 소계','unseen cell':'입력에서 셀을 확인할 수 없음'};
  return '<br><small>검산 결과 '+esc(d.status)+' · '+(d.proposed?'모델 제안 T'+d.proposed+' '+esc((d.requested||[]).map(a=>a.label+' → '+a.value).join(', ')):'선택 없음')+'</small>'+
  (d.error?'<br><b class=no>'+esc(reason[d.error]||d.error)+'</b>':'')+
  '<details><summary>전달한 후보표 '+d.sent.length+'개</summary>'+ (d.candidates||[]).map(c=>'<p>T'+c.id+' · '+esc(c.context)+' · '+esc(c.unit)+'</p>').join('')+'</details>'
}
function gradeView()""")
    tpl=tpl.replace('검토 0 / 33','검토 0 / 38')
    tpl=tpl.replace('<div id=raws>',"""<details><summary>에이전트 구조와 검산 기준</summary>
<p>① Python이 1~9월 누적 전사매출을 확정하고 매출 합계 또는 금액이 일치하는 공시 표를 검색합니다. 중복을 제거한 후 표마다 번호를 부여합니다.</p>
<p>② 1차 선택 → 확인 → 필요시 재선택 최대 2회 → 한도 도달 시 전체 후보에서 강제 선택. 선택 모델은 금액을 가린 표에서 번호만 반환합니다.</p>
<p>③ 분류 1회 → PRODUCT / SEGMENT_PRODUCT는 유지, OTHER는 기존 표 포함 재선택과 재분류 최대 2회, SEGMENT는 사업부 매출 셀을 지정합니다.</p>
<p>④ Python이 사업부명과 금액, 제품·서비스 단서를 검색해 사업부당 최대 12개 후보를 제공합니다. 모델이 한 표의 세부 셀을 지정하고 Python이 원문 금액과 중복, 합계를 검사합니다. 조정액은 별도 보존합니다.</p>
<p>⑤ 한경은 결과 해시 고정 후 평가에만 사용합니다. 비용은 표준 API 추정치입니다. 전체 호출에는 1차 선택과 확인, 분류가 포함됩니다. 테마 매칭은 제외했습니다.</p></details><div id=raws>""")
    return tpl
