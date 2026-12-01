"""Private local key prompt -> pilot listening -> existing video voiceover."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from tts_extension.client import TTSError, digest, canonical, write_json
from .client import Client, Settings, KEY_ENV
from .timeline import make_timeline
from .video import VoicedRenderer, verify_video

from local_runtime import WORKSPACE as ROOT
TASK=ROOT/'outputs/2026-11-24_Anthropic_IPO'
REPO=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'outputs/AutoClip-豆包TTS2'
PILOT='Claude这么火，为什么母公司上市不到一周，就破发了？发行价八十三美元，报道时只有八十二点七八美元。这是一段人工智能配音试听。'


def dialog(script):
    # Secret stdout is captured solely inside this process, never forwarded to
    # terminal, the agent, log files, shell arguments or persistent storage.
    p=subprocess.run(['/usr/bin/osascript','-e',script],capture_output=True,text=True)
    if p.returncode:return None
    return p.stdout.rstrip('\n')


def key_prompt():
    return dialog('text returned of (display dialog "请粘贴火山引擎「豆包语音」控制台的 API Key。\\n\\n本窗口隐藏输入，Key仅保留在本次程序内存中，不写入文件或聊天。\\n将使用已开通的语音合成2.0生成约15秒试听，不购买任何服务。" default answer "" with hidden answer buttons {"取消", "开始15秒试听"} default button "开始15秒试听" cancel button "取消" with title "AutoClip · 豆包2.0配音")')


def accept_pilot():
    result=dialog('button returned of (display dialog "约15秒试听已播放。\\n\\n请确认：声音清晰，Claude及金额发音可接受，末尾AI音频标识正常。\\n\\n继续后，将用同一音色合成完整文稿，并自动对齐字幕和重新导出视频。已有视频保留。" buttons {"仅保留试听", "满意，继续完整配音"} default button "满意，继续完整配音" cancel button "仅保留试听" with title "AutoClip · 试听确认")')
    return result=='满意，继续完整配音'


def tell(message):
    # All callers provide fixed non-secret, non-provider text.
    return dialog('display dialog '+json.dumps(message,ensure_ascii=False)+' buttons {"好"} default button "好" with title "AutoClip · 豆包2.0配音"')


def copy_audio(result,directory):
    directory.mkdir(parents=True,exist_ok=False)
    for name in ['provider.mp3','audio.wav','words.json','alignment.json','narration.txt','metadata.json']:
        shutil.copy2(result['directory']/name,directory/name)


def optional_voiceover(text,legacy,mode='basic',cache=None,settings=None,transport=None):
    """Opt-in boundary for existing callers. Legacy is the unchanged default."""
    if mode=='basic':return legacy()
    if mode!='doubao2':raise TTSError('unknown_voiceover_mode')
    try:
        return Client(cache or REPO/'private/tts2-cache',settings,transport).synthesize(text)
    except Exception:
        return legacy()


def run(args):
    CONTROL.mkdir(parents=True,exist_ok=True)
    task=args.task.resolve(); settings=Settings(speed=args.speed,volume=args.volume,pitch=args.pitch,
        instruction=args.instruction,speaker=args.speaker)
    run_id=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:5]
    state_file=CONTROL/'当前执行状态.json'
    run_root=task/'07_Audio'/('豆包2.0-'+run_id)
    state={'run_id':run_id,'provider':'doubao_seed_tts_2','speaker':settings.speaker,
        'api_key_saved':False,'original_videos_preserved':True,'pid':os.getpid()}

    def update(status,**fields):
        state.update(status=status,**fields);write_json(state_file,state)
        if run_root.exists():write_json(run_root/'执行状态.json',state)
        print(json.dumps({'status':status,'run_id':run_id},ensure_ascii=False),flush=True)

    try:
        # Preflight can run without any credential or billable request.
        initial=VoicedRenderer.__new__(VoicedRenderer)
        from news_production.render import EditorialRenderer
        base=EditorialRenderer(task);base.preflight(visual=True)
        paragraphs=[p.strip() for p in (task/'07_Audio/narration.txt').read_text().strip().split('\n\n') if p.strip()]
        if len(paragraphs)!=6:raise TTSError('six_scene_manuscript_required')
        text='\n\n'.join(paragraphs)
        protection={str(p):digest(p.read_bytes()) for p in (task/'10_Output').glob('*') if p.is_file()}
        client=Client(REPO/'private/tts2-cache',settings)
        if not os.environ.get(KEY_ENV,'').strip():
            if not args.interactive:
                raise TTSError('missing_api_key')
            update('waiting_for_local_hidden_key_input')
            key=key_prompt()
            if key is None or not key.strip():
                update('cancelled_before_api_call');return 0
            os.environ[KEY_ENV]=key.strip();key=None
        update('synthesizing_15_second_pilot')
        pilot=client.synthesize(PILOT)
        if pilot['metadata']['live'] is not True:raise TTSError('live_pilot_required')
        run_root.mkdir(parents=True,exist_ok=False)
        pilot_dir=run_root/'15秒试听';copy_audio(pilot,pilot_dir)
        write_json(run_root/'tts2-config.json',asdict(settings))
        update('pilot_ready',pilot_audio=str(pilot_dir/'audio.wav'),
            pilot_seconds=pilot['metadata']['duration_seconds'],pilot_cache_hit=pilot['cache_hit'])
        if not 8<=pilot['metadata']['duration_seconds']<=28:
            raise TTSError('pilot_duration_outside_expected_range')
        if not args.interactive:
            update('pilot_listening_required');return 0
        played=subprocess.run(['/usr/bin/afplay',str(pilot_dir/'audio.wav')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if played.returncode:raise TTSError('pilot_playback_failed')
        update('waiting_for_pilot_listening_confirmation')
        if not accept_pilot():
            update('pilot_saved_full_synthesis_not_started');return 0
        receipt={'accepted':True,'live':True,'heard_audio':True,'provider':'doubao_seed_tts_2',
            'settings_hash':digest(canonical(asdict(settings))),'cache_key':pilot['metadata']['cache_key']}
        write_json(run_root/'pilot-receipt.json',receipt)
        update('synthesizing_full_narration')
        result=client.synthesize(text)
        audio_dir=run_root/'完整配音';copy_audio(result,audio_dir)
        words=json.loads((audio_dir/'words.json').read_text())
        timeline,srt=make_timeline(paragraphs,words,result['metadata']['duration_seconds'])
        renderer=VoicedRenderer(task,timeline)
        timeline['graphicAnchors']=renderer.motion_points
        timeline['audio']={'src':str(audio_dir/'audio.wav'),'speed':1,'singleTrack':True}
        srt_path=task/'08_Subtitles'/('豆包2.0_实际配音对齐-'+run_id+'.srt')
        if srt_path.exists():raise TTSError('existing_subtitle_protected')
        srt_path.write_text(srt,encoding='utf-8')
        time_path=task/'09_Storyboard'/('豆包2.0_实际配音时间轴-'+run_id+'.json')
        write_json(time_path,timeline)
        update('rendering_voiced_video',full_audio=str(audio_dir/'audio.wav'),srt=str(srt_path),
            timeline=str(time_path),full_cache_hit=result['cache_hit'],audio_seconds=timeline['audioDurationSeconds'])
        render_dir=task/'10_Output'/('豆包2.0-'+run_id)
        video=renderer.render_video(render_dir,audio_dir/'audio.wav')
        update('checking_voiced_video',video=str(video))
        report=verify_video(video,timeline,render_dir)
        for name,sha in protection.items():
            if digest(Path(name).read_bytes())!=sha:raise TTSError('original_export_changed')
        assets={'schema':'autoclip-tts2-voice-assets-1','assets':[{
            'asset_id':'TTS2-'+run_id,'title':'悠悠君子2.0原创文稿配音',
            'source_url':'https://docs.volcengine.com/docs/doubao-voice/tone-list-3?lang=zh',
            'publisher':'Volcengine Doubao TTS 2.0','local_path':str(audio_dir/'provider.mp3'),
            'license_type':'AI generated via user subscribed service; subject to account service terms',
            'commercial_use_allowed':None,'permission_verified':False,'usage_status':'pending_review',
            'attribution_required':None,'notes':'源画面沿用已核验原创素材；需按账号服务条款确认配音的发布范围，未伪称已审阅用户合同。AI节奏标识保留，画面全程标注AI生成配音。'}]}
        write_json(run_root/'voice-manifest.json',assets)
        write_json(render_dir/'visual_review.json',{'existing_facts_and_footage_gate':'passed',
            'caption_timing':'official word timestamps','data_graphic_cues':'official phrase start times',
            'single_caption_layer':True,'ai_label_visible':True,'existing_videos_preserved':True,
            'full_audio_listening':'pending user review','target_duration_met':timeline['targetDurationMet']})
        for scene in timeline['scenes']:
            t=min(scene['end']-.1,scene['start']+1)
            renderer.frame(t).save(render_dir/f'核对画面-{scene["scene"]}.png')
        update('completed_pending_full_listening_and_service_terms_review',video=str(video),
            audio=str(audio_dir/'audio.wav'),duration=timeline['duration'],quality=str(render_dir/'quality-report.json'),
            paid_service_purchased=False,commercial_release_requires_service_terms_review=True)
        if args.interactive:
            tell('配音视频已生成，原有视频已保留。\n接下来会打开新视频和输出文件夹。请复听完整旁白，尤其是英文名称与金额；公开发布范围按你的火山账号服务条款确认。')
            subprocess.Popen(['/usr/bin/open',str(video)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            subprocess.Popen(['/usr/bin/open',str(render_dir)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return 0
    except TTSError as error:
        update('stopped_original_video_preserved',error_code=error.code,
            automatic_retry=False,reason='No alternate paid provider called; existing silent export remains available')
        if args.interactive:
            messages={'http_401':'API Key鉴权失败，请确认来自豆包语音控制台。',
                'http_403':'当前Key没有相应服务或音色权限，请检查是否属于已开通的项目。',
                'previous_attempt_requires_explicit_retry_review':'此前存在失败或未完成的请求。为避免重复计费，已停止自动重试；请把状态提示告诉我。',
                'official_subtitle_text_does_not_match_manuscript':'音频已保留，但官方字幕与文稿不一致。已停止导出，需核对后继续。'}
            tell(messages.get(error.code,'配音流程暂时停止，原有视频和已成功生成的素材已保留。')+'\n错误代码：'+error.code+'\n不需要把API Key发到聊天中。')
        return 2
    except Exception:
        update('stopped_original_video_preserved',error_code='local_processing_failed',automatic_retry=False)
        if args.interactive:tell('本地处理未完成，原有视频和已成功生成的素材已保留。请将「当前执行状态.json」的状态告诉我，不要发送API Key。')
        return 2
    finally:
        os.environ.pop(KEY_ENV,None)


def main():
    p=argparse.ArgumentParser(description='已开通豆包2.0：本地输入Key、试听并给现有视频配音。')
    p.add_argument('--interactive',action='store_true');p.add_argument('--task',type=Path,default=TASK)
    p.add_argument('--speed',type=float,default=1.08);p.add_argument('--volume',type=float,default=1)
    p.add_argument('--pitch',type=int,default=0)
    p.add_argument('--speaker',default=Settings().speaker);p.add_argument('--instruction',default=Settings().instruction)
    args=p.parse_args()
    return run(args)


if __name__=='__main__':raise SystemExit(main())
