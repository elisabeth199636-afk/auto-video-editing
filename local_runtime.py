"""Public-copy path configuration. Credentials are never loaded from JSON."""
import json,os,shutil
from pathlib import Path

REPO=Path(__file__).resolve().parent
LOCAL=REPO/'config/runtime.local.json'
data=json.loads(LOCAL.read_text()) if LOCAL.exists() else {}
WORKSPACE=Path(os.environ.get('YINGKE_WORKSPACE') or data.get('workspace_root') or REPO).expanduser().resolve()
APP=Path('/Applications/AutoClip Desktop.app/Contents/Resources/resources')

def executable(env,key,default,command):
    return str(os.environ.get(env) or data.get(key) or (str(default) if default.is_file() else shutil.which(command) or command))

FF=executable('YINGKE_FFMPEG','ffmpeg',APP/'ffmpeg/ffmpeg','ffmpeg')
FP=executable('YINGKE_FFPROBE','ffprobe',APP/'ffmpeg/ffprobe','ffprobe')
FONT=str(Path(os.environ.get('YINGKE_FONT') or data.get('font_source') or APP/'backend/assets/fonts/NotoSansSC-Medium.ttf').expanduser())
FONT_LICENSE=str(Path(os.environ.get('YINGKE_FONT_LICENSE') or data.get('font_license') or REPO/'assets/NotoSansSC-OFL.txt').expanduser())

def skill_config(config):
    result=dict(config)
    result.update(runtime_root=str(REPO),workspace_root=str(WORKSPACE),output_root=str(WORKSPACE/'outputs'),ffmpeg=FF,ffprobe=FP,font_source=FONT,font_license=FONT_LICENSE)
    return result
