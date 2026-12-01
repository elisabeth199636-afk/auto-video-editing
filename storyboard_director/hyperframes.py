"""Optional isolated HTML renderer, never installs packages or uses cloud/TTS."""
import json,os,subprocess,time
from pathlib import Path
from tts2_extension.client import FF,FP
from .rendering import probe,safe_env
from .project import save

def render_html(composition,output,cli=None,alpha=False):
    composition=Path(composition).resolve();output=Path(output).resolve()
    cli=Path(cli or Path(__file__).resolve().parents[1]/'private/hyperframes-probe/node_modules/hyperframes/bin/hyperframes.mjs')
    if not cli.is_file():raise ValueError('hyperframes_not_installed_use_existing_renderer')
    if not (composition/'index.html').is_file():raise ValueError('authored_composition_required')
    if output.exists():raise FileExistsError('existing_exports_protected')
    output.parent.mkdir(parents=True,exist_ok=True)
    env=safe_env();env.update(HYPERFRAMES_NO_TELEMETRY='1',DO_NOT_TRACK='1',HYPERFRAMES_FFMPEG_PATH=FF,HYPERFRAMES_FFPROBE_PATH=FP)
    chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if chrome.exists():env['PUPPETEER_EXECUTABLE_PATH']=str(chrome)
    command=['node',str(cli),'render',str(composition),'--output',str(output),'--fps','30','--workers','1','--quality','draft','--no-browser-gpu','--experimental-fast-capture=false','--json']
    if alpha:command+=['--format','mov']
    start=time.monotonic();log=output.with_suffix('.render.log')
    with log.open('xb') as stream:
        result=subprocess.run(command,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=180)
    report={'engine':'HyperFrames','paid_api_calls':0,'telemetry_disabled':True,'elapsed_seconds':round(time.monotonic()-start,3),'log':str(log)}
    if result.returncode or not output.is_file():
        report.update(status='failed',returncode=result.returncode);save(output.with_suffix('.report.json'),report);raise ValueError('hyperframes_failed_see_local_log')
    report.update(status='complete',video=str(output),metadata=probe(output));save(output.with_suffix('.report.json'),report);return report
