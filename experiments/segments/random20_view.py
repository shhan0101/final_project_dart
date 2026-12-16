from pathlib import Path
import csv,json,html,zipfile
p=Path('results/theme_random20')
def readcsv(f):
 with (p/(f+'.csv')).open(encoding='utf-8-sig') as file:return list(csv.reader(file))[1:]
s=readcsv('summary');d=readcsv('detail');a=readcsv('adjust')
assert len(set(r[1] for r in s))==len(s)==20 and all(1<=int(r[5])<=30 for r in d)
h=html.escape
def num(x):return f'{int(x)/1e8:,.2f}'
text='''<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>3분기 매출과 테마 검토</title>
<style>body{margin:0;background:#f3f6f8;color:#153246;font:15px/1.6 system-ui,sans-serif}main{max-width:1150px;margin:auto;padding:30px 4%}small,a{color:#126f73}h1{font-size:29px;margin:6px 0}p{color:#50687a}nav{position:sticky;top:0;background:#f3f6f8;padding:12px 0;display:flex;gap:8px;flex-wrap:wrap}button,input{font:inherit;background:white;border:1px solid #ccdae2;padding:8px 12px;border-radius:8px}button{cursor:pointer}button.active,b{background:#125d61;color:white}b{padding:3px 8px;border-radius:6px;font-size:13px}details{border:1px solid #dae4ea;background:white;margin:10px 0;border-radius:12px;padding:14px 18px}summary{cursor:pointer;font-size:18px;font-weight:700}summary span{float:right;font-size:14px;color:#456579}div{overflow:auto}table{border-collapse:collapse;width:100%;min-width:810px;font-size:14px}th,td{text-align:left;padding:10px;border-bottom:1px solid #e1e9ee}td:nth-child(3),th:nth-child(3){text-align:right;white-space:nowrap}th{background:#eef4f7}em{font-style:normal;color:#a04907;font-weight:600}.warn{background:#fff4de}td:last-child{max-width:380px}footer{padding:9px;color:#50687a} @media(max-width:650px){summary span{float:none;display:block}}</style>
<main><small>2026년 1–9월　/　코스피 표본 20개사</small><h1>기업별 매출과 테마</h1>
<p>CJ·NAVER 고정 2개사와 무작위 18개사 · 금액 단위 억원 · 행별 금액은 소수 둘째 자리까지 표시합니다.<br>주황색은 재탐색 후 분리 근거가 부족해 기타로 배정한 행입니다. 전사 차이율은 조정을 반영한 분류 행 합계와 재무제표 매출을 비교합니다. 테마의 정확도를 뜻하지 않습니다.</p>
<nav><input id=q placeholder="기업명 또는 코드" aria-label="기업 검색"><button class=active id=all>전체 20</button><button id=flag>강제 기타 5</button><button id=expand>모두 펼치기</button></nav>'''
for r in sorted(s,key=lambda x:-int(x[13])):
 name,c,basis,scope,base,gross,adj,diff,rate,count,targets,forced,other,forcedwon,themes,url=r
 rows=[x for x in d if x[1]==c]
 assert len(rows)==int(count) and sum(int(x[4]) for x in rows)+int(adj)-int(base)==int(diff)
 assert abs(int(diff))*20<int(base)
 badge=f'<em>강제 기타 {forced}행</em>' if int(forced) else ''
 text+=f'<details data-flag="{int(bool(int(forced)))}" data-key="{name} {c}"><summary><span>{badge}　{count}행　전사 차이 {float(rate):+.5f}%</span>{name} <small>{c}</small></summary><p>{basis} · {scope}　<a href="{url}" target="_blank" rel="noopener">공시 원문 ↗</a><br>전사 {num(base)}　분류 합계 {num(gross)}　조정 {num(adj)}　차액 {num(diff)}</p><div><table><tr><th>상위</th><th>항목</th><th>매출</th><th>테마</th><th>원본</th><th>판단 근거</th></tr>'
 for _,_,parent,label,won,j,tag,method,ref,why,_ in rows:
  style='warn' if method.startswith('혼합') else ''
  text+=f'<tr class="{style}"><td>{h(parent)}</td><td>{h(label)}</td><td>{num(won)}</td><td>{h(tag)}</td><td>{h(ref)}</td><td>{method}<br>{h(why)}</td></tr>'
 text+='</table></div>'
 for _,code,label,v,k in a:
  if c==code:text+=f'<footer>{h(label)}　{num(v)}　{h(k)}</footer>'
 text+='</details>'
text+='''<script>const el=id=>document.getElementById(id),list=[...document.querySelectorAll('details')];let flag=false;function filter(){list.forEach(x=>x.hidden=!x.dataset.key.toLowerCase().includes(el('q').value.trim().toLowerCase())||(flag&&x.dataset.flag=='0'));el('flag').classList.toggle('active',flag);el('all').classList.toggle('active',!flag)}el('q').oninput=filter;el('flag').onclick=()=>{flag=true;filter()};el('all').onclick=()=>{flag=false;filter()};el('expand').onclick=()=>{let v=list.some(x=>!x.hidden&&!x.open);list.forEach(x=>x.open=v);el('expand').textContent=v?'모두 접기':'모두 펼치기'};list[0].open=true</script></main></html>'''
(p/'theme_previous.html').write_text(text,encoding='utf-8')
with zipfile.ZipFile(p/'theme_previous.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in ['theme_previous.html','summary.csv','detail.csv','cost.csv','adjust.csv','sample.json']:z.write(p/f,f)
print('verified',len(d),len(s),sum(int(x[4]) for x in d if x[7].startswith('혼합'))/sum(int(x[4]) for x in d))
