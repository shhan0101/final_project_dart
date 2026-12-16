"""Paired Q3 segment revenue exports. Read only reviewed DART artifacts, never the evaluation workbook."""
import csv,re,sys
from types import SimpleNamespace
from collections import Counter
from code765 import root,read,save,sha,xml
from table_search50 import Table,clean
from verify_selected import won,SCALES

def enrich(entry):
    from external_q3 import table_sign
    parts=entry['parts']
    sign=table_sign(parts,SCALES[entry['unit']])
    if sign is None:raise ValueError('conflicting internal revenue signs')
    for p in parts:
        raw=p['internal'][1] if p['internal'] else None
        gross=p['gross'][1] if p['gross'] else None
        p.update(external_won=p['amount'],external_basis={'net':'순매출 산식 대조','external':'외부매출 명시','derived':'총액과 내부거래로 계산'}[entry['method']],
                 internal_raw_won=raw,gross_won=gross)
        if raw is None:
            value,how=None,'미확인'
        elif sign:
            value=-sign*raw
            how='조정 부호 반전' if sign==1 else '공시 부호 유지'
        elif raw>=0:
            value,how=raw,'내부 원값 · 총액 검산 불가'
        else:
            value,how=None,'원문 음수 · 부호 확인 필요'
        p.update(internal_won=value,internal_basis=how)
    return entry

def grouped_adjustments(grids,target):
    # Only a bridge with an explicit subtotal, one signed adjustment and a final total.
    # Never assign the aggregate adjustment to individual segments.
    from external_q3 import flat,near
    for tid,b in grids.items():
        cells=b['cells']; scale=SCALES[b['unit']]; grid=SimpleNamespace(cells=cells)
        if not re.search('부문|매출|기타 참고',b['section']):continue
        if re.search('지역별|국가별|전분기말|별도기준',flat(b['pre'][-60:])):continue
        for key,label in cells.items():
            if flat(label) not in ('부문계','부문합계'):continue
            i,j=map(int,re.findall(r'\d+',key))
            for vertical in (False,True):
                def cell(offset,line):
                    return f'R{i+offset}C{line}' if vertical else f'R{line}C{j+offset}'
                axis=j if vertical else i
                if vertical:
                    if not any('총매출' in x for x in list(cells.values())[:6]):continue
                    line=2
                    if '3분기' not in cells.get('R2C2',''):continue
                else:
                    line=next((r for r in range(i+1,i+6) if flat(cells.get(f'R{r}C1','')) in ('수익','매출액','매출')),0)
                    if not line:continue
                adjust=next((d for d in range(1,16) if flat(cells.get(cell(d,axis),'')) in ('조정및제거','연결조정','조정과제거','부문합계')),None)
                if not adjust:continue
                if adjust>1 and '부문간제거한금액' not in flat(''.join(list(cells.values())[:20])):continue
                keys=[cell(x,line) for x in (0,adjust,adjust+1)]
                try:subtotal,delta,net=[won(grid,k,b['unit']) for k in keys]
                except (KeyError,ValueError,ArithmeticError):continue
                if any(b['spans'].get(k,{}).get('ACONTEXT') and not b['spans'][k]['ACONTEXT'].startswith('CFY2026dTQA') for k in keys):continue
                if delta>=0 or not near(net,target,scale) or abs(subtotal+delta-net)>scale:continue
                start=3 if vertical else 2
                entries=[]
                for offset in range(start-(i if vertical else j),0):
                    k=cell(offset,line)
                    depth=axis+1 if not vertical and adjust>1 and axis+1<line else axis
                    name=cells.get(cell(offset,depth),'')
                    if not name or re.search('합계|부문계|국내|해외|조정',name):break
                    try:value=won(grid,k,b['unit'])
                    except (KeyError,ValueError,ArithmeticError):break
                    entries.append((name,value,k))
                else:
                    if len(entries)>=2 and abs(sum(x[1] for x in entries)-subtotal)*2<=(len(entries)+1)*scale:
                        return tid,entries,delta,keys[1]

def export(w):
    from external_q3 import run
    out=w/'sales_pair';out.mkdir(exist_ok=True)
    if '--recover' in sys.argv:
        # Child process runs kospi_q3.worker with its own offline input guard.
        import subprocess
        for sub in ['first','output']:(out/sub).mkdir(exist_ok=True)
        jobs={c:v for c,v in read(w/'universe.json').items() if v.get('q3') and not read(w/'output'/(c+'.json'))['rows']}
        save(out/'universe.json',jobs)
        if jobs:subprocess.run([sys.executable,'-X','utf8','kospi_q3.py',str(out),'0','1'],check=True)
    if '--scan' in sys.argv or '--recover' in sys.argv:run(w,out/'confirmed.json',out/'output')
    paired=read(out/'confirmed.json')
    universe=read(w/'universe.json')
    from q3_review import event_hint,fallback
    extra=[]
    result={};sheets=[[],[]];summary=[];bridges=[]
    for c,meta in universe.items():
        file=c+'.json';retry=out/'output'/file
        a=read(retry if retry.exists() else w/'output'/file)
        st=a.get('statement',{});target=st.get('TQA')
        name=meta['name'];scope=st.get('scope','')
        n=meta.get('q3');link='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+n if n else ''
        status='XML 없음' if not n else '누적 미확인' if not target else '매출 기준 미확인'
        table='';parts=[]
        if c in paired:
            b=paired[c];parts=b['parts'];table=b['table']
            path=xml/c/(n+'.xml')
            assert a['receipt']==n and a['sha']==sha(path)
            m=next(m for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',path.read_text(encoding='utf-8-sig'),re.S),1) if 'T'+str(i)==table)
            t=Table(int(table[1:]),m[0],'','','');_=t.grid
            assert sum(p['external_won'] for p in parts)==target+b['delta']
            seen=set()
            for p in parts:
                for kind in ('gross','direct','internal'):
                    item=p[kind]
                    if not item:continue
                    k,v,_=item
                    assert k not in seen and won(t,k,b['unit'])==v,(c,k)
                    seen.add(k)
                    ctx=t.meta[k].get('ACONTEXT','')
                    assert not ctx or ctx.startswith('CFY2026dTQA')
                if p['internal']:
                    text=t.cells[p['internal'][0]].strip()
                    p['internal_text']=text
                    if text in ('-','–','—',''):
                        p['internal_basis']='대시 · 숫자 미표기'
                        p['internal_won']=None
                        p['internal_raw_won']=None
                if p['gross_won'] is not None and p['internal_won'] is not None:
                    assert 2*abs(p['gross_won']-p['internal_won']-p['external_won'])<=3*SCALES[b['unit']]
                prefix=[name,c,scope,p['name']]
                def ref(k):return table+':'+p[k][0] if p[k] else ''
                er=ref('direct') or ' '.join([ref('gross'),ref('internal')])
                sheets[0].append(prefix+[p['external_won'],p['external_basis'],er,p['gross_won'],target,b['delta'],b['section'],link])
                sheets[1].append(prefix+[p['internal_won'],p['internal_basis'],ref('internal'),p['internal_raw_won'],p.get('internal_text'),p['gross_won'],b['section'],link])
            status='외부 검산'
            result[c]=b
        elif target and (w/'external/grids'/file).exists():
            bridge=grouped_adjustments(read(w/'external/grids'/file),target)
            if bridge:
                table,items,delta,key=bridge
                status='전사 조정만 확인'
                for label,value,k in items:
                    bridges.append([name,c,scope,label,value,table+':'+k,None,target,link])
                bridges.append([name,c,scope,'전사 조정 (한 번만 적용)',None,table+':'+key,delta,target,link])
        review=''
        if n:
            raw=(xml/c/(n+'.xml')).read_text(encoding='utf-8-sig')
            review=event_hint(raw)
            if not a['rows'] and status=='매출 기준 미확인':
                recovered=fallback(raw,st)
                if recovered:
                    table=recovered['table']
                    status='추가 검산 · '+recovered['kind']
                    for label,amount,refs in recovered['parts']:
                        extra.append([name,c,scope,recovered['kind'],label,amount,table,refs,target,recovered['delta'],recovered['notes'],link])
        summary.append([name,c,scope,status,table,target,len(parts),sum(p['internal_won'] is not None for p in parts),a.get('table'),len(a['rows']),link,review])
    def write(file,header,rows):
        with (out/file).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(header.split());writer.writerows(rows)
    write('external.csv','기업 코드 범위 사업부 외부매출원 판정 근거셀 총액원 전사누적원 외부합과전사차이원 목차 공시',sheets[0])
    write('internal.csv','기업 코드 범위 사업부 내부매출원 판정 근거셀 원문부호원 원문표시 총액원 목차 공시',sheets[1])
    write('supplement.csv','기업 코드 범위 검산유형 항목 금액원 표 근거셀 공시누적원 차이원 주의사항 원문',extra)
    write('coverage.csv','기업 코드 범위 판정 표 누적원 외부행수 내부금액행수 기존또는재탐색표 추출구성행수 공시 중단영업_검색단서_자동차감금지',summary)
    write('unallocated.csv','기업 코드 범위 사업부 총액원 근거셀 전사조정원 전사누적원 공시',bridges)
    save(out/'revenue_pairs.json',result)
    print(Counter(x[3] for x in summary),len(sheets[0]),Counter(x[5] for x in sheets[1]))
if __name__=='__main__':export(root/sys.argv[1])
