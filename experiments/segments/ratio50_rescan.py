from ratio50_v2 import *
from table_search50 import Table,clean
from code765 import xml,sha
dest=Path('results/ratio50_v3')
dest.mkdir(exist_ok=True)
def scan(c):
 a=read(W/'output'/(c+'.json'))
 if not U[c].get('q3'):return
 p=xml/c/(U[c]['q3']+'.xml')
 assert not a.get('sha') or a['sha']==sha(p)
 s=p.read_text(encoding='utf-8-sig')
 hits=[]
 for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
  if not re.search(r'내부|외부|총매출|순매출|부문간|연결조정|부문\s*간|조정및제거|ExternalCustomer|Intersegment',m[0]):continue
  v=flat(clean(m[0]))
  if not re.search('매출|수익',v) or not re.search('내부거래|내부매출|내부수익|외부고객|외부매출|외부수익|총매출|순매출|부문간|연결조정|조정및제거|상계제거|부문내거래',v):continue
  if not re.search(r'\d,\d{3}',v):continue
  t=Table(i,m[0],'',clean(s[max(0,m.start()-900):m.start()])[-165:],clean(s[m.end():m.end()+350])[:110])
  if t.ctx and not any(k.startswith('CFY2026') for k in t.ctx):continue
  hits.append([t.id,t.unit,t.pre,t.text[:1800],t.post])
 save(dest/f'{c}_scan.json',dict(name=U[c]['name'],count=i,hits=hits))
if __name__=='__main__':
 for c in codes:scan(c)

