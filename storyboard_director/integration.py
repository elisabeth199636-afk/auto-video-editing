"""Opt-in post-render hook. Basic and historical tasks retain their exact path."""
import json
from pathlib import Path
from .rendering import optional_existing
from .project import save

def after_render(source,task,timeline):
    task=Path(task);config=task/'task.json'
    try:
        options=json.loads(config.read_text()).get('storyboard_director',{}) if config.exists() else {}
        if options.get('enabled') is not True:return Path(source)
        result=optional_existing(source,task,timeline,True)
        save(task/'09_Storyboard/director-integration.json',result)
        return Path(result['video'])
    except Exception:
        return Path(source)
