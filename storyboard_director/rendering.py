"""Independent silent-shot cache + one original narration track. No TTS calls."""
import copy, json, os, resource, shutil, subprocess, time, uuid
from pathlib import Path
from PIL import Image
from tts2_extension.client import FF, FP
from motion_templates import Templates, theme
from .planning import approved, validate
from .project import digest, save
import hashlib

def probe(path):
    return json.loads(subprocess.check_output([FP,'-v','error','-show_streams','-show_format','-of','json',str(path)]))

def safe_env():return {k:v for k,v in os.environ.items() if k!='VOLCENGINE_TTS_API_KEY'}

def palette(project):return theme(project.root/'theme.json') if (project.root/'theme.json').exists() else theme()

def shot_key(board,shot,t):
    visual={k:v for k,v in shot.items() if k not in ['status','review_status','locked','selection_reason','relevance_score','thumbnail_url','video_url']}
    asset=shot.get('local_asset_path')
    content_hash=digest(asset) if asset and Path(asset).is_file() else 'missing'
    cues=[{'start':c['start']-shot['start_time'],'end':c['end']-shot['start_time'],'text':c['text']} for c in board['cues'] if c['id'] in shot['cue_ids']]
    data={'renderer':'pillow-director-1.2','visual':visual,'cues':cues,'theme':t,'asset_hash':content_hash,'canvas':[board['width'],board['height'],board['fps']],'title':board['title'],'label':board.get('preview_label')}
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]

def checked_asset(project,shot):
    path=shot.get('local_asset_path')
    if not path:return
    asset=next((a for a in project.assets if a.get('asset_id')==shot['asset_id']),None)
    if not asset or not approved(asset) or Path(asset['local_path']).resolve()!=Path(path).resolve():raise ValueError('unapproved_asset')
    if shot.get('source_url')!=asset.get('source_url'):raise ValueError('source_provenance_mismatch')
    if not Path(path).is_file() or not asset.get('sha256') or digest(path)!=asset['sha256']:raise ValueError('asset_missing_or_changed')
    if shot['asset_type']=='video':
        meta=probe(path)
        if float(meta['format']['duration'])+1/30<shot['source_out']:raise ValueError('source_clip_too_short')
        crop=shot.get('source_crop')
        if crop:
            v=next(x for x in meta['streams'] if x['codec_type']=='video')
            if len(crop)!=4 or any(type(x) is not int for x in crop) or min(crop[:2])<0 or min(crop[2:])<=0 or crop[0]+crop[2]>v['width'] or crop[1]+crop[3]>v['height']:raise ValueError('source_crop_out_of_bounds')

def thumbnail(project,shot):
    t=palette(project);key=shot_key(project.board,shot,t);target=project.root/'shots'/(shot['shot_id']+'-'+key+'.jpg')
    if not target.exists():
        local=copy.deepcopy(shot)
        try:checked_asset(project,local)
        except Exception:local.update(local_asset_path=None,source_url=None,template_id=local['fallback']['template_id'])
        vf=None
        if local['asset_type']=='video' and local.get('local_asset_path'):
            import io
            raw=subprocess.check_output([FF,'-v','error','-ss',str(local['source_in']+min(local['duration']*.5,1)),'-i',local['local_asset_path'],'-frames:v','1','-f','image2pipe','-c:v','png','pipe:1'],stderr=subprocess.DEVNULL,env=safe_env())
            vf=Image.open(io.BytesIO(raw)).convert('RGB')
            if local.get('source_crop'):
                x,y,w,h=local['source_crop'];vf=vf.crop((x,y,x+w,y+h))
        try:image=Templates(t).frame(project.board,local,min(local['duration']*.7,2),vf)
        except Exception:
            local.update(local_asset_path=None,template_id='T12');image=Templates(t).frame(project.board,local,0,static=True)
        image.thumbnail((324,576));image.save(target,quality=90)
    return target

def render_shot(project,shot,force_failure=False,burn_captions=True):
    b=project.board;t=palette(project);key=shot_key(b,shot,t)+('-failure-test' if force_failure else '')
    if not burn_captions:b=copy.deepcopy(b);b['cues']=[];key+='-no-captions'
    target=project.root/'shots'/(shot['shot_id']+'-'+key+'.mp4');receipt=target.with_suffix('.json')
    if target.exists() and receipt.exists():
        d=json.loads(receipt.read_text())
        if digest(target)==d['sha256']:return {**d,'cache_hit':True}
        raise ValueError('shot_cache_integrity_failed')
    start=time.monotonic();local=copy.deepcopy(shot);fallback=None;reader=None;encoder=None
    try:
        checked_asset(project,local)
        if force_failure:raise ValueError('injected_shot_failure')
    except Exception as error:
        fallback=str(error) if isinstance(error,ValueError) else type(error).__name__
        local.update(local_asset_path=None,source_url=None,asset_type='original_graphic',template_id=shot['fallback']['template_id'],source_in=None,source_out=None)
    width,height=b['width'],b['height'];fps=b['fps'];count=round(local['duration']*fps)
    if width*16!=height*9 or width%2 or height%2:raise ValueError('current_renderer_requires_even_9_16_canvas')
    partial=target.with_suffix('.partial.mp4');partial.unlink(missing_ok=True)
    logs=target.with_suffix('.log');decoder_log=target.with_suffix('.source.log')
    paint=Templates(t)
    try:
        with logs.open('wb') as log,decoder_log.open('wb') as dl:
            if local['asset_type']=='video':
                crop=local.get('source_crop');prefix=f'crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]},' if crop else ''
                command=[FF,'-v','error','-nostdin','-ss',str(local['source_in']),'-i',local['local_asset_path'],'-t',str(local['duration']),'-an','-vf',prefix+f'scale=800:450:force_original_aspect_ratio=decrease,pad=800:450:(ow-iw)/2:(oh-ih)/2:color=0xF2EDE4,fps={fps}','-f','rawvideo','-pix_fmt','rgb24','pipe:1']
                reader=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=dl,env=safe_env())
            command=[FF,'-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-framerate',str(fps),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','3','-frames:v',str(count),str(partial)]
            encoder=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,env=safe_env())
            for n in range(count):
                vf=None
                if reader:
                    raw=reader.stdout.read(800*450*3)
                    if len(raw)!=800*450*3:
                        fallback='source_video_decode_incomplete';reader.kill();reader.wait();reader.stdout.close();reader=None
                        local.update(local_asset_path=None,asset_type='original_graphic',template_id='T12')
                    else:vf=Image.frombytes('RGB',(800,450),raw)
                try:frame=paint.frame(b,local,n/fps,vf)
                except Exception as error:
                    fallback='scene_frame_'+type(error).__name__;local.update(local_asset_path=None,asset_type='original_graphic',template_id='T12')
                    frame=paint.frame(b,local,n/fps,static=True)
                if (width,height)!=(1080,1920):frame=frame.resize((width,height),Image.Resampling.LANCZOS)
                encoder.stdin.write(frame.tobytes())
            encoder.stdin.close()
            if encoder.wait(timeout=90):raise ValueError('shot_encoder_failed')
            if reader:
                reader.stdout.close()
                # Decoder may still have frames from an imprecise source end.
                if reader.poll() is None:reader.terminate();reader.wait(timeout=10)
        info=probe(partial)
        if any(s['codec_type']=='audio' for s in info['streams']) or abs(float(info['format']['duration'])-local['duration'])>1/fps+.001:raise ValueError('shot_clock_or_stream_mismatch')
        partial.rename(target)
        result={'shot_id':shot['shot_id'],'file':str(target),'cache_key':key,'sha256':digest(target),'duration':local['duration'],'frames':count,'cache_hit':False,'fallback':fallback,'engine':'existing_Pillow_FFmpeg','elapsed_seconds':round(time.monotonic()-start,3)}
        save(receipt,result);thumbnail(project,local)
        save(project.root/'motion_sources'/(shot['shot_id']+'-'+key+'.json'),{'shot':local,'theme':t,'renderer':'motion_templates.Templates','source_asset_sha256':digest(local['local_asset_path']) if local.get('local_asset_path') else None})
        return result
    finally:
        for p in [reader,encoder]:
            if p is not None and p.poll() is None:p.kill();p.wait()
        if partial.exists():partial.unlink()

def srt(board):
    from tts_extension.timing import _stamp
    return '\n'.join(f"{i+1}\n{_stamp(c['start'])} --> {_stamp(c['end'])}\n{c['text']}\n" for i,c in enumerate(board['cues']))

def render_all(project,force_failure_shot=None):
    validate(project.board);started=time.monotonic();run=project.root/'renders'/('run-'+uuid.uuid4().hex[:10]);run.mkdir()
    report={'status':'running','engine':'existing_Pillow_FFmpeg','run':str(run),'paid_api_calls':0,'shots':[]}
    save(run/'render_log.json',report)
    try:
        for shot in project.board['shots']:
            entry=render_shot(project,shot,force_failure_shot==shot['shot_id']);report['shots'].append(entry);save(run/'render_log.json',report)
        listing=run/'concat.txt'
        # Paths come only from this project's hashed outputs. Quote for ffconcat.
        listing.write_text(''.join("file '"+e['file'].replace("'","'\\''")+"'\n" for e in report['shots']))
        silent=run/'silent.mp4';final=run/'final.mp4';log=run/'ffmpeg.log';b=project.board
        with log.open('wb') as err:
            subprocess.run([FF,'-v','error','-nostdin','-n','-f','concat','-safe','0','-i',str(listing),'-c','copy',str(silent)],check=True,stderr=err,env=safe_env())
            audio=b.get('audio',{});src=audio.get('src');command=[FF,'-v','error','-nostdin','-n','-i',str(silent)]
            if src:
                if not Path(src).is_file():raise ValueError('original_audio_missing')
                command+=['-ss',str(audio.get('source_start',0)),'-i',src,'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','160k','-ar','48000','-af','apad']
            else:command+=['-map','0:v:0','-an']
            command+=['-c:v','copy','-t',str(b['duration']),'-movflags','+faststart','-metadata','comment=AI配音；分镜导演工程预览；素材来源见source_manifest.json',str(final)]
            subprocess.run(command,check=True,stderr=err,env=safe_env())
            subprocess.run([FF,'-v','error','-i',str(final),'-f','null','-'],check=True,stderr=err,env=safe_env())
        meta=probe(final);streams=meta['streams'];a=[s for s in streams if s['codec_type']=='audio'];v=next(s for s in streams if s['codec_type']=='video')
        if len(a)!=int(bool(src)) or (v['width'],v['height'])!=(b['width'],b['height']) or abs(float(meta['format']['duration'])-b['duration'])>.08:raise ValueError('final_validation_failed')
        save(run/'storyboard.json',b);shutil.copy2(project.root/'storyboard.md',run/'storyboard.md');save(run/'subtitles.srt',srt(b));save(project.root/'subtitles/captions.srt',srt(b))
        save(run/'source_manifest.json',{'assets':project.assets,'audio':{'src':src,'sha256':digest(src) if src else None,'source_start':audio.get('source_start',0),'speed':1}})
        report.update(status='complete',video=str(final),duration=b['duration'],frames=round(b['duration']*b['fps']),audio_tracks=len(a),subtitles_burned_once=True,full_decode='passed',elapsed_seconds=round(time.monotonic()-started,3),python_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,resource_scope='current Python process, not entire process tree')
        save(run/'render_log.json',report);save(project.root/'render_log.json',report)
        # Independent assets remain content-addressed; export only approved material.
        for name in ['shots','screenshots','source_assets','video_clips','motion_assets','motion_sources','audio','subtitles']:(run/name).mkdir(exist_ok=True)
        for e in report['shots']:shutil.copy2(e['file'],run/'shots'/Path(e['file']).name)
        for shot in b['shots']:
            clean=render_shot(project,shot,burn_captions=False)
            shutil.copy2(clean['file'],run/'motion_assets'/Path(clean['file']).name)
        for f in (project.root/'motion_sources').glob('*.json'):shutil.copy2(f,run/'motion_sources'/f.name)
        for asset in project.assets:
            if approved(asset) and Path(asset['local_path']).is_file() and digest(asset['local_path'])==asset.get('sha256'):
                destination='source_assets' if asset['asset_type']=='video' else 'screenshots'
                shutil.copy2(asset['local_path'],run/destination/(asset['asset_id']+Path(asset['local_path']).suffix))
                if asset['asset_type']=='video':
                    from .assets import cut
                    for shot in b['shots']:
                        if shot['asset_id']==asset['asset_id']:cut(asset,run/'video_clips'/(shot['shot_id']+'-'+asset['asset_id']+'.mp4'),shot['source_in'],shot['source_out'])
        if src:
            subprocess.run([FF,'-v','error','-nostdin','-n','-ss',str(audio.get('source_start',0)),'-i',src,'-t',str(b['duration']),'-c:a','pcm_s16le','-ar','48000',str(run/'audio/narration.wav')],check=True,capture_output=True,env=safe_env())
        report['elapsed_seconds']=round(time.monotonic()-started,3);save(run/'render_log.json',report);save(project.root/'render_log.json',report)
        save(project.root/'latest_export.json',report);return report
    except Exception as e:
        report.update(status='failed_original_preserved',error_code=str(e) if isinstance(e,ValueError) else type(e).__name__,elapsed_seconds=round(time.monotonic()-started,3));save(run/'render_log.json',report);raise

def optional_existing(source,task,timeline,enabled=False):
    """Drop-in after old renderer. On any failure return the old file unchanged."""
    if not enabled:return {'status':'disabled','video':str(source)}
    try:
        from .project import Project
        root=Path(task)/'09_Storyboard'/('director-'+uuid.uuid4().hex[:8])
        p=Project.create(root,timeline,Path(task).name);result=render_all(p)
        return {'status':'enhanced','video':result['video'],'project':str(root)}
    except Exception as e:return {'status':'fallback_original','video':str(source),'error_code':str(e) if isinstance(e,ValueError) else type(e).__name__}
