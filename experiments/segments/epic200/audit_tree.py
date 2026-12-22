"""Manual evidence ledger for frozen 2026Q3 experiment. Never import in extraction."""
import sqlite3,re
from contextlib import closing
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from build import won
from tree50 import OUT,load,ROOT,sha,verdict
from semantic_check import tables,read,c
from collections import Counter

def audit(db):
    data={x['code']:x for x in load(OUT/'trees.json') if x['status'].startswith(('분류','금액'))}
    reports={x['receipt']:x for x in read(ROOT/'results/2026Q3/reports.csv')}
    lines=[];records=[];counts=Counter()
    for line in Path(__file__).with_name('tree50_review.txt').read_text(encoding='utf8').splitlines():
        code,reason,no,checks,note=line.split('|')
        x=data.pop(code)
        file,h=db.execute('select source_file,sha256 from epic_company where code=?',(code,)).fetchone()
        path=ROOT/file
        assert sha(path.read_bytes())==h
        with closing(load_workbook(path,read_only=True,data_only=True)) as wb:
            assert wb['Cover']['D9'].value=='A'+code
            q=list(wb['FS-Q'].values)
        cols=[j for j,d in enumerate(q[6]) if hasattr(d,'year') and d.year==2026 and d.month in (3,6,9)]
        assert len(cols)==3
        ref={}
        for y,label,role,v in db.execute("""select row_no,label,role,sum(amount_krw) from epic_facts
            where sheet='FS-Q' and code=? and period between '2026-03' and '2026-09'
            and role in ('segment','mixed','adjustment','special','detail') group by row_no having count(amount_krw)=3 order by row_no""",(code,)):
            val=sum(won(q[y-1][j]) for j in cols)
            assert v==val
            ref[y]=(label,role,val)
        nums={int(no)}|{int(v) for v in re.findall(r'(\d+):',checks)}|{int(z['cell'].split(':')[0][1:]) for z in x['roots']}
        n=x['receipt']
        ts={t.number:t for t in tables(reports[n],nums)}
        assert nums==ts.keys()
        for z in x['roots']:
            t,key=z['cell'].split(':')
            t=ts[int(t[1:])]
            assert int(c.amount(re.sub(r'\s*\([\d,. ]+%\)$','',t.cells[key].strip()))*t.scale)==z['krw'],code
        checked={};rows=[]
        for task in checks.split():
            y,formula=task.split('=')
            y=int(y);total=0;src=[]
            for sign,other,row,col in re.findall(r'([+-]?)(?:(\d+):)?(\d+)\.(\d+)',formula):
                t=ts[int(other or no)]
                assert t.scale
                k='R'+row+'C'+col
                total+=(-1 if sign=='-' else 1)*int(c.amount(t.cells[k])*t.scale)
                src.append(f'{sign}T{t.number}:{k}')
            label,role,v=ref[y]
            mark=verdict(v,total)
            checked[y]=mark
            rows.append(f"|{label} ({y})|{''.join(src)}|{total:,}|{v:,}|{v-total:,}|{mark}|")
            if mark=='DIFFERENT':print('DIFF',code,y,total,v)
        targets={y for y,(_,role,_) in ref.items() if role=='segment'}
        assert len(targets)==len(x['unpaired'])+sum('epic' in z for z in x['roots']),code
        ok=bool(targets) and targets<=checked.keys() and 'DIFFERENT' not in checked.values()
        group=x['status']
        status='전 행 금액 재현' if ok else '일부 차이' if checks else '대응 미확정'
        counts[group,status]+=1
        records.append(f"|[{x['name']}](#{code})|{group}|{reason}|{status}|")
        lines.extend(['',f'<a id="{code}"></a>',f"### {x['name']} ({code}) · {reason}",
          f"[공시 XML](../../../../../../data/legacy_input/{n}/{n}.xml) · [에픽 엑셀](../../../epic_excel/{code}.xlsx) · {status}",'',note,'',
          '기존 추출(원)  '+ ' / '.join(f"{z['name']} {z['krw']:,} ({z['cell']})" for z in x['roots']),'',
          '에픽 FS-Q(원)  '+' / '.join(f"{y}행 {b} {v:,} [{role}]" for y,(b,role,v) in ref.items()),''])
        if rows:lines+=['|에픽 명칭(행)|공시 셀 산식|공시 원|에픽 원|에픽 − 공시 원|금액 판정|','|---|---|---:|---:|---:|---|',*rows]
    assert not data and len(records)==38
    print(counts)
    intro=['# 2026년 1~9월 미통과 38개사 원문 검토','',
       '기존 50개사 중 11개사와 별도 보정 1개사를 제외했다. 원문 해시와 기존 선택 셀을 검사하고 에픽 FS-Q 3·6·9월 세 분기 금액을 엑셀에서 다시 읽었다.',
       '수동 비교로 공시에서 대체 표나 묶음을 확인했다. 설명은 백만원, 셀 계산표는 원 단위다. 셀 주소는 병합 확장 전이다. 판정은 공시 금액 대비 0.1% 이내를 기준으로 한다.',
       '전 행 금액 재현은 비교 대상 사업부 행 기준이다. 혼합·조정 행은 필요한 경우 별도 확인했다. 전사 합계, 하위 제품의 귀속 또는 분류의 동등성을 보장하지 않는다. 검토 기록은 추출 규칙과 분리했다.','']
    intro += [f'- {g} / {s} {k}개사' for (g,s),k in counts.items()]
    (OUT/'audit38.md').write_text('\n'.join(intro+['','|회사|이전 분류|주요 원인|수동 검산|','|---|---|---|---|']+records+lines),encoding='utf8')

if __name__=='__main__':
    with closing(sqlite3.connect((OUT.parent/'reconcile.sqlite').as_uri()+'?mode=ro',uri=True)) as db:audit(db)
