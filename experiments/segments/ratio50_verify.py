"""Run after ratio50_v2. Separate arithmetic diagnostics from admissible comparisons."""
from ratio50_v2 import *
from ratio50 import rows
from html import escape
import json,statistics
def within(x,y):
    return y>0 and abs(x-y)*100<y
def delta(x,y):
    return '' if x is None or not y else format((x-y)/y,'.5%')
def pos(k):return tuple(map(int,re.fullmatch(r'R(\d+)C(\d+)',k).groups()))
def amount(t,k):
    _=t.grid
    y,j=pos(k)
    ctx=t.meta[k].get('ACONTEXT','')
    if ctx and not ctx.startswith('CFY2026dTQA'):raise ValueError('누적 기간 아님')
    if not ctx:
        for h,v in t.cells.items():
            a,b=pos(h)
            if a<y and a<=3 and b<=j<b+int(t.meta[h].get('COLSPAN',1)) and re.search('202[45]|전분기|3개월|^비율|^비중|구성비',flat(v)):raise ValueError('기간·비율 열')
    return int(number(re.sub(r'\([\d.]+%\)$','',flat(t.cells[k])))*SCALES[t.unit])
def signfl(t):return re.search('내부거래|부문간제거|연결조정|총부문수익|조정전',flat(t.text))
def find_total(t,j,target):
    for k,v in t.cells.items():
        y,x=pos(k)
        if x!=j:continue
        text=''.join(flat(t.cells.get(f'R{y}C{h}','')) for h in range(1,x))
        if not re.search('합계|총계|총수익|^계$|조정후',text):continue
        try:n=amount(t,k)
        except ValueError:continue
        if abs(n-target)<=SCALES[t.unit]*2:return k
    return ''
def bridge(t,goal):
    # Repeated product blocks followed by an explicit consolidation adjustment.
    if not re.search('연결조정후매출액',flat(t.text)):return
    _=t.grid
    for k,v in t.cells.items():
        if flat(v)!='소계':continue
        y,x=pos(k);j=x+1
        if not any('연결조정' in flat(t.cells.get(f'R{a}C{b}','')) for a in range(max(1,y-2),y+1) for b in range(1,x)):continue
        parts=[f'R{i}C{j}' for i in range(1,y) if flat(t.cells.get(f'R{i}C{x}',''))=='소계']
        net=find_total(t,j,goal)
        if not parts or not net:continue
        gross=sum(amount(t,p) for p in parts);adj=amount(t,f'R{y}C{j}')
        if adj<=0 and gross+adj==amount(t,net)==goal:return [t.id,gross,adj,goal,' '.join(parts)]
def trade_rows(t):
    # Rebuild a product block without counting both domestic/export and their subtotal.
    _=t.grid
    if not t.unit or not all(x in flat(t.text) for x in ['수출','내수']):return []
    groups=defaultdict(list);pending=[];parent=''
    for i in range(1,len(t.grid)+1):
        first=flat(t.cells.get(f'R{i}C1',''))
        if first in ('계','합계','총계'):break
        if first:parent=first
        if not parent:continue
        h=flat(t.cells.get(f'R{i}C4',''))
        if h not in ('내수','수출','소계','합계'):continue
        k=f'R{i}C5'
        v=amount(t,k)
        if h in ('내수','수출'):
            if pending and any(t.cells.get(f'R{i}C{j}') for j in (1,2,3)):
                if len(pending)!=1:return []
                groups[pending[0][0]].append(pending[0][1:])
                pending=[]
            pending.append((parent,k,v))
        elif pending:
            if abs(sum(a[2] for a in pending)-v)>SCALES[t.unit]:return []
            groups[parent].append((k,v));pending=[]
    if len(pending)==1:groups[pending[0][0]].append(pending[0][1:])
    return [[t.id,label,sum(v for k,v in pairs),' '.join(k for k,v in pairs)] for label,pairs in groups.items() if len(pairs)>=2]

def run_report():
    scope_rows=[];detail=[];companies=[];checks=[];both=[];us=[];reasons=[]
    for c in codes:
        name=U[c]['name'];data=inputs(c)
        if not data:
            companies.append([name,c,0,0,'상위 미확보']);continue
        f,ps,a,payload=data
        goal=a['statement']['TQA']
        if payload['candidates']:
            ans=ask(c,3,prompt,payload,out)
            us.append(read(out/f'{c}_3.json')['usage'])
        else:ans={}
        gs=ans.get('groups',[])
        reasons.append([name,c,ans.get('reject',''),U[c]['q3']])
        for k in payload['candidates']:
            try:
                scope_rows.extend([name,*row] for row in trade_rows(f.tables[k]))
            except (KeyError,ValueError):pass
            z=bridge(f.tables[k],goal)
            if z:checks.append([name,*z])
        seen=Counter((g['table'],k) for g in gs for _,k in g['parts'])
        n_ok=0;measured=0
        for i,r in enumerate(ps):
            b=r[2];target=int(r[7]);gross=int(r[10]) if r[10] else target if b=='조정 포함' else None
            net=int(r[8]) if r[8] else None
            basis={'조정 포함':'조정 전','외부 검산':'외부 검산','외부 명시':'외부 명시'}.get(b,b)
            options=[g for g in gs if g['id']==i]
            state='미확보';why='';total=None;refs='';key='';kind='';evidence=''
            if options:
                g=options[0];key=g['table'];why=g.get('why','')
                try:
                    if len(options)!=1 or key not in [*payload['candidates'],r[4]]:raise ValueError('선택 범위 오류')
                    t=f.tables[key];_=t.grid
                    keys=[k for label,k in g['parts']]
                    if len(keys)>=2 and all(re.search('내수|수출|국내매출|해외매출',flat(label)) for label,k in g['parts']):raise ValueError('내수·수출 축')
                    vals=[amount(t,k) for k in keys]
                    refs=' / '.join(label+' '+k for label,k in g['parts'])
                    if any(seen[key,k]>1 for k in keys):raise ValueError('하위 셀 중복')
                    if any(key==p[4] and k in p[11].replace(key+':','').split(',') for p in ps for k in keys):raise ValueError('상위 셀 재사용')
                    if any(v<0 for v in vals):raise ValueError('음수 항목 별도 검토')
                    if sum(v>0 for v in vals)<2:raise ValueError('유효 하위 2개 미만')
                    total=sum(vals)
                    adj=[a[-1] if isinstance(a,list) else a for a in g.get('adjust',[])]
                    parent_adj=[k for k in adj if k in r[11].split(',') and key!=r[4] and net and gross and k not in t.cells]
                    if parent_adj:
                        if len(parent_adj)!=1 or abs(amount(f.tables[r[4]],parent_adj[0]))!=gross-net:raise ValueError('상위 조정액 불일치')
                        adj=[k for k in adj if k not in parent_adj]
                        evidence='상위 조정 별도 '+r[4]+':'+parent_adj[0]
                    if any(not re.search('조정|제거|내부거래',flat(t.grid[pos(k)[0]-1])) for k in adj):raise ValueError('조정 검토')
                    if set(adj)&set(keys) or len(set(adj))!=len(adj):raise ValueError('조정 중복')
                    adjusted=total+sum(amount(t,k) for k in adj)
                    declared=g.get('total')
                    if declared and abs(amount(t,declared)-adjusted)*2>(len(vals)+len(adj)+1)*SCALES[t.unit]:raise ValueError('표 소계 불일치')
                    text=flat(t.pre[-110:]+t.post[:120])
                    if b!='별도' and (g['basis']=='separate' or re.search('별도기준|별도재무|개별재무|지배회사단독',text)):raise ValueError('연결·별도 혼합')
                    if re.search('생산능력|영업목표|판매경로별|수익인식시점|재화나용역의이전시기',flat(t.text[:140])):raise ValueError('분류축 불일치')
                    if b=='보류':raise ValueError('상위 기준 보류')
                    if b=='별도':kind='별도';raise ValueError('별도 분리')
                    if signfl(t) and g['basis']!='net':kind='조정 전'
                    elif parent_adj and g['basis']=='gross' and declared and adjusted==amount(t,declared):kind='조정 전'
                    elif not signfl(t) and (evidence:=find_total(t,pos(keys[0])[1],goal)):kind='연결합계 대조'
                    elif key==r[4] and declared and declared in r[11]:kind='상위 동일 셀'
                    else:kind='기준 미상'
                    if kind=='조정 전' and gross:
                        target=gross;basis='조정 전'
                    elif kind=='연결합계 대조' and net:target=net
                    elif kind in ('연결합계 대조','상위 동일 셀') and b=='외부 추정':pass
                    else:raise ValueError('매출 기준 미확인')
                    state='1% 미만' if within(total,target) else '1% 이상'
                    measured+=1;n_ok+=state=='1% 미만'
                except (ValueError,KeyError,AttributeError) as ex:state=str(ex)
            detail.append([name,c,i+1,r[6],basis,target,net or '',gross or '',key,kind,total if total is not None else '',delta(total,net),delta(total,gross),delta(total,target) if state.startswith('1%') else '',state,refs,why,evidence])
            if net and gross:both.append(detail[-1])
        companies.append([name,c,len(ps),n_ok,'전체 통과' if n_ok==len(ps) else '일부 통과' if n_ok else '초과' if measured else '검증 보류'])
    dh='기업 코드 번호 상위항목 비교기준 상위원 외부원 조정전원 하위표 하위기준 하위합원 외부대비참고 조정전대비참고 판정오차 판정 세부셀 선택근거 연결합계셀'
    pages=[]
    for file,heading,h,rr in [('companies','기업별 결과','기업 코드 대상행 통과행 결과',companies),('dual','외부 및 총매출이 모두 있는 행',dh,both),('bridge','전사 검산 전용','기업 표 조정전원 조정원 조정후원 구성셀',checks),('detail','선택 근거와 보류 내역',dh,sorted(detail,key=lambda r:not bool(r[8]))),('blocks','내수·수출 표 구성 재계산 · 참고용, 연결 범위 확인 전','기업 표 원문구분 재계산원 셀',scope_rows),('rejections','후보 표에 대한 모델 검토 의견','기업 코드 검토 접수번호',reasons)]:
        with (out/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as fp:
            w=csv.writer(fp);w.writerow(h.split());w.writerows(rr)
        def tr(tag,row):return '<tr>'+''.join(f'<{tag}>'+escape(f'{v:,}' if type(v)==int else str(v))+f'</{tag}>' for v in row)+'</tr>'
        pages.append('<h2>'+heading+'</h2><div><table>'+tr('th',h.split())+''.join(tr('td',r) for r in rr)+'</table></div>')
    use=[r for r in detail if r[14].startswith('1%')]
    oks=[r for r in use if r[14]=='1% 미만']
    s=dict(calls=len(us),input=sum(x['input_tokens'] for x in us),output=sum(x['output_tokens'] for x in us),units=len(detail),compared=len(use),passed=len(oks),companies=Counter(r[-1] for r in companies),states=Counter(r[14] for r in detail))
    save(out/'summary.json',s);print(s,checks)
    for r in detail:
        if r[8]:print(r[0],r[2],r[8],r[9],r[14],delta(r[10],r[5]) if r[10] else '')
    html="""<!doctype html><meta charset=utf-8><title>3분기 세부 매출 재검산</title><style>body{margin:3%;font:15px/1.65 system-ui;color:#143650}div{overflow:auto;max-height:64vh}table{border-collapse:collapse;width:100%}td,th{padding:9px;white-space:nowrap;border-bottom:1px solid #d7e1ed;text-align:right}th{background:#133553;color:white;position:sticky;top:0}td:first-child{text-align:left;position:sticky;left:0;background:#eff6fa}tr:hover{background:#def5ed}td:last-child,td:nth-child(17){white-space:normal;min-width:150px}</style><h1>2026년 3분기 · 세부 매출 재검산</h1>"""
    html+=f'<p>동일 50개사 · 상위 {len(detail)}행 중 비교 {len(use)}행, 1% 미만 {len(oks)}행. 원 단위, 비례 배분 전. 사업부별 금액의 일관성을 측정하며 실제 테마 정확도를 뜻하지 않습니다.</p>'
    html+='<p>외부 대비와 조정 전 대비는 참고용입니다. 판정은 매출 기준을 먼저 정한 뒤에만 계산합니다. 연결합계 대조는 전사 누적과 일치하는 표 기준이며 개별 외부매출이 명시된 것과 구분합니다. 빈칸은 미확보 또는 비교 제외입니다. 상위 기타·조정행은 세분화 대상에서 제외했습니다.</p>'
    (out/'index.html').write_text(html+''.join(pages),encoding='utf8')
if __name__=='__main__':run_report()
