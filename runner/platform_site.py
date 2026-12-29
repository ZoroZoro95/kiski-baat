"""Export a clean Vercel project. Only deploy the printed directory."""
import json
import shutil
from . import scenarios, studio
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
    # Remove fixtures from earlier generated builds of this project.
    for name in ('fixtures.zip', 'station.json', 'station-v3.json', 'retest.json', 'retest-pro.json'):
        (public/name).unlink(missing_ok=True)
    write(public/'library.json', dict(agents=[], scenes=[], replies={}, orders=[], records=[],
          examples=[], example='', speakers=studio.SPEAKERS, moods=studio.TAGS))
    html = scenarios.template(workspace=True).replace('const hosted=false;', 'const hosted=true;')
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
