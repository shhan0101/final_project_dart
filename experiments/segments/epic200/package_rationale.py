"""Create the offline Notion bundle and self-contained HTML preview."""
import re,html,base64,zipfile
from pathlib import Path
root=Path(__file__).resolve().parent
md=root/'agent_rationale.md'
s=md.read_text('utf8')
fmt=lambda x:re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',html.escape(x))
out=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>사업부별 매출 추출 · 공시 사례</title><style>body{max-width:1080px;margin:50px auto;padding:0 4%;font:17px/1.78 "Malgun Gothic",sans-serif;color:#203144;word-break:keep-all}h1,h2{line-height:1.45}h2{margin-top:2.5em;border-top:1px solid #c5d2df;padding-top:1em;color:#164866}img{display:block;width:100%;border:1px solid #dbe1e5;cursor:zoom-in}img.zoom{width:auto;cursor:zoom-out}small{display:block;color:#51667b;margin:8px 0 22px}blockquote{padding:16px 22px;background:#f1f7fb;border-left:4px solid #157c84;margin:22px 0}table{border-collapse:collapse;width:100%}td,th{border:1px solid #dce2e7;padding:10px;text-align:left}th{background:#edf3f7}li{margin:10px 0}hr{display:none}</style>''']
imgs=[]
for b in s.strip().split('\n\n'):
    if b.startswith('!['):
        alt,f=re.fullmatch(r'!\[(.*?)\]\((.*?)\)',b).groups()
        imgs.append(f)
        out.append('<img alt="'+html.escape(alt)+'" onclick="this.classList.toggle(\'zoom\')" src="data:image/png;base64,'+base64.b64encode((root/f).read_bytes()).decode()+'">')
    elif b.startswith('#'):
        n=len(b.split()[0]);out.append(f'<h{n}>'+fmt(b[n+1:])+f'</h{n}>')
    elif b.startswith('|'):
        out.append('<table>')
        for i,r in enumerate(b.splitlines()):
            if i==1:continue
            tag='td' if i else 'th'
            out.append('<tr>'+''.join(f'<{tag}>'+fmt(v)+f'</{tag}>' for v in r.strip('|').split('|'))+'</tr>')
        out.append('</table>')
    elif b.startswith('*') and not b.startswith('**'):out.append('<small>'+fmt(b[1:-1])+'</small>')
    elif b.startswith('> '):out.append('<blockquote>'+fmt(b[2:])+'</blockquote>')
    elif b.startswith('- '):out.append('<ul>'+''.join('<li>'+fmt(l[2:])+'</li>' for l in b.splitlines())+'</ul>')
    elif b!='---':out.append('<p>'+fmt(b)+'</p>')
(root/'agent_rationale.html').write_text('\n'.join(out)+'</html>','utf8')
archive=root/'agent_rationale_notion.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in [md.name,*imgs]:z.write(root/f,f)
with zipfile.ZipFile(archive) as z:
    assert z.testzip()==None and all(i in z.namelist() for i in imgs)
    print(z.namelist())
