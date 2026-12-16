"""Post-run scoring only. Never called from extraction."""
from table_search50 import OUT, Filing, SCALES
import csv, json, html, collections
from pathlib import Path
import sys, hashlib
duo='--duo' in sys.argv
if duo:
 OUT=Path('results/table_duo50/resolved')
 manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
 assert len(manifest)==50 and all(hashlib.sha256((OUT/p).read_bytes()).hexdigest()==h for p,h in manifest.items())
sample=list(csv.reader(open('results/table_sample50.csv',encoding='utf-8-sig')))
records=[json.loads((OUT/(code+'.json')).read_text(encoding='utf8')) for code,_,_ in sample]
assert len(records)==50 and all(0<len(x['trace'])<=(6 if duo else 5) for x in records)
if duo:
 assert all([t['stage'] for t in a['trace']]==['explore']*(len(a['trace'])-1)+['pick'] for a in records)
keys={(r['종목코드'],r['접수번호'],r['기간']):int(r['매출액_원']) for r in csv.DictReader(open('results/revenue_key50.csv',encoding='utf-8-sig'))}
summary=[];cells=[];details=[];usage=collections.Counter()
def show(v):
 if v is None:return '—'
 if isinstance(v,int):return f'{v:,}'
 return html.escape(str(v))
def table(rows):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+show(k)+'</th>' for k in rows[0])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+show(v)+'</td>' for v in row.values())+'</tr>' for row in rows)+'</tbody></table></div>'
for a in records:
 c,name,n=a['code'],a['company'],a['receipt']
 rows=a['extracted'];trace=a['trace']
 for t in trace:
  u=t.get('usage')
  if not u:usage['unlogged']+=1;continue
  usage.update(dict(in_tokens=u['input_tokens'],out_tokens=u['output_tokens'],write=u['input_tokens_details'].get('cache_write_tokens',0),cached=u['input_tokens_details']['cached_tokens']))
 period={'당분기':'2026.07~09','누적':'2026.01~09'}.get(a['period'])
 cmp=bool(rows and period and a['scope']=='연결' and all(x['krw'] is not None for x in rows))
 target=keys[c,n,period] if period and a['scope']=='연결' else None
 sales=sum(x['krw'] for x in rows if x['kind']=='매출') if rows else None
 adj=sum(x['krw'] for x in rows if x['kind']=='조정')
 delta=sales+adj-target if cmp else None
 tol=(sum(SCALES[r['unit']] for r in rows)+1)//2 if cmp else None
 status='비교 불가' if not cmp else '정확 일치' if not delta else '반올림 범위' if abs(delta)<=tol else '불일치'
 record=dict(회사=name,코드=c,유형=a['status'],평가=status,회차=len(trace),기간=a['period'],범위=a['scope'],기준=a['basis'],매출행=sum(r['kind']=='매출' for r in rows),매출합=sales,조정=adj,정답=target,차이=delta,허용차=tol,접수번호=n,사유=a['error'] or a['reason'])
 summary.append(record)
 if duo:
  record['좌표표기정리']='예' if a.get('raw_error') else ''
  record['후보표']=' '.join(dict.fromkeys(x['table'] for x in a['rows']))
  record['선택근거']=a['reason']
 brief=[dict(구분=x['kind'],명칭=x['name'],원문=x['raw'],단위=x['unit'],금액_원=x['krw'],표=x['table'],명칭셀=x['label'],값셀=x['value'],목차=x['section']) for x in rows]
 cells.extend(dict(회사=name,코드=c,접수번호=n,**r) for r in brief)
 logs=[]
 for x in trace:
  response=x.get('response',{})
  logs.append(dict(회차=x['turn'],상태=response.get('status','탐색' if duo else x.get('error')),조회=' · '.join(x.get('returned',[])),메모=response.get('memory',response.get('reason','')),오류=x.get('format_error','')))
 view=''
 if duo:
  view='<p>선택 근거　'+show(a['reason'])+'</p>' if a['error'] else ''
  if a.get('raw_error'):view+='<p>원래 응답의 명칭 표기를 원문 좌표로 정리했습니다.</p>'
  if a['rows']:
   view+='<details><summary>선택 담당 원본 응답 · 셀 좌표</summary>'+table(a['rows'])+'</details>'
  view+=f'<a href="../memory/{c}.json">후보 표와 탐색 기록 JSON</a>'
 if rows:
  filing=Filing(c,n)
  assert filing.sha==a['sha']
  for tid in dict.fromkeys(x['table'] for x in rows):
   t=filing.tables[tid]
   hits={x[k] for x in rows if x['table']==tid for k in ['label','value']}
   grid=t.grid
   view+='<details><summary>'+tid+' 원문 셀 · '+show(t.section)+'</summary><p>'+show(t.pre)+'</p><div class="scroll">'
   for line in grid:
    view+='<div class="line">'+''.join(('<mark>'+show(bit)+'</mark>' if bit.split('=')[0] in hits else show(bit))+' ' for bit in line.split(' '))+'</div>'
   view+='</div></details>'
 details.append(f'<details id="c{c}" data-status="{status}" data-name="{show(name)} {c}"><summary><b>{show(name)}</b>　{status}　·　{a["status"]}　·　{a["period"]}　·　{len(trace)}회</summary><p><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={n}" target="_blank">DART {n}</a>　{show(record["사유"])}</p>'+table([{k:record[k] for k in ['범위','기준','매출합','조정','정답','차이','허용차']}])+(table(brief) if brief else '')+view+'<h4>탐색 기록</h4>'+table(logs)+'</details>')
banner=''
if duo:
 base={r['코드']:r for r in csv.DictReader(open('results/table_search50/evaluation.csv',encoding='utf-8-sig'))}
 good=('정확 일치','반올림 범위')
 for idx,r in enumerate(summary):
  b=base[r['코드']]
  assert b['접수번호']==r['접수번호']
  r['기존평가']=b['평가']
  r['변화']={(True,True):'일치 유지',(False,True):'신규 일치',(True,False):'일치 이탈',(False,False):'양쪽 미일치'}[b['평가'] in good,r['평가'] in good]
  details[idx]=details[idx].replace('</b>',f'</b>　{r["변화"]} (기존 {b["평가"]})',1)
 def score(label,items):
  cnt=collections.Counter(x['평가'] for x in items)
  n=sum(cnt.values())-cnt['비교 불가']
  k=sum(cnt[x] for x in good)
  return dict(방식=label,전체일치=f'{k}/50',비교가능중일치=f'{k}/{n} ({k/n:.1%})' if n else '—',정확=cnt['정확 일치'],반올림=cnt['반올림 범위'],불일치=cnt['불일치'],비교불가=cnt['비교 불가'])
 banner=table([score('기존 단일 단계',base.values()),score('탐색 + 선택',summary)])
 banner+='<p>동일 공시 50건 · 원문 좌표로 명칭 표기 정리 후 평가 · 품목별 매출 포함</p>'
 for label in ('신규 일치','일치 이탈','양쪽 미일치'):
  group=[r for r in summary if r['변화']==label]
  banner+=f'<p><b>{label} {len(group)}개사</b>　'+' · '.join(f'<a href="#c{r["코드"]}" onclick="document.getElementById(\'c{r["코드"]}\').open=true">{show(r["회사"])}</a>' for r in group)+'</p>'
for name,items in [('evaluation',summary),('cells',cells)]:
 with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
cost=(usage['in_tokens']*.10+usage['write']*.025-usage['cached']*.09+usage['out_tokens']*.50)/1e6
stats=collections.Counter(x['평가'] for x in summary)
print(stats,collections.Counter(x['유형'] for x in summary),collections.Counter(x['회차'] for x in summary),usage,cost)
print([(x['회사'],x['유형'],x['평가'],x['차이']) for x in summary if x['평가'] in ['불일치','비교 불가']])
(OUT/'index.html').write_text('''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>사업부 매출표 탐색 · 50개사</title><style>
body{font:15px/1.65 "Malgun Gothic",sans-serif;margin:3% auto;max-width:1220px;padding:12px;background:#f4f7fa;color:#19324a}details{background:white;padding:14px;border:1px solid #dbe2ee;border-radius:9px;margin:8px 0}summary{cursor:pointer}summary b{display:inline-block;min-width:190px}details[data-status="불일치"]>summary{color:#ac3e14}input,select{padding:9px;font:inherit}table{border-collapse:collapse;width:100%;font-size:14px}th,td,.line{padding:7px;border-bottom:1px solid #dce4ef;text-align:left;white-space:nowrap}th{background:#e8eff6}td:nth-child(4){white-space:normal;min-width:88px}.scroll{overflow:auto;margin:10px 0;max-height:420px}mark{background:#a6edda}a{color:#09675c}</style>
<h1>사업부 매출표 탐색 · 50개사</h1><p>2026년 3분기 보고서　|　금액 단위 원　|　추출 완료 후 연결 매출과 비교</p>'''+banner+'''
<p>차이 = 매출합 + 조정 − 정답. 허용차는 선택 셀별 표시 단위의 절반을 합산했습니다. 금액 일치만으로 사업부 선택이 적합한지는 판단할 수 없습니다.</p><input id="q" placeholder="기업명 또는 코드"><select id="filter"><option value="">전체 50개사</option>'''+''.join(f'<option value="{k}">{k} {v}개사</option>' for k,v in stats.items())+'</select>　<a href="evaluation.csv">평가 CSV</a>　<a href="cells.csv">셀 근거 CSV</a><main>'+''.join(details)+'''</main><script>function update(){for(const d of document.querySelectorAll('main>details'))d.hidden=(!d.dataset.name.toLowerCase().includes(document.querySelector('#q').value.toLowerCase())||!!document.querySelector('#filter').value&&d.dataset.status!==document.querySelector('#filter').value)}document.oninput=update</script></html>''',encoding='utf8')

