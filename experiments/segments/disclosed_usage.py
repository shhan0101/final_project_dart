"""Account for unique requests from a fresh 33-company run, in integer nanodollars."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv, json, sys


def usage(u):
    detail=u['input_tokens_details']
    w=detail['cache_write_tokens']
    c=detail['cached_tokens']
    n=u['input_tokens']-w-c
    o=u['output_tokens']
    assert min(n,c,w,o)>=0 and n+c+w+o==u['total_tokens']
    large=u['input_tokens']>272000
    cost=(100*n+10*c+125*w)*(2 if large else 1)+o*(750 if large else 500)
    return Counter(requests=1,normal=n,cached=c,write=w,output=o,cost=cost)


def ledger(dest):
    from detail_pilot import denominator,other_amount,residual,combined_other
    def read(path):
        raw=path.read_bytes()
        assert sha256(raw).hexdigest()==path.stem.split('-')[-1]
        return json.loads(raw)
    config,=dest.glob('config-*.json')
    cfg=read(config)
    assert cfg['cohort']['model']=='gpt-6-luna' and cfg['cohort']['fresh33']
    final,=config.with_suffix('').glob('frozen-*.json')
    results=read(final)['results']
    assert len(results)==33
    fields=['requests','normal','cached','write','output']
    headers=['호출 수','일반 입력','캐시 읽기','캐시 쓰기','출력','표준 요금 추정 USD']
    def values(t):
        return [t[k] for k in fields]+[f"{t['cost']/1e9:.9f}"]
    calls=[['종목코드','기업','단계','작업','요청 식별자']+headers]
    companies=[['종목코드','기업','진입','최종 분류','1차 호출','2차 호출','3차 호출']+headers]
    audit=[['종목코드','기업','사업부','사업부 원액','최초 상태','최초 공시 세부합','최초 기타',
            '재탐색 상태','재탐색 공시 세부합','재탐색 기타','최종 상태','통합표 반영','최종 공시 기타','근거','검토 사유',
            '최초 기타 합산 비율','최종 공시 세부합','검산 차이 (원액−세부합)','계산 기타 (출력 전용)','최종 기타 합산 비율']]
    seen=set()
    stages=[Counter(),Counter(),Counter()]
    for x in results:
        for p in x['parents']:
            if p['adjustment'] or p['krw']<=0 or any(v['parent']==p for v in x['details']):
                continue
            reason=next((msg for role,_,msg in x['errors'] if role=='detail '+p['name']),'세부 결과 없음')
            audit.append([x['code'],x['company'],p['name'],p['krw'],'응답 미완료','','','미실행','','',
                          '검산 불가','사업부 원액','',p['table']+' '+p['value'],reason,'','','',0,''])
        for detail in x['details']:
            parent=detail['parent']
            attempts=detail['attempts']
            def summary(attempt):
                rows=attempt['children']
                return [attempt['status'],sum(c['krw'] for c in rows) if rows else '',
                        other_amount(attempt) if rows else '']
            partial=detail['status']=='부분'
            accepted=detail['status'] in ('일치','부분')
            audit.append([x['code'],x['company'],parent['name'],parent['krw'],*summary(attempts[0]),
                          *(summary(attempts[1]) if len(attempts)>1 else
                            ['재탐색 응답 미완료' if detail.get('retry_error') else '미실행','','']),
                          detail['status'],'공시 세부 + 계산 기타' if partial else '공시 세부' if accepted else '사업부 원액',
                          other_amount(detail) if accepted else '',
                          ', '.join(c['table']+' '+c['value'] for c in detail['children']) if accepted else parent['table']+' '+parent['value'],
                          ' / '.join(a.get('error') or a.get('reason','') for a in attempts),
                          f"{combined_other(attempts[0])/denominator(attempts[0]):.4%}",
                          sum(c['krw'] for c in detail['children']) if accepted else '',detail.get('gap',''),
                          residual(detail) if partial else 0,f"{combined_other(detail)/denominator(detail):.4%}"])
        per=[Counter(),Counter(),Counter()]
        third=[dict(file=f.name,role='composition',usage=read(f)['usage'])
               for f in (dest/'composition'/x['code']).glob('decision-*.json')]
        for i,records in enumerate([x['first_calls'],x['calls'],third]):
            for r in records:
                key=r['file'] if i else r['key']
                if key in seen:
                    continue
                seen.add(key)
                totals=usage(r['usage'])
                per[i].update(totals)
                stages[i].update(totals)
                calls.append([x['code'],x['company'],i+1,r['role'] if i else r['stage'],key]+values(totals))
        companies.append([x['code'],x['company'],x['route'],x['level'],per[0]['requests'],
                          per[1]['requests'],per[2]['requests']]+values(sum(per,Counter())))
    assert len(list((dest/'calls').glob('*.json')))==stages[1]['requests']
    assert len(list(dest.glob('?'*64+'-*.json')))==stages[0]['requests']
    assert len(list(dest.glob('composition/*/decision-*.json')))==stages[2]['requests']
    total=sum(stages,Counter())
    companies.append(['','합계','','',*[s['requests'] for s in stages]]+values(total))
    for name,rows in [('calls',calls),('companies',companies),('segments',audit)]:
        with (dest/f'usage_{name}.csv').open('w',encoding='utf-8-sig',newline='') as file:
            csv.writer(file).writerows([("'"+v if isinstance(v,str) and v.lstrip().startswith(('=', '+', '-', '@')) else v)
                                      for v in row] for row in rows)
    info=dict(model='gpt-6-luna',pricing='https://developers.openai.com/api/docs/models/gpt-6-luna',
              standard_usd_per_million=dict(normal=.10,cached=.01,write=.125,output=.50),
              estimate_usd=total['cost']/1e9,stage1_usd=stages[0]['cost']/1e9,stage2_usd=stages[1]['cost']/1e9,
              basis='Standard, not billed amounts. Over 272k input: 2x input, 1.5x output.',
              input_tokens=total['normal']+total['cached']+total['write'],output_tokens=total['output'],
              stage3_usd=stages[2]['cost']/1e9,stage_calls=[s['requests'] for s in stages],
              calls=total['requests'],source=final.name)
    (dest/'usage.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    print(info)


if __name__=='__main__':
    ledger(Path(sys.argv[1]))
