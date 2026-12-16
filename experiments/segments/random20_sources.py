from random20 import *
for c in ['002390','033250','069640']:
 ts=index(dict(code=c))['tables']
 for k,t in ts.items():
  if k in (['T7','T173'] if c=='002390' else ['T28'] if c=='033250' else ['T30']):
   print(c,k,t.pre[-170:],t.grid[:15],t.post[:80])
  if c=='002390' and ('418,591' in t.text or '405,714' in t.text):print(k,t.text[:88])
hk=read(W/'fsq.json')
for c in cs:print(c,[(n,v//1000000) for n,v,i in hk[c].get('rows',[])])
