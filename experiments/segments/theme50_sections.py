"""Bundle read-only text and tables from DART II for offline segment review."""
from pipeline_paths import LEGACY_INPUT
import re,html,gzip,base64,json
from pathlib import Path

def safe(fragment):
 chunks=[]
 for token in re.split(r'(<[^>]+>)',fragment):
  if not token.startswith('<'):
   chunks.append(html.escape(html.unescape(token),quote=False))
   continue
  tag=re.match(r'<(/?)([\w-]+)',token)
  if not tag:continue
  end,name=tag.groups()
  name=name.lower()
  if name=='img':
   chunks.append(' [이미지는 DART 원문 참조] ')
  elif name in ('table','tbody','thead','tr','td','th','p','br','b','strong'):
   attrs=''
   if name in ('td','th') and not end:
    for k,v in re.findall(r"""(rowspan|colspan)\s*=\s*["']?(\d+)""",token.lower()):
     attrs+=f' {k}="{int(v)}"'
   if name=='table' and not end:chunks.append('<div class="scrollTable">')
   chunks.append(f'<{end}{name}{attrs}>')
   if name=='table' and end:chunks.append('</div>')
 return re.sub(r'<p>\s*</p>','', ''.join(chunks)).strip()

def pack(s,annual=False):
 pattern=r"<P class='section-2'[^>]*>(.*?)</P>" if annual else r'<TITLE\b[^>]*>(.*?)</TITLE>'
 parts=re.split(pattern,s,flags=re.S)
 sections=[]
 for h,body in zip(parts[1::2],parts[2::2]):
  title=html.unescape(re.sub(r'<[^>]+>','',h)).strip()
  sections.append([title,safe(body)])
 assert sections and any('사업의개요' in re.sub(r'\s','',h) for h,_ in sections)
 return base64.b64encode(gzip.compress(json.dumps(sections,ensure_ascii=False).encode(),compresslevel=3,mtime=0)).decode()

def bundle(data):
 docs={}
 for d in data:
  n=d['receipt']
  s=LEGACY_INPUT.joinpath(n,n+'.xml').read_text(encoding='utf-8-sig')
  docs[n]=pack(s.partition('AASSOCNOTE="D-0-2-0-0"')[2].partition('AASSOCNOTE="D-0-3-0-0"')[0])
 annual=Path('results/LG_2025_II_20260706000276.html')
 if annual.exists():docs['20260706000276']=pack(annual.read_text(encoding='utf8'),True)
 return json.dumps(docs)

