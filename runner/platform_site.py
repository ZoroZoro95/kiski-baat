"""Export a clean Vercel project. Only deploy the printed directory."""
import json
import shutil
import tempfile
from . import agents, check, controls, experiments, guarded, jaya, retest, scenarios, studio, trios, voice_agent
from .scenarios import LOCAL, ROOT

def clean(value):
    if isinstance(value,list):
        return [clean(x) for x in value]
    if isinstance(value,dict):
        return {k:clean(v) for k,v in value.items() if k not in
                ('request_id','job_id','tokens','policies','frozen','command','operation')}
    return value


def write(path, data):
    path.write_text(json.dumps(clean(data),ensure_ascii=False,separators=(',',':')))


def build():
    project = (LOCAL/'platform'/'kiski-baat')
    project.mkdir(exist_ok=True,parents=True)
    public = project/'public'
    public.mkdir(exist_ok=True)
    lib = project/'api'/'_lib'/'runner'
    lib.mkdir(parents=True,exist_ok=True)
    for name in ('live','studio','scenarios','check','evaluate','bulbul','agents','voice_agent','mixer'):
        shutil.copyfile(ROOT/'runner'/(name+'.py'),lib/(name+'.py'))
    (lib/'__init__.py').touch()
    shutil.copyfile(ROOT/'runner/vercel_handler.py',project/'api/live.py')
    shutil.copyfile(ROOT/'requirements.txt',project/'requirements.txt')
    (project/'.python-version').write_text('3.12\n')
    shutil.copyfile(agents.export_pack(),public/'fixtures.zip')
    for name, path in [('station',jaya.STORIES),('station-v3',guarded.STORIES),
                       ('retest',retest.ROOT/'blind/report.json'),
                       ('retest-pro',retest.ROOT/'blind-pro/report.json')]:
        write(public/(name+'.json'),json.loads(path.read_text()))
    replies = {}
    for action,_,reply in voice_agent.TOOLS.values():
        speech = voice_agent.speak(reply)
        if not speech:
            raise RuntimeError('Install Lekha to build the recorded reply set')
        replies[action]=speech
    runs = [r for r in agents.reports() if r['name'] in
            ('Local rules v1',voice_agent.NAME,jaya.NAME,guarded.NAME)]
    scenes = [dict(s,id=studio.key(s['draft'])) for s in studio.library()]
    write(public/'library.json',dict(agents=runs,scenes=scenes,replies=replies,controls=controls.read(),
          station=True,revised=True,blind=True,blindPro=True,retest=True,
          orders=[sha for sha,_ in voice_agent.eligible()],speakers=studio.SPEAKERS,moods=studio.TAGS,
          example=studio.EXAMPLE,examples=list(trios.cases())+list(experiments.cases()),
          records=check.records(),remaining=studio.LIMIT))
    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path
        scenarios.build(LOCAL/'pro',Path(tmp),dict(separate=2010,final=250,unclear=765,five=115),
                        label='Bulbul v4 Pro · Simran + Mohit')
        html = (Path(tmp)/'index.html').read_text().replace('const hosted=false;', 'const hosted=true;')
        html = html.replace('await fetch(path)', "await fetch(el('blindSource').value.replace('holdout','retest')+'.json')")
        if 'const hosted=true;' not in html:
            raise ValueError('Missing hosted mode')
        (public/'index.html').write_text(html)
    config = dict(framework=None,buildCommand=None,outputDirectory='public',
        functions={'api/live.py':{'maxDuration':300,'includeFiles':'api/_lib/**'}},
        headers=[dict(source='/(.*)',headers=[
            dict(key='Referrer-Policy',value='no-referrer'),
            dict(key='X-Content-Type-Options',value='nosniff'),
            dict(key='Content-Security-Policy',value="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; media-src 'self' blob: data:; img-src 'self' data:; connect-src 'self' https:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")])])
    write(project/'vercel.json',config)
    print(project)


if __name__=='__main__':
    build()
