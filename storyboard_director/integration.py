"""Opt-in post-render hook. Basic and historical tasks retain their exact path."""
import json
from pathlib import Path
from .rendering import optional_existing
from .project import save

def after_render(source,task,timeline):
    task=Path(task);config=task/'task.json'
    try:
        settings=json.loads(config.read_text()) if config.exists() else {}
        target=Path(source)
        if settings.get('storyboard_director',{}).get('enabled') is True:
            result=optional_existing(source,task,timeline,True)
            save(task/'09_Storyboard/director-integration.json',result)
            target=Path(result['video'])
        v32=settings.get('editorial_v32',{})
        if v32.get('enabled') is True:
            from editorial_v31.run import optional
            enhanced=optional(target,task,timeline,v32,edition='3.2')
            if enhanced!=target:
                return enhanced
        v31=settings.get('editorial_v31',{})
        if v31.get('enabled') is True:
            from editorial_v31.run import optional
            enhanced=optional(target,task,timeline,v31)
            if enhanced!=target:
                return enhanced
        editorial=settings.get('editorial_v3',{})
        if editorial.get('enabled') is True:
            try:
                from editorial_v3.render import optional
                return optional(target,task,timeline,editorial)
            except ImportError:
                return target
        return target
    except Exception:
        return Path(source)
