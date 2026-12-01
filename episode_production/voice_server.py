"""Loopback-only key entry and pilot review; reuse the existing Doubao2 client."""
import argparse,hashlib,hmac,json,math,os,secrets,shutil,subprocess,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from tts2_extension.client import Client,KEY_ENV,FP,FF
from tts2_extension.run import copy_audio
from tts2_extension.timeline import normalized
from tts_extension.client import TTSError
from .content import TASK,ROOT,SETTINGS,PILOT,save
from .render import Renderer,official_timeline

REPO=Path(__file__).resolve().parents[1]


def preflight():
    facts=json.loads((TASK/'01_Sources/facts.json').read_text())
    manifest=json.loads((TASK/'manifest.json').read_text())
    if facts.get('core_verified') is not True:raise TTSError('unverified_source')
    if manifest.get('public_footage_gate')!='original_only_passed':raise TTSError('unapproved_source_media')


def verify(path,seconds,voiced):
    data=json.loads(subprocess.check_output([FP,'-v','error','-show_entries','format=duration:stream=codec_type,width,height,avg_frame_rate','-of','json',str(path)]))
    video=[s for s in data['streams'] if s['codec_type']=='video'];audio=[s for s in data['streams'] if s['codec_type']=='audio']
    assert len(video)==1 and len(audio)==int(voiced)
    assert (video[0]['width'],video[0]['height'],video[0]['avg_frame_rate'])==(1080,1920,'30/1')
    assert abs(float(data['format']['duration'])-seconds)<.08
    p=subprocess.run([FF,'-v','error','-i',str(path),'-f','null','-'],capture_output=True)
    assert not p.returncode and not p.stderr.strip()
    return {'status':'passed','metadata':data,'full_decode':'passed','subtitles':'official word timestamps' if voiced else 'reading preview only','subtitle_layers':1,'audio_tracks':len(audio)}


class Production:
    def __init__(self):
        preflight();self.lock=threading.Lock();self.state={'status':'awaiting_local_key','voice':'黑猫侦探社咪仔2.0','speaker':SETTINGS.speaker,'api_key_saved':False,'paid_services_purchased':False}
        self.client=Client(REPO/'private/tts2-cache',SETTINGS);self.last_activity=time.monotonic()
        self.audio_root=TASK/'07_Audio'/('咪仔2.0-'+time.strftime('%Y%m%d-%H%M%S'))
        self.files={'preview.mp4':TASK/'10_Output/01_第一期_无配音预览.mp4'}
        self.auto_after_probe=False
        self.pilot_human_listened=False

    def update(self,status,**fields):
        self.state.update(status=status,**fields);save(TASK/'07_Audio/配音执行状态.json',self.state)
        print(json.dumps({'status':status},ensure_ascii=False),flush=True)

    def submit(self,action,data):
        with self.lock:
            self.last_activity=time.monotonic()
            if action=='pilot':
                if self.state['status']!='awaiting_local_key':raise TTSError('request_already_started')
                key=data.get('key','').strip()
                if not key or len(key)>4096 or any(ord(c)<33 or ord(c)>126 for c in key):raise TTSError('invalid_api_key_format')
                self.auto_after_probe=data.get('auto_after_probe') is True
                os.environ[KEY_ENV]=key
                self.update('pilot_running');threading.Thread(target=self.pilot,daemon=True).start()
            elif action=='full':
                if self.state['status']!='pilot_ready' or data.get('heard') is not True:raise TTSError('pilot_listening_confirmation_required')
                self.pilot_human_listened=True
                self.update('full_narration_running');threading.Thread(target=self.full,daemon=True).start()
            elif action=='cancel':
                if self.state['status'] in ['pilot_running','full_narration_running','rendering']:raise TTSError('request_in_progress_no_duplicate_action')
                os.environ.pop(KEY_ENV,None);self.update('stopped')
            else:raise TTSError('unknown_action')

    def pilot(self):
        try:
            result=self.client.synthesize(PILOT)
            if result['metadata']['live'] is not True:raise TTSError('live_pilot_required')
            copy_audio(result,self.audio_root/'15秒试听')
            seconds=result['metadata']['duration_seconds']
            if not 8<=seconds<=28:raise TTSError('pilot_duration_outside_expected_range')
            words=json.loads((result['directory']/'words.json').read_text())
            if normalized(''.join(w['text'] for w in words))!=normalized(PILOT):
                raise TTSError('pilot_official_subtitle_text_mismatch')
            self.files['pilot.wav']=self.audio_root/'15秒试听/audio.wav'
            self.update('pilot_ready',pilot_seconds=seconds,pilot_cache_hit=result['cache_hit'],pilot_audio=str(self.files['pilot.wav']))
            if self.auto_after_probe:
                # Technical validation is not a claim of human listening.
                # The user explicitly selects continuation in the local form.
                with self.lock:
                    if self.state['status']!='pilot_ready':return
                    self.update('full_narration_running',pilot_technical_validation='passed',pilot_human_listened=False)
                self.full()
        except Exception as e:self.failed(e)

    def full(self):
        try:
            preflight()
            text=(TASK/'07_Audio/narration.txt').read_text().strip()
            result=self.client.synthesize(text)
            # The credential is no longer needed; do not pass it to FFmpeg.
            os.environ.pop(KEY_ENV,None)
            copy_audio(result,self.audio_root/'完整配音')
            words=json.loads((result['directory']/'words.json').read_text())
            timeline,srt=official_timeline(words,result['metadata']['duration_seconds'])
            timeline['audio']={'src':str(self.audio_root/'完整配音/audio.wav'),'speed':1,'singleTrack':True}
            save(self.audio_root/'pilot-acceptance.json',{'heard':self.pilot_human_listened,'technical_validation':'passed','live':True,'speaker':SETTINGS.speaker,'automatic_continuation_selected':self.auto_after_probe})
            save(TASK/'08_Subtitles/第一期_咪仔2.0_实际配音.srt',srt)
            save(TASK/'09_Storyboard/第一期_咪仔2.0_实际时间轴.json',timeline)
            self.update('rendering',full_audio=str(self.audio_root/'完整配音/audio.wav'),audio_seconds=timeline['audioDurationSeconds'],duration=timeline['duration'],cache_hit=result['cache_hit'])
            renderer=Renderer(timeline,True);target=TASK/'10_Output/02_第一期_咪仔2.0_有声版.mp4'
            try:report=renderer.encode(target,self.audio_root/'完整配音/audio.wav')
            except Exception:
                # Motion failures fall back to original static scene layouts.
                target=TASK/'10_Output/02_第一期_咪仔2.0_静态回退版.mp4'
                report=renderer.encode(target,self.audio_root/'完整配音/audio.wav',mode='basic')
            try:
                from storyboard_director.integration import after_render
                target=after_render(target,TASK,timeline)
            except Exception:
                save(TASK/'09_Storyboard/director-hook-error.json',{'status':'fallback_original','error_code':'director_import_or_hook_failed'})
            quality=verify(target,timeline['duration'],True)
            quality.update(tail_padding_seconds=timeline['duration']-timeline['audioDurationSeconds'],full_human_listening='pending',original_source_footage_used=False)
            save(TASK/'10_Output/voice-render-report.json',report);save(TASK/'10_Output/voice-quality-report.json',quality)
            self.files['final.mp4']=target;self.files['captions.srt']=TASK/'08_Subtitles/第一期_咪仔2.0_实际配音.srt'
            manifest=json.loads((TASK/'manifest.json').read_text());manifest['voice_gate']='technical_pilot_checked_audio_generated_full_listening_pending'
            manifest['assets'].append({'asset_id':'TTS-MIZAI-01','title':'咪仔2.0中文原创解说','source_url':'https://docs.volcengine.com/docs/doubao-voice/tone-list-3?lang=zh','publisher':'Volcengine Doubao 2.0','published_at':time.strftime('%Y-%m-%d'),'accessed_at':time.strftime('%Y-%m-%d'),'local_path':str((self.audio_root/'完整配音/provider.mp3').relative_to(TASK)),'license_type':'generated under user subscribed service; account terms apply','commercial_use_allowed':None,'attribution_required':None,'permission_verified':False,'usage_status':'pending_review','suggested_start_time':0,'suggested_end_time':timeline['audioDurationSeconds'],'related_scene':'all','fallback_asset':'silent preview','notes':'可听节奏标识请求：'+str(result['metadata']['watermark_requested'])+'；隐式元数据标识请求开启；保留源音频；全片显示AI生成配音；未伪称审阅用户合同。'})
            save(TASK/'manifest.json',manifest)
            self.update('complete',video=str(target),srt=str(TASK/'08_Subtitles/第一期_咪仔2.0_实际配音.srt'),quality=str(TASK/'10_Output/voice-quality-report.json'),full_listening_pending=True)
        except Exception as e:self.failed(e)

    def failed(self,e):
        os.environ.pop(KEY_ENV,None)
        self.update('error',error_code=e.code if isinstance(e,TTSError) else 'local_processing_failed',automatic_retry=False,silent_preview_preserved=True)


PAGE=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>第一期 · 咪仔2.0配音</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f2ede4;color:#222;font:17px/1.65 system-ui,sans-serif}main{max-width:760px;margin:auto;padding:36px 22px 80px}h1{font-size:30px;line-height:1.25;margin:12px 0 18px}h2{font-size:22px;margin:0 0 12px}.eyebrow{font-size:13px;letter-spacing:.13em;color:#945039}.muted{color:#625e57}section{border-top:1px solid #b8afa3;padding-top:24px;margin-top:26px}label{display:block;font-weight:650;margin:18px 0 8px}input{width:100%;font:inherit;padding:13px;background:#fffdf8;border:1px solid #756d60;border-radius:7px}button,a.button{font:inherit;background:#222;color:white;padding:13px 19px;border:0;border-radius:7px;cursor:pointer;display:inline-block;text-decoration:none;margin:12px 8px 8px 0}button.secondary{background:#e0d7c9;color:#222}button:disabled{background:#6d6962;cursor:wait}a{color:#8d3f29}video{display:block;width:min(100%,340px);max-height:510px;background:#171717;border-radius:8px}audio{width:100%}:focus-visible{outline:3px solid #a44829;outline-offset:4px}[hidden]{display:none!important}#status{padding:14px 0;min-height:64px;white-space:pre-line}input[type=checkbox]{width:22px;height:22px;vertical-align:middle;margin-right:8px}small{display:block}.error{color:#a62c2c}@media(max-width:420px){h1{font-size:26px}main{padding:25px 17px}button{width:100%}}</style>
<main><div class="eyebrow">AUTOCLIP / EPISODE 01</div><h1>AI总说套话？<br>先把这三件事说清楚</h1><p class="muted">黑猫侦探社咪仔 2.0 · 竖屏中文解说<br>先校验短音频，再自动生成第一期。</p>
<div id="status" role="status" aria-live="polite">正在读取本地状态……</div>
<form id="keyform"><label for="key">火山引擎豆包语音 API Key</label><input id="key" type="password" autocomplete="off" spellcheck="false" maxlength="4096" required aria-describedby="hint"><small id="hint" class="muted">只在本机处理并用于火山引擎鉴权，不保存到文件或聊天。关闭任务后清除。</small><label><input id="auto" type="checkbox" checked>短音频校验成功后，自动制作第一期</label><button id="pilot" type="submit">使用黑猫音色，开始配音</button></form>
<section id="listen" hidden><h2>先确认这段声音</h2><audio id="audio" controls preload="none"></audio><label><input id="heard" type="checkbox">我已试听，声音和术语发音合适</label><button id="full">生成完整第一期</button><button class="secondary" id="cancel">仅保留试听</button></section>
<section id="done" hidden><h2>有声版已导出</h2><video id="final" controls playsinline preload="metadata"></video><a id="download" class="button" download="第一期_咪仔2.0.mp4">保存有声视频</a><a id="srt" download="第一期_咪仔2.0.srt">字幕文件</a><p class="muted">请复听全片并确认发布范围，按平台要求标识AI生成配音。</p></section>
<section><h2>已完成的无配音预览</h2><video id="preview" controls playsinline preload="metadata"></video><p class="muted">画面为原创操作示意。来源：Karpathy《How I use LLMs》，2025年2月发布。此预览的阅读时间尚未对齐实际配音。</p></section>
<p class="muted">只使用你已开通的2.0服务；试听和完整稿各一次，缓存命中会复用音频。不购买服务、不自动重试。</p></main>
<script>const token=new URLSearchParams(location.search).get('token');const url=(p)=>'/'+p+'?token='+encodeURIComponent(token);const $=id=>document.getElementById(id);let pilotSet=false,finalSet=false;const text={awaiting_local_key:'请在本地填写 Key，开始试听。',pilot_running:'正在生成试听，请稍候。',pilot_ready:'试听已生成。请播放并确认声音。',full_narration_running:'正在生成完整配音。',rendering:'正在对齐字幕并渲染新视频。',complete:'有声版已生成。原有文件已保留。',stopped:'已停止，保留试听与无配音预览。',error:'流程已停止，已有素材保留。'};async function post(action,data={}){let r=await fetch(url(action),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let d=await r.json();if(!r.ok)throw Error(d.code||'操作未完成');return d;}async function poll(){try{let r=await fetch(url('status'),{cache:'no-store'});let s=await r.json();$('status').textContent=(text[s.status]||s.status)+(s.error_code?'\n错误代码：'+s.error_code:'');$('status').className=s.status==='error'?'error':'';$('keyform').hidden=s.status!=='awaiting_local_key';$('listen').hidden=s.status!=='pilot_ready';if(s.status==='pilot_ready'&&!pilotSet){$('audio').src=url('pilot.wav');pilotSet=true;}if(s.status==='complete'&&!finalSet){$('done').hidden=false;$('final').src=url('final.mp4');$('download').href=url('final.mp4');$('srt').href=url('captions.srt');finalSet=true;}}catch(e){$('status').textContent='本地页面暂时无法连接；不要重复发起合成。';}}$('preview').src=url('preview.mp4');$('keyform').onsubmit=async e=>{e.preventDefault();$('pilot').disabled=true;let key=$('key').value;try{await post('pilot',{key,auto_after_probe:$('auto').checked});$('key').value='';}catch(e){$('status').textContent=e.message;}finally{key='';$('pilot').disabled=false;}await poll();};$('full').onclick=async()=>{if(!$('heard').checked){$('status').textContent='请先试听，并勾选确认。';$('heard').focus();return;}$('full').disabled=true;try{await post('full',{heard:true});}catch(e){$('status').textContent=e.message;$('full').disabled=false;}await poll();};$('cancel').onclick=async()=>{await post('cancel');await poll();};poll();setInterval(poll,1800);</script></html>'''


def make_handler(job,token,page=PAGE):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def valid(self):
            host=self.headers.get('Host','');expected='127.0.0.1:'+str(self.server.server_port)
            provided=parse_qs(urlsplit(self.path).query).get('token',[''])[0]
            return host==expected and hmac.compare_digest(provided,token)
        def reply(self,code,data,kind='application/json'):
            raw=json.dumps(data,ensure_ascii=False).encode() if kind=='application/json' else data
            self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; media-src 'self'; frame-ancestors 'none'; form-action 'self'")
            self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            if not self.valid():self.reply(403,{'code':'local_session_required'});return
            route=urlsplit(self.path).path.strip('/')
            if not route:self.reply(200,page.encode(),'text/html; charset=utf-8')
            elif route=='status':self.reply(200,job.state)
            elif route in job.files:
                path=job.files[route];kind='video/mp4' if path.suffix=='.mp4' else 'audio/wav' if path.suffix=='.wav' else 'text/plain; charset=utf-8'
                self.reply(200,path.read_bytes(),kind)
            else:self.reply(404,{'code':'not_found'})
        def do_POST(self):
            origin=self.headers.get('Origin','')
            if not self.valid() or origin!='http://127.0.0.1:'+str(self.server.server_port):self.reply(403,{'code':'local_origin_required'});return
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=12000:raise TTSError('invalid_request_size')
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):raise TTSError('invalid_request')
                job.submit(urlsplit(self.path).path.strip('/'),data);data.clear();self.reply(202,{'status':'accepted'})
            except TTSError as e:self.reply(409,{'code':e.code})
            except Exception:self.reply(400,{'code':'invalid_request'})
    return Handler


def main():
    token=secrets.token_urlsafe(32);job=Production();server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(job,token))
    url='http://127.0.0.1:'+str(server.server_port)+'/?token='+token
    control=REPO/'private/karpathy-local-session.json';control.write_text(json.dumps({'url':url,'pid':os.getpid()}));control.chmod(0o600)
    print(json.dumps({'local_url':url,'api_key_saved':False},ensure_ascii=False),flush=True)
    # A key awaiting pilot acceptance expires in memory, with no retry.
    def expiry():
        while True:
            time.sleep(20)
            if job.state['status']=='pilot_ready' and time.monotonic()-job.last_activity>1200:
                os.environ.pop(KEY_ENV,None);job.update('stopped',reason='local_session_expired');return
    threading.Thread(target=expiry,daemon=True).start()
    server.serve_forever()

if __name__=='__main__':main()
