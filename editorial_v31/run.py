"""Optional mode reached from the normal post-render hook and a direct replay CLI."""
import json
import uuid
from functools import partial
from pathlib import Path
from editorial_v3.director import read
from editorial_v3.render import DEFAULT_INDEX, render as render_v3, save
from editorial_v3.scenes import Library
from .canvas import Canvas31
from .director import build
from .profile import load
from .qa import inspect

class CombinedLibrary(Library):
    def __init__(self, index, cache, external):
        super().__init__(index,cache)
        self.external=Library(external,Path(cache)/'external') if external and external.is_file() else None
        if self.external:
            self.assets={**self.assets,**self.external.assets}

    def path(self,key):
        if self.external and key in self.external.assets:
            return self.external.path(key)
        return super().path(key)

def render(original,timeline,output,work,*,index=DEFAULT_INDEX,beats=None,font=None,limit=None,library=None,edition="3.1"):
    profile=load(library)
    planner,canvas,check = build,Canvas31,inspect
    if edition=='3.2':
        from editorial_v32.director import build as planner
        from editorial_v32.canvas import Stage as canvas
        from editorial_v32.qa import inspect as check
        from .profile import agent_files
        import hashlib
        files = agent_files(library)
        profile['guides'] = {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        profile['version'] = profile['layout']['continuity']['version']
    external=Path(profile['source'])/'assets/index.json'
    return render_v3(original,timeline,output,work,index=index,beats=beats,font=font,limit=limit,
                     planner=partial(planner,profile=profile),canvas_factory=canvas,
                     library_factory=partial(CombinedLibrary,external=external),preflight=check,edition='V'+edition)

def optional(original,task,timeline,options,edition="3.1"):
    original,task=Path(original),Path(task)
    work=task/'09_Storyboard'/('editorial-v'+edition.replace('.',''))
    try:
        timeline=read(task/options['timeline']) if options.get('timeline') else timeline
        beats=read(task/options['beats']) if options.get('beats') else None
        index=task/options['assets'] if options.get('assets') else DEFAULT_INDEX
        out=task/'10_Output'/(original.stem+'-V'+edition+'-'+uuid.uuid4().hex[:8]+'.mp4')
        return Path(render(original,timeline,out,work,index=index,beats=beats,edition=edition,library=options.get('visual_library'))['output'])
    except Exception as error:
        try:
            work.mkdir(parents=True,exist_ok=True)
            save(work/('fallback-'+uuid.uuid4().hex[:8]+'.json'),
                 {'status':'fallback_existing','video':str(original),'error':f'{type(error).__name__}: {error}'})
        except OSError:
            pass
        return original
