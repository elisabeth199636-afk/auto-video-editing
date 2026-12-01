"""Episode 2 uses the existing 2.0 client and secure local key form."""
import json,math,os,secrets,subprocess,threading,time
from pathlib import Path
from http.server import ThreadingHTTPServer
from episode_production.voice_server import Production as BaseProduction,make_handler,verify,PAGE as BASE_PAGE,REPO
from tts2_extension.client import Client,KEY_ENV,FF,FP
from tts2_extension.run import copy_audio
from tts_extension.client import TTSError
from .content import TASK,SETTINGS,PARAGRAPHS,save
from .render import Renderer,official_timeline,srt_text

PAGE=BASE_PAGE.replace('第一期','第二期').replace('EPISODE 01','EPISODE 02').replace('AI总说套话？<br>先把这三件事说清楚','别只和AI聊天<br>给它选对工具').replace('试听和完整稿各一次','优先复用已验证的同音色试听缓存；新文稿合成一次').replace('竖屏中文解说<br>','竖屏中文解说 · 约2–3分钟<br>')

def preflight():
    facts=json.loads((TASK/'01_Sources/facts.json').read_text())
    manifest=json.loads((TASK/'manifest.json').read_text())
    if facts.get('core_verified') is not True:raise TTSError('unverified_source')
    if manifest.get('public_footage_gate')!='original_only_passed':raise TTSError('unapproved_source_media')
    if (TASK/'07_Audio/narration.txt').read_text().strip()!='\n\n'.join(PARAGRAPHS):raise TTSError('script_preflight_mismatch')

def add_cover(source,target,voiced=True):
    if target.exists():raise FileExistsError('Existing outputs protected')
    data=json.loads(subprocess.check_output([FP,'-v','error','-show_entries','format=duration','-of','json',str(source)]))
    seconds=float(data['format']['duration'])+1
    cover=TASK/'10_Output/封面_深色方法论_第02期_1080x1920.png'
    partial=target.with_name(target.stem+'.partial.mp4')
    if partial.exists():raise FileExistsError('Partial output requires review')
    filters='[0:v]format=yuv420p,setsar=1,setpts=PTS-STARTPTS[v0];[1:v]setsar=1,setpts=PTS-STARTPTS[v1];[v0][v1]concat=n=2:v=1:a=0[v]'
    if voiced:filters+=';[1:a]adelay=1000:all=1[a]'
    command=[FF,'-hide_banner','-loglevel','error','-nostdin','-n','-loop','1','-framerate','30','-t','1','-i',str(cover),'-i',str(source),'-filter_complex',filters,'-map','[v]']
    command+=['-map','[a]','-c:a','aac','-b:a','160k','-ar','48000'] if voiced else ['-an']
    command+=['-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','4','-r','30','-t',str(seconds),'-movflags','+faststart',str(partial)]
    started=time.monotonic()
    with (target.parent/(target.stem+'-cover-render.log')).open('x') as log:
        subprocess.run(command,stderr=log,check=True)
    partial.rename(target)
    return {'duration':seconds,'elapsed_seconds':round(time.monotonic()-started,3)}

def offset_timeline(timeline,seconds=1):
    """Shift every exported clock, including nested words, for a cover intro."""
    result=json.loads(json.dumps(timeline))
    def shift_event(event):
        for key in ['start','end']:
            if key in event:event[key]+=seconds
        for key in ['startFrame','endFrame']:
            if key in event:event[key]+=round(seconds*30)
        for word in event.get('words',[]):shift_event(word)
    for event in result['scenes']+result['cues']:shift_event(event)
    result.update(duration=timeline['duration']+seconds,durationInFrames=timeline['durationInFrames']+round(seconds*30),coverSeconds=seconds,contentOffsetSeconds=seconds)
    if 'audio' in result:result['audio']['startAtFrame']=round(seconds*30)
    return result

class Production(BaseProduction):
    def __init__(self):
        preflight();self.lock=threading.Lock();self.state={'status':'awaiting_local_key','episode':2,'voice':'黑猫侦探社咪仔2.0','speaker':SETTINGS.speaker,'api_key_saved':False,'paid_services_purchased':False}
        self.client=Client(REPO/'private/tts2-cache',SETTINGS);self.last_activity=time.monotonic()
        self.audio_root=TASK/'07_Audio'/('咪仔2.0-'+time.strftime('%Y%m%d-%H%M%S'))
        self.files={'preview.mp4':TASK/'10_Output/01_第二期_无配音预览.mp4'}
        self.auto_after_probe=False;self.pilot_human_listened=False

    def update(self,status,**fields):
        self.state.update(status=status,**fields);save(TASK/'07_Audio/配音执行状态.json',self.state)
        print(json.dumps({'episode':2,'status':status},ensure_ascii=False),flush=True)

    def full(self):
        try:
            preflight();text=(TASK/'07_Audio/narration.txt').read_text().strip()
            result=self.client.synthesize(text);os.environ.pop(KEY_ENV,None)
            copy_audio(result,self.audio_root/'完整配音')
            words=json.loads((result['directory']/'words.json').read_text())
            timeline,_=official_timeline(words,result['metadata']['duration_seconds'])
            timeline['audio']={'src':str(self.audio_root/'完整配音/audio.wav'),'speed':1,'singleTrack':True}
            save(self.audio_root/'pilot-acceptance.json',{'heard':self.pilot_human_listened,'technical_validation':'passed','live':True,'speaker':SETTINGS.speaker,'automatic_continuation_selected':self.auto_after_probe})
            save(TASK/'08_Subtitles/第二期_咪仔2.0_实际配音.srt',srt_text(timeline))
            save(TASK/'09_Storyboard/第二期_咪仔2.0_实际时间轴.json',timeline)
            self.update('rendering',full_audio=str(self.audio_root/'完整配音/audio.wav'),audio_seconds=timeline['audioDurationSeconds'],duration=timeline['duration'],cache_hit=result['cache_hit'])
            renderer=Renderer(timeline,True);target=TASK/'10_Output/02_第二期_咪仔2.0_有声版.mp4'
            try:report=renderer.encode(target,self.audio_root/'完整配音/audio.wav')
            except Exception:
                target=TASK/'10_Output/02_第二期_咪仔2.0_静态回退版.mp4'
                report=renderer.encode(target,self.audio_root/'完整配音/audio.wav',mode='basic')
            try:
                from storyboard_director.integration import after_render
                target=after_render(target,TASK,timeline)
            except Exception:
                save(TASK/'09_Storyboard/director-hook-error.json',{'status':'fallback_original','error_code':'director_import_or_hook_failed'})
            quality=verify(target,timeline['duration'],True)
            quality.update(tail_padding_seconds=timeline['duration']-timeline['audioDurationSeconds'],full_human_listening='pending',original_source_footage_used=False)
            covered=TASK/'10_Output/03_第二期_咪仔2.0_深色封面.mp4'
            cover_report=add_cover(target,covered)
            cover_quality=verify(covered,timeline['duration']+1,True)
            save(TASK/'08_Subtitles/第二期_咪仔2.0_含封面.srt',srt_text(timeline,1))
            covered_timeline=offset_timeline(timeline)
            save(TASK/'09_Storyboard/第二期_含封面时间轴.json',covered_timeline)
            renderer.previews()
            save(TASK/'10_Output/voice-render-report.json',{'body':report,'cover':cover_report})
            save(TASK/'10_Output/voice-quality-report.json',{'body':quality,'with_cover':cover_quality,'word_alignment':'official','aigc_watermark':{'audible_requested':result['metadata']['watermark_requested'],'implicit_metadata_requested':True,'provider_audio_preserved':True,'final_watermark_forensics':'not_performed'}})
            save(TASK/'visual_review.txt','九个场景采用统一字体、留白与颜色；字幕独占1395–1603区域。数据算例120+80+50=250为测试数据；无第三方视频或截图。原版、增强版、含封面版分别保留。字幕来自官方字词时间戳，含封面SRT整体顺延1秒。已验证完整MP4可解码、1080×1920、30fps、单音轨。全片人工试听与各平台预览仍待发布前检查。\n')
            self.files['final.mp4']=covered;self.files['captions.srt']=TASK/'08_Subtitles/第二期_咪仔2.0_含封面.srt'
            manifest=json.loads((TASK/'manifest.json').read_text());manifest['voice_gate']='technical_pilot_checked_audio_generated_full_listening_pending'
            manifest['assets'].append({'asset_id':'TTS-MIZAI-02','title':'第二集咪仔2.0中文原创解说','source_url':'https://docs.volcengine.com/docs/doubao-voice/tone-list-3?lang=zh','publisher':'Volcengine Doubao 2.0','published_at':'2026-12-01','accessed_at':'2026-12-01','local_path':str((self.audio_root/'完整配音/provider.mp3').relative_to(TASK)),'license_type':'generated using user subscribed service; account terms apply','commercial_use_allowed':None,'attribution_required':None,'permission_verified':False,'usage_status':'pending_review','related_scene':'all','suggested_start_time':1,'suggested_end_time':timeline['audioDurationSeconds']+1,'fallback_asset':'silent preview','notes':'可听节奏标识请求：'+str(result['metadata']['watermark_requested'])+'；隐式元数据标识请求开启；持续显示AI生成配音；未代替用户审阅账户条款。'})
            save(TASK/'manifest.json',manifest)
            self.update('complete',video=str(covered),srt=str(self.files['captions.srt']),quality=str(TASK/'10_Output/voice-quality-report.json'),full_listening_pending=True)
        except Exception as e:self.failed(e)

def main():
    token=secrets.token_urlsafe(32);job=Production();server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(job,token,PAGE))
    url='http://127.0.0.1:'+str(server.server_port)+'/?token='+token
    control=REPO/'private/karpathy-episode2-local-session.json';control.write_text(json.dumps({'url':url,'pid':os.getpid()}));control.chmod(0o600)
    job.update('awaiting_local_key');print(json.dumps({'local_url':url,'api_key_saved':False},ensure_ascii=False),flush=True)
    def expiry():
        while True:
            time.sleep(20)
            if job.state['status']=='pilot_ready' and time.monotonic()-job.last_activity>1200:
                os.environ.pop(KEY_ENV,None);job.update('stopped',reason='local_session_expired');return
    threading.Thread(target=expiry,daemon=True).start();server.serve_forever()

if __name__=='__main__':main()
