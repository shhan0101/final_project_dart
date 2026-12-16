"""Read-only scoring and one-time human-readable review for the frozen 100."""
from verify_routing100 import DEST,OUT,Filing,read,hashlib,Counter
from verify_selected import won,scale
from hk100_source import out,csv,Path,sha
from html import escape as h
checks={
'셀트리온제약':('T18 R13C5 R31C5 R34C5','T18 R37C5'),
'한국카본':('T614 R6C2 R6C3 R6C4','T614 R6C5'),
'에스오에스랩':('T39 R8C13 R15C13 R16C13','T39 R17C13'),
'온코닉테라퓨틱스':('T31 R5C5 R8C5 R11C5','T31 R14C5'),
'태성':('T18 R23C5 R24C5','T18 R25C5'),
'한국자산신탁':('T37 R9C2 T43 R4C2 T45 R9C2 T47 R4C2 T49 R10C2','')}
extras={'한화시스템':['T6','T7','T74'],'솔루스첨단소재':['T38'],'현대사료':['T5'],'태웅':['T55'],'에스디바이오센서':['T6'],'JB금융지주':['T455']}
def manual(s):
    amount=0;steps=[]
    for part in s.split():
        if part.startswith('T'):t=f.tables[part];_=t.grid
        else:
            v=won(t,part,scale(t));amount+=v;steps.append(f'{t.id} {part} ({v:,}원)')
    return amount,' + '.join(steps)
def fmt(x):return '—' if x is None or x=='' else f'{x:,}' if type(x) in (int,float) else h(str(x))
def write(fn,rows):
    with (DEST/fn).open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def tab(rows):
    if not rows:return ''
    return '<div class="scroll"><table><tr>'+''.join('<th>'+k+'</th>' for k in rows[0])+'</tr>'+''.join('<tr>'+''.join('<td>'+fmt(v)+'</td>' for v in r.values())+'</tr>' for r in rows)+'</table></div>'
def verdict(amount):
    if amount is None or target is None:return '비교 불가'
    return '일치' if abs(amount-target)*1000<=abs(target) else '차이'
notes={name:(group,txt) for name,group,txt in (l.split(' ',2) for l in Path('review_hk100.txt').read_text(encoding='utf8').splitlines())}
db=read(out/'source.json')
manifest=read(DEST/'manifest.json')
assert len(manifest)==len(notes)==100
summary=[];amounts=[];cards=[]
for c,b in db.items():
    path=DEST/(c+'.json')
    assert sha(path)==manifest[c] and sha(Path(b['path']))==b['sha']
    a=read(path);old=read(OUT/path.name)
    name=a['company'];group,note=notes[name]
    f=Filing(c,a['receipt']);assert f.sha==a['sha']
    target=next((x['total'] for x in b['rows'] if x['metric']=='sales'),None)
    before=sum(i['krw'] for i in old['cells']) if old['cells'] else None
    total=a.get('amount')
    bad=name in ('JB금융지주','케이뱅크')
    amt=total if not bad else None
    formula='';override=None
    if name in checks:
        expr,ref=checks[name]
        override,formula=manual(expr)
        if ref:
            value,label=manual(ref)
            assert abs(value-override)<=2*1000000
            formula+=' → 원표 '+label
    if bad:decision='매출 제외'
    elif name in checks:decision='직접 검산안'
    elif group=='E':decision='외부 검증 보류'
    elif group=='C' and not a['changes']:decision='명칭 보류'
    elif verdict(amt)!='일치' or a['state']!='표내 일치':decision='금액 보류'
    elif a['changes']:decision='코드 수정 확인'
    else:decision='원표 유지'
    vs=verdict(amt)
    row=dict(기업=name,코드=c,검토유형=group,결론=decision,선택표=old['first'],사용표=a['table'],검산전=before,코드검산후=amt,원표합계셀=a.get('ref'),원표합계=a.get('total'),원표차이=a.get('diff'),원표허용차=a.get('tolerance'),표내검산=a['state'],한경전사=target,전사차이=amt-target if amt!=None and target!=None else None,한경대조=vs,직접검산안=override,직접검산근거=formula,코드수정=' · '.join(a['changes']),확인사항=' · '.join(a['flags']),직접검토=note,접수번호=a['receipt'])
    summary.append(row)
    brief=[]
    if a['table']:_=f.tables[a['table']].grid
    for cell in a['cells']:
        r=dict(명칭=cell['name'],명칭셀=cell['label'],원문=cell['raw'],금액셀=cell['value'],환산액=cell['krw'])
        assert f.tables[a['table']].cells[cell['value']]==cell['raw']
        brief.append(r)
        amounts.append(dict(기업=name,코드=c,결론=decision,표=a['table'],**r))
    refs=[]
    tids=[a['table']] if a['table'] else [x[0] for x in old['trace']]
    tids+=extras.get(name,[])+[k for line in checks.get(name,[]) for k in line.split() if k.startswith('T')]
    for tid in dict.fromkeys(tids):
        t=f.tables[tid]
        hits={i['value'] for i in a['cells']} if tid==a['table'] else set()
        text=''.join('<p>'+''.join(('<mark>'+h(k)+'</mark>' if k.split('=')[0] in hits else h(k))+' ' for k in line.split(' '))+'</p>' for line in t.grid)
        refs.append(f'<details><summary>{tid} · {h(f.sections[t.section][0])} · {h(t.unit)}</summary><div class="scroll">{h(t.pre)}{text}{h(t.post)}</div></details>')
    hk=[dict(행=x['i'],명칭=x['label'],구분=x['section'],**dict(zip(['1분기','2분기','3분기'],x['values'])),누적=x['total']) for x in b['rows'] if x['role'] not in ('detail','excluded') or x['section']=='(별도기준)']
    cards.append(f'''<details data-k="{group}" data-n="{h(name)} {c}" data-v="{vs}"><summary><b>{group}　{h(name)}</b>　{decision}　·　{a['state']}　·　한경 전사 {vs}</summary>
    <p>{h(note)}</p><p>{h(row['코드수정'])}　{h(row['확인사항'])}</p>
    <p><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={a['receipt']}">DART 원문</a>　<a href="{Path(b['path']).resolve().as_uri()}">한경 FS-Q</a>　최초 선택 {old['first']}　기존 재시도 결과 {a['table'] or '없음'}</p>
    {tab([{k:row[k] for k in ('검산전','코드검산후','원표합계셀','원표합계','원표차이','원표허용차','한경전사','전사차이')}])}
    {('<aside>직접 검산안 '+fmt(override)+'원 · '+h(formula)+'</aside>') if formula else ''}
    <h4>{'제외한 잘못된 원자료' if bad else '코드 검산에 사용한 셀'}</h4>{tab(brief)}
    <h4>한경 분기별 금액</h4>{tab(hk)}
    {''.join(refs)}</details>''')
write('review.csv',summary);write('cells.csv',amounts)
print(Counter(x['검토유형'] for x in summary),Counter(x['결론'] for x in summary),Counter(x['한경대조'] for x in summary))
print([(x['기업'],x['직접검산안']) for x in summary if x['직접검산안']])
print([(x['기업'],x['전사차이']) for x in summary if x['한경대조']=='차이'])
page='''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>100개사 검산·직접 검토</title><style>body{font:16px/1.65 Malgun Gothic,sans-serif;max-width:1200px;margin:30px auto;background:#f2f6fa;color:#183348;padding:10px}nav,details,input,select,aside{padding:14px;margin:9px 0;border:1px solid #d6e2e9;border-radius:10px;background:white}nav{position:sticky;top:0}summary{cursor:pointer}b{font-size:19px}a{color:#046951}table{width:100%;white-space:nowrap;text-align:right}td,th{padding:8px;border-bottom:1px solid #d6e2e9}th,aside,mark{background:#ddf5ed}.scroll{max-height:385px;overflow:auto}header{background:#133146;color:white;padding:20px;border-radius:12px}</style>
<header>2026년 1~9월　/　100개사　/　원 단위<h1>매출표 검산과 직접 검토</h1>원표에서 셀과 합계를 먼저 검산하고 저장한 후 한경에이셀의 분기별 매출 합계와 대조했습니다.</header>
<p>A 금액 대응　·　B 공시상 분류 차이　·　C 명칭 확인　·　D 금액·배분 차이　·　E 비교 자료 또는 추출 부족</p>
<p>유형은 검토를 시작한 이유입니다. 표 안의 합계에는 표시 단위 절반씩을 적용하며 전사 대조에는 한경 금액의 0.1%를 적용합니다. 직접 검산안은 자동 성적에서 제외했습니다. 총액 일치는 사업부별 정답 판정이 아닙니다.</p>
<nav><input id="q" placeholder="기업명 또는 코드"> <select id="k"><option value="">전체 유형</option><option>C</option><option>D</option><option>E</option><option>A</option><option>B</option></select> <select id="v"><option value="">한경 전사 대조</option><option>일치</option><option>차이</option><option>비교 불가</option></select> <span id="cnt">100개사</span>　<a href="review.csv">검토 CSV</a>　<a href="cells.csv">원문 셀</a></nav><main>'''
(DEST/'index.html').write_text(page+''.join(cards)+'''</main><script>document.oninput=()=>{let n=0;const v=k=>document.getElementById(k).value;for(let d of document.querySelectorAll('main>details')){d.hidden=!d.dataset.n.toLowerCase().includes(v('q').toLowerCase())||!!v('v')&&d.dataset.v!==v('v')||!!v('k')&&d.dataset.k!==v('k');if(!d.hidden)n++}document.getElementById('cnt').textContent=n+'개사'}</script></html>''',encoding='utf8')

