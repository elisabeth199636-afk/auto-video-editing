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
