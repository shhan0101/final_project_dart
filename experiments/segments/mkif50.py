from run_added30 import *
from pair_tree import FinalRow,FinalOutput
c='088980'
url='https://www.mkif.com/assets/mkif/en/investor-centre/public-filings-and-reports/2026/ir-release-2610-3q-2026-financial-traffic-results.pdf'
vs={'이자수익':211671,'배당수익':123772,'기타수익':9,'처분손익':2}
assert sum(vs.values())==335454
payload=dict(company=U[c]['name'],source=url,scope='비연결 상장 인프라 투자펀드의 2026년 1~9월 누적 수익, 백만원',income=vs)
save(dest/(c+'_context.json'),payload)
z=batch20.luna(c,1,'JSON만. '+taxonomy+' 펀드의 투자 수익 전체를 한 가지 가장 직접적인 업종으로 분류. 투자자산 개별 산업과 혼동 금지. {"tag":1,"why":"한국어 한 문장"}',payload)
j=z['tag'];v=sum(vs.values())*1000000
r=FinalRow(parent=0,business='펀드 수익 참고',label='펀드 운용수익',won=v,ref='공식 IR 2026 YTD',tag=j,theme=names[j],method='단일 태그')
o=FinalOutput(company=U[c]['name'],reported_won=v,difference_won=0,rows=[r]).model_dump()
o.update(reasons={r.ref:z['why']},forced=0,targets=0,adjustments=[],net_difference=0,adjustment_won=0)
save(dest/(c+'_final.json'),o)
print(z)

