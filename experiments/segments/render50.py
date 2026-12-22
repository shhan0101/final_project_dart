"""Join read-only verdicts to sealed rows. Never infer tags from alignment."""
import json,csv,sys,base64
from pathlib import Path
from theme_ledger import read_frozen


def render(snapshot):
    snapshot=Path(snapshot)
    frozen=read_frozen(snapshot)
    p=snapshot/'evaluation'
    verdicts=json.loads((p/'business_compare.json').read_bytes())
    data=[]
    with (p/'theme_matches.csv').open('w',encoding='utf-8-sig',newline='') as f, (p/'summary.csv').open('w',encoding='utf-8-sig',newline='') as summary:
        w=csv.writer(f)
        w.writerow('기업 코드 사업부 세부항목 분류금액원 대표테마 서브테마_비집계 판정 근거 판단이유 공시 모호한이유 서브검토 서브근거 세부분리 탐색결과 매출기준 부문조정반영원'.split())
        sw=csv.writer(summary)
        sw.writerow('표본 기업 코드 전사판정 공시합계원 한경합계원 절대오차율퍼센트 테마행수 강제기타행수 대표서브행수 대표합산원 별도조정원 조정후원 공시내부차액원'.split())
        for record,verdict in zip(frozen['companies'],verdicts,strict=True):
            if verdict['c']!=record['c'] or verdict.keys() & record.keys()!={'c'}:
                raise ValueError('평가 결과에 원본 변경 필드 포함')
            if [l for l,_,_ in verdict['pairs'] if l]!=record['l']:
                raise ValueError('평가표의 공시 행 변경')
            d=dict(record,**verdict)
            d['note']=record['note']+' '+verdict['remark']
            rr=[]
            for parent,parts in record['themes'].items():
                for r in parts:
                    rr.append(r)
                    w.writerow([d['name'],d['c'],parent,r['label'],r['v'],r['t'],' | '.join(r['sub']),r['m'],r['ref'],r['why'],d['url'],r.get('reason',''),
                                (r.get('review') or {}).get('why',''),
                                ' / '.join(i['source']+' '+i['quote'] for i in (r.get('review') or {}).get('links',[])),
                                r.get('split',False),r.get('split_reason',''),r.get('basis'),r.get('adjusted_won')])
            d['forced']=sum(r['m']=='강제 기타' for r in rr)
            a=record['audit'] or {}
            sw.writerow([d['cohort'],d['name'],d['c'],d['flag'],d['a'],d['b'],d['rate'],len(rr),d['forced'],sum(bool(r['sub']) for r in rr),
                         a.get('assigned'),a.get('adjustment'),a.get('net'),a.get('company',{}).get('gap')])
            data.append(d)
    page=Path('compare50.html').read_text(encoding='utf-8-sig')
    for token,file in [('__CSV__','business_compare.csv'),('__THEMEFILE__','theme_matches.csv')]:
        page=page.replace(token,base64.b64encode((p/file).read_bytes()).decode())
    js=json.dumps(data,ensure_ascii=False)
    page=page.replace('__MODE__','개발 표본 · 기존 응답 재검산' if frozen['config']['replay'] else '개발 표본 · 신규 4단계 판정' if frozen['config'].get('development') else '공시 추출').replace('__COUNT__',str(len(data)))
    page=page.replace('__DATA__',js.replace('<',r'\u003c'))
    (p/'data.json').write_text(js,encoding='utf8')
    (p/'report.html').write_text(page,encoding='utf8')
    return p/'report.html'


if __name__=='__main__':
    print(render(sys.argv[1]))
