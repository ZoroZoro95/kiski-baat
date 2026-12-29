"""Build a private standalone playback file from verified v4 results."""
import json

from . import holdout, retest
from .scenarios import LOCAL, ROOT


def build():
    web = ROOT/'web'
    reports = {}
    for name,route in [('blind-pro','/holdout-pro'), ('blind','/holdout')]:
        report = holdout.read(retest.ROOT/name/'report.json')
        if report['seal'] != (LOCAL/name/'seal').read_text():
            raise ValueError('Archive mismatch')
        reports[route] = report
    # The original and retest views reuse identical audio in this file.
    payload = json.dumps(reports,ensure_ascii=False,separators=(',',':')).replace('<', r'\u003c')
    styles = ''.join(p.read_text().split('<style>',1)[1].split('</style>',1)[0]
                     for p in [web/'mixer.html',web/'analysis.html'])
    panel = (web/'blind.html').read_text().replace(
        "await (await fetch(path)).json()", "archive[el('blindSource').value]")
    if 'fetch(' in panel:
        raise ValueError('Offline panel must not fetch remote data')
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src blob:">
<title>Kiski Baat? · Wedding crew</title><style>""" + styles + """
body{display:grid;min-height:100vh;place-items:center}
#launch{text-align:center;padding:32px}
#blindEntry{margin:12px 0;padding:14px 22px}
#blindStudy{display:inline-block}
</style><body><div id="launch"><h1>Kiski Baat?</h1>
<p>Wedding crew · Offline playback</p><button id="blindEntry">Open demo</button></div>
<script>
const el=id=>document.getElementById(id),player=null,toggleRail=()=>{};
const bytes=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const label=a=>({KEEP:'Keep',CHANGE:'Change',ASK:'Ask',INVALID:'Error'}[a]||'—');
const createNode=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n};
function displayFinding(parent,d){
 const box=createNode('div','');box.className='diagnosis';box.dataset.kind=d.kind;
 box.append(createNode('strong',d.title));
 for(const text of d.facts)box.append(createNode('div',text));
 if(d.next)box.append(createNode('div',d.next));
 parent.replaceChildren(box)
}
""" + (web/'diagnosis.js').read_text()+'\nconst archive='+payload+';\n</script>'+panel+"""
<script>el('blindStudy').hidden=false;openBlind()</script></body></html>"""
    path = LOCAL/'Kiski-Baat-Demo.html'
    path.write_text(html,encoding='utf8')
    return path


if __name__=='__main__':
    print(build())
