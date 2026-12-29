"""Export a static replay with only synthetic fixture content and selected trace fields."""
import base64
import json
import tempfile
from pathlib import Path

from . import bulbul, demo, evaluate as ev
from .scenarios import LOCAL


def build():
    folder = Path(tempfile.mkdtemp(prefix='site-',dir=LOCAL))/'kiski-baat'
    audio = folder/'audio'
    audio.mkdir(parents=True)
    html = demo.build().read_text()
    head, tail = html.split('const archive=',1)
    raw, panel = tail.split(';\n</script>',1)

    def asset(encoded):
        if not encoded:
            return None
        data = base64.b64decode(encoded,validate=True)
        bulbul.inspect_wav(data)
        path = audio/(ev.digest(data)+'.wav')
        path.write_bytes(data)
        return path.relative_to(folder).as_posix()

    def pick(item, keys):
        return {k:item[k] for k in keys.split() if k in item}

    archive = {}
    for route, report in json.loads(raw).items():
        slim = pick(report,'source seal openingText')
        slim['intro'] = asset(report['intro'])
        slim['rows'] = []
        for row in report['rows']:
            item = pick(row,'title timing target sha why script')
            item['audio'] = asset(row['audio'])
            for version in ('v2','v3','v4'):
                item[version] = []
                for t in row[version]:
                    turn = pick(t,'action reply transcript proposed overridden reason template tail')
                    turn['voice'] = asset(t['voice'])
                    turn['cart'] = pick(t['cart'],'before after pending')
                    item[version].append(turn)
            slim['rows'].append(item)
        archive[route] = slim

    head = head.replace("media-src blob:", "media-src blob:; connect-src 'self'").replace(
        'Wedding crew · Offline playback','Hindi voice agent testing · Recorded calls')
    panel = panel.replace('function drawBlind(){','let generation=0;\nasync function drawBlind(){\n const id=++generation;')
    panel = panel.replace(' const track=blindTrack([blindReport.intro,first.voice,item.audio,last.voice]);', """
 const log=el('blindLog');log.replaceChildren();
 el('blindVoice').textContent='Loading recording…';
 let track;
 try{
   const clips=await Promise.all([blindReport.intro,first.voice,item.audio,last.voice].map(async path=>{
     if(!path)return null;
     const response=await fetch(path);
     if(!response.ok)throw Error('Audio unavailable');
     return new Uint8Array(await response.arrayBuffer())
   }));
   if(id!==generation||!el('blind').open)return;
   track=blindTrack(clips)
 }catch{
   if(id===generation)el('blindVoice').textContent='Recording unavailable. Select the case to retry.';
   return
 }
""".replace("const log=el('blindLog');log.replaceChildren();","el('blindLog').replaceChildren();"))
    panel = panel.replace('bytes(encoded).subarray','encoded.subarray').replace('bytes(parts[0]).slice','parts[0].slice')
    panel = panel.replace('BLIND TEST · FROZEN AGENTS','KISKI BAAT? · BLIND TEST').replace('RETEST · PREVIOUSLY SEEN CASES','KISKI BAAT? · RETEST ON KNOWN CASES')
    payload = json.dumps(archive,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    page = head+'const archive='+payload+';\n</script>'+panel
    if 'await fetch(path)' not in page or 'bytes(parts[0])' in page:
        raise ValueError('Unexpected demo template')
    (folder/'index.html').write_text(page)
    (folder/'vercel.json').write_text(json.dumps(dict(framework=None,buildCommand=None,outputDirectory='.',
        headers=[dict(source='/audio/(.*)',headers=[dict(key='Cache-Control',value='public, max-age=31536000, immutable')])])))
    print(folder)


if __name__=='__main__':
    build()
