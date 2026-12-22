"""Offline single-tag viewer. Run after theme50.py --run --single."""
from pipeline_paths import LEGACY_INPUT
from theme50 import sample, segs, out, parse, themes, Path, csv, json, collections, read, hashlib

assert len(sample)==len({f['code'] for f in sample})==50
assert {f['code'] for f in sample}=={f['code'] for f in read(out.parent/'segment_only50/coverage.csv')}
hashes={r['receipt']:r['sha256'] for r in read('results/2026Q3/reports.csv')}
data=[]
basis_notes=json.loads(Path('theme50_basis_notes.json').read_text(encoding='utf8'))
counts=collections.Counter()
lines=[]
for f in sample:
 code=f['code']
 n=f['receipt']
 assert hashlib.sha256(LEGACY_INPUT.joinpath(n,n+'.xml').read_bytes()).hexdigest()==hashes[n]
 d=json.loads((out/'single'/(code+'.json')).read_text(encoding='utf8'))
 prior=json.loads((out/'multi'/(code+'.json')).read_text(encoding='utf8'))
 assert prior['receipt']==n
 for x,old in zip(d['rows'],prior['rows'],strict=True):
  assert x['source']==old['source'] and len(x['themes'])==1
  x['investment'],x['irefs']=old['investment'],old['irefs']
  for key in x['irefs']:d['blocks'][key]=prior['blocks'][key]
 assert d['receipt']==n and d['code']==code
 blocks=parse(f)
 assert all(blocks[k]==v for k,v in d['blocks'].items())
 assert [x['source'] for x in d['rows']]==segs[code]
 data.append(d)
 for x in d['rows']:
  assert x['name']==x['source']['segment_name']
  note=basis_notes.get(x['source']['id'])
  if note and note['receipt']==n and note['name']==x['name']:
   x['source']['basisNote']=note['text']
  ids=x['refs']+x['irefs']
  for t,r,why,refs in x['themes']:
   assert t in themes and why and ((r in ('direct','partial') and refs) or (r=='unknown' and t=='기타'))
   ids+=refs
  assert all(k in blocks and k in d['blocks'] for k in ids)
  status='기타' if x['themes'][0][0]=='기타' else '매칭'
  counts[status]+=1
  counts['투자·개발 근거']+=bool(x['irefs'])
  counts['근거 연결']+=len(set(ids))
  counts['테마 판정']+=len(x['themes'])
  def excerpts(keys):
   return '\n\n'.join('#'+k+' '+'\n'.join(blocks[k]) for k in dict.fromkeys(keys))
  lines.append([d['company'],code,x['name'],x['kind'],x['source']['segment_revenue'],x['source']['source_cell'],status,x['business'],excerpts(x['refs']),'\n'.join(f'{t} ({r}) {why} [{", ".join(refs)}]' for t,r,why,refs in x['themes']),excerpts([k for *_,refs in x['themes'] for k in refs]),x['investment'],excerpts(x['irefs']),'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+n])
with (out/'matches.csv').open('w',encoding='utf-8-sig',newline='') as stream:
 writer=csv.writer(stream)
 writer.writerow('기업 종목코드 매출행 유형 에픽분기매출원_미검증 원본셀 상태 사업설명 사업근거 테마판정 테마근거 투자개발 투자근거 DART'.split())
 writer.writerows(lines)
from theme50_sections import bundle
template=Path('theme50_view.html').read_text(encoding='utf8').replace('DOCUMENTS_HERE',bundle(data)).replace('THEMES_HERE',json.dumps(themes,ensure_ascii=False))
(out/'index.html').write_text(template.replace('DATA_HERE',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
print(len(data),len(lines),counts)


