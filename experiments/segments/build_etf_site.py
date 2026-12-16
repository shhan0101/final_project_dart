from theme50 import Path,json,collections,csv,read
src=Path("results/theme765")
dest=src/'site'
dest.mkdir(exist_ok=True)
e,s=json.loads((src/'etf_snapshot.json').read_text(encoding='utf8'))
companies={}
for r in s:
 c=companies.setdefault(r['c'],dict(fixed=r['fixed'],period=r['period'],basis=r['basis'],rev=r['rev'],rows=[]))
 if r['label']:c['rows'].append([r['label'],r['sales'],r['tag'],r['rel'],r['reason']])
for c in companies.values():
 c['total']=sum(r[1] for r in c['rows'])
 c['den']=max(c['total'],c['rev'] or 0)
funds={}
for x in e:
 f=funds.setdefault(x['code'],dict(code=x['code'],name=x['name'],targets=x['theme'].replace('(기타)','').split('|'),stocks=[],parts=collections.Counter(),fixed=0,prior=0))
 c=companies[x['c']]
 w=x['weight']
 f['stocks'].append([x['c'],x['stock'],w])
 if c['den']>0:
  for label,amount,tag,rel,reason in c['rows']:
   f['parts'][tag]+=w*amount/c['den']
  f['parts']['매출 미확인']+=w*(1-c['total']/c['den'])
  if c['period']!='2026-09':f['prior']+=w
 elif c['fixed']=='금융':
  f['parts']['금융']+=w
  f['fixed']+=w
 else:f['parts']['매출 미확인']+=w
export=[]
for f in funds.values():
 f['residual']=round(100-sum(r[2] for r in f['stocks']),8)
 f['purity']=sum(f['parts'][t] for t in f['targets'])
 assert abs(sum(f['parts'].values())+f['residual']-100)<.00001
 for key,w in f['parts'].most_common():
  if w:export.append([f['code'],f['name'],' + '.join(f['targets']),round(f['purity'],6),key,round(w,6),f['residual']])
for code in ['445290','228810','396500']:
 assert abs(funds[code]['purity']-float(read(src/(code+'_summary.csv'))[0]['single_tag_pct']))<1e-6
print(len(funds),min(f['purity'] for f in funds.values()),max(f['purity'] for f in funds.values()))
with (dest/'themes.csv').open('w',encoding='utf-8-sig',newline='') as stream:
 wr=csv.writer(stream)
 wr.writerow(['ETF코드','ETF명','목표 테마','순도(%)','구성 테마','비중(%)','잔여·조정(%)'])
 wr.writerows(export)
catalog=json.loads((src/'catalog.json').read_text(encoding='utf8'))
for code,name,mode,kind,tags in catalog:
 f=funds.setdefault(code,dict(code=code,name=name,targets=tags.split('|') if tags else [],missing=True))
 f.update(mode=mode,kind=kind)
assert len(funds)==415 and all(f.get('mode') for f in funds.values())
data=json.dumps([list(funds.values()),companies],ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
(dest/'index.html').write_text(Path('etf_site.html').read_text(encoding='utf8').replace('__SNAPSHOT__',data).replace('<script src="view.js"></script>','<script>'+Path('etf_view.js').read_text(encoding='utf8')+'</script>'),encoding='utf8')
