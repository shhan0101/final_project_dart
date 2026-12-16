"""Read-only benchmark verification and paired comparison."""
from repeat50 import BASE,RUN,tree,ff,estimate
from build import won
from openpyxl import load_workbook
from contextlib import closing
from collections import Counter
import sqlite3,json

def loadset(folder):
    return {x['code']:x for x in tree.load(folder/'filing_first/filings.json')}

def check(x,refs,folder):
    text=tree.load(folder/(x['code']+'.input.json'))['text']
    tags=ff.compare(x,refs,text)
    passed=not any(k.startswith('EPIC_') for k in tags)
    money=bool(refs) and len(x['roots'])==len(refs) and all(ff.close(v,w) for v,w in zip(sorted(v for _,v in refs),sorted(r['krw'] for r in x['roots'])))
    return dict(passed=passed,balanced=x['dart_check']=='BALANCED',money=money,tags=tags)

def read_refs(db,code):
    filename,h=db.execute('select source_file,sha256 from epic_company where code=?',(code,)).fetchone()
    path=tree.ROOT/filename
    assert tree.sha(path.read_bytes())==h
    with closing(load_workbook(path,read_only=True,data_only=True)) as wb:
        assert wb['Cover']['D9'].value=='A'+code
        q=list(wb['FS-Q'].values)
    cols=[j for j,d in enumerate(q[6]) if hasattr(d,'year') and d.year==2026 and d.month in (3,6,9)]
    assert len(cols)==3
    refs=[]
    for row,name,v in db.execute("""select row_no,label,sum(amount_krw) from epic_segments where sheet='FS-Q'
         and code=? and period in ('2026-03','2026-06','2026-09') group by row_no,label having count(amount_krw)=3 order by row_no""",(code,)):
        total=sum(won(q[row-1][j]) for j in cols)
        assert v==total
        refs.append((name,total))
    assert refs
    return refs

def compare():
    old,new=loadset(BASE),loadset(RUN)
    assert len(old)==50 and old.keys()==new.keys()
    stats=Counter();rows=[];details=[];cost=0;result=[]
    hashes={x['code']:x['digest'] for x in tree.load(BASE/'sample.json')}
    with closing(sqlite3.connect((BASE.parent/'reconcile.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for code,x in new.items():
            b=old[code];assert (x['target'],x['receipt'])==(b['target'],b['receipt'])
            response=tree.load(RUN/(code+'.response.json'))
            cost+=estimate(response['usage'])
            refs=read_refs(db,code)
            prior=check(b,refs,BASE);now=check(x,refs,RUN)
            same=hashes[code]==response['digest']
            signature=lambda a:sorted((z['name'],z['krw']) for z in a['roots'])
            changed=signature(b)!=signature(x)
            cat='전 행 통과' if now['passed'] else '금액 차이 포함' if 'EPIC_AMOUNT' in now['tags'] else '명칭·분류 미대응'
            stats[cat]+=1
            stats['same_input']+=same;stats['changed_same']+=same and changed
            stats['same_result']+=not changed
            for label,score in [('old',prior),('new',now)]:
                for k in ('balanced','passed','money'):stats[label+k]+=score[k]
                stats[label+'both']+=score['passed'] and score['balanced']
            result.append(dict(code=code,name=x['name'],old=prior,new=now,changed=changed,same_input=same,refs=refs))
            diff=x['net']-x['target'] if x['net'] is not None else None
            rows.append('|'+ '|'.join([f"[{x['name']}](#s{code})",'통과' if prior['passed'] else '검토',cat,
                'O' if now['money'] else 'X','O' if now['balanced'] else 'X','변경' if changed else '유지'])+'|')
            details.extend(['',f'<a id="s{code}"></a>',f"### {x['name']} · {code}",f"[공시 및 세부 트리](filing_first/report.md#s{code}) · [에픽 FS-Q](../../../epic_excel/{code}.xlsx)",
                f"연결 합산 차이 {diff:,}원" if diff is not None else '연결 합계 미확정',''])
            for title,items in [('공시 기준',[(z['name'],z['krw']) for z in x['roots']]),('에픽',refs)]:
                details.append('- '+title+'  '+' / '.join(f'{n} {v:,}' for n,v in items))
            if changed:details.append('- 이전 공시 기준  '+' / '.join(f"{z['name']} {z['krw']:,}" for z in b['roots']))
    summary=['# 코스피 200 고정 표본 50개사 재실행','',
        '2026년 1~9월 누적 금액을 원 단위로 비교했다. 에픽 FS-Q 세 분기를 엑셀에서 다시 합산했다. 공시 데이터를 먼저 고정한 뒤 최상위 사업부끼리 비교했다. 세부 사업과 제품은 별도 검토 대상이다.',
        '전 행 통과는 표기·동의어·약칭을 적용한 일대일 연결과 공시 금액 대비 오차 0.1% 이내를 요구한다. 금액만 비교할 때는 두 쪽 행 수가 같아야 하며 금액순으로 대조한다. 연결 검산은 조정 후 전사 합산액과 연결재무제표의 차이를 확인한다.',
        f"모델 사용량 기준 추정 비용은 USD {cost}다. 비교 결과와 검토 태그는 [검토 DB](filing_first/review.sqlite)에 분리했다.",'',
        '|지표|이전|재실행|','|---|---:|---:|']
    for k,title in [('balanced','연결 합계'),('money','금액만'),('passed','에픽 전 행'),('both','에픽 및 연결 동시')]:
        summary.append(f"|{title}|{stats['old'+k]}|{stats['new'+k]}|")
    summary+=['',f"동일 입력 {stats['same_input']}개사 중 최상위 이름 또는 금액이 달라진 곳은 {stats['changed_same']}개사다.",'']
    for msg,oldok in [('신규 통과',False),('통과에서 검토로 변경',True)]:
        names=[v['name'] for v in result if v['old']['passed']==oldok and v['new']['passed']!=oldok]
        summary.append(f"- {msg}  "+(', '.join(names) or '없음'))
    (RUN/'comparison.md').write_text('\n'.join(summary+['','|기업|이전 에픽|이번 에픽|금액만|연결|최상위 이름·금액|','|---|---|---|---|---|---|']+rows+details),encoding='utf8')
    (RUN/'comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(stats,summary[-2:]);print('check',[(v['name'],v['new']['tags']) for v in result if not v['new']['balanced']])
if __name__=='__main__':compare()
