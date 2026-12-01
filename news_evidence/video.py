"""Automatic postprocessor fallback; copies original audio packets unchanged."""
import json,resource,subprocess,time,uuid,sys
from fractions import Fraction
from pathlib import Path
from PIL import Image
from news_production.render import FF,FP
from .integration import Enhancer
from .store import write

def probe(path):
    return json.loads(subprocess.check_output([FP,'-v','error','-show_entries','format=duration:stream=codec_type,width,height,avg_frame_rate,start_time,duration','-of','json',str(path)],stderr=subprocess.DEVNULL))

def audio_hash(path,index=0):
    return subprocess.check_output([FF,'-v','error','-i',str(path),'-map',f'0:a:{index}','-c:a','copy','-f','hash','-hash','sha256','-'],stderr=subprocess.DEVNULL).decode().strip()

def enhance_video(source,target,store,bindings,enabled=False,release=True,tokens=None):
    source=Path(source);target=Path(target)
    if not enabled:return {'status':'disabled','video':str(source),'original_preserved':True}
    if target.exists():return {'status':'fallback_original','video':str(source),'error_code':'existing_output_protected','original_preserved':True}
    target.parent.mkdir(parents=True,exist_ok=True);run=uuid.uuid4().hex[:8]
    partial=target.with_name('.'+target.stem+'-'+run+'.mp4');decoder=encoder=None;start=time.monotonic();report={'original':str(source),'original_preserved':True}
    stage='probe'
    try:
        info=probe(source);v=next(s for s in info['streams'] if s['codec_type']=='video');audios=[s for s in info['streams'] if s['codec_type']=='audio']
        width,height=v['width'],v['height'];fps=Fraction(v['avg_frame_rate']);seconds=float(info['format']['duration'])
        engine=Enhancer(store,bindings,tokens,release)
        if abs(float(fps)-30)>.01:raise ValueError('only_validated_30fps_path_enabled')
        if width*1920!=height*1080:raise ValueError('unsupported_output_aspect')
        stage='decode_and_compose'
        decode_log=target.parent/(target.stem+'-'+run+'-decode.log');encode_log=target.parent/(target.stem+'-'+run+'-encode.log')
        with decode_log.open('xb') as dl,encode_log.open('xb') as el:
            decoder=subprocess.Popen([FF,'-v','error','-i',str(source),'-map','0:v:0','-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=dl)
            command=[FF,'-v','error','-nostdin','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-framerate',str(fps),'-i','pipe:0','-i',str(source),'-map','0:v:0','-map','1:a?','-map_metadata','1','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','4','-c:a','copy','-t',str(seconds),'-movflags','+faststart',str(partial)]
            encoder=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=el)
            count=0;frame_bytes=width*height*3
            while True:
                raw=decoder.stdout.read(frame_bytes)
                if not raw:break
                if len(raw)!=frame_bytes:raise ValueError('partial_decoded_frame')
                frame=Image.frombytes('RGB',(width,height),raw);frame=engine.apply(frame,count/float(fps))
                encoder.stdin.write(frame.tobytes());count+=1
            decoder.stdout.close();encoder.stdin.close()
            if decoder.wait(timeout=45) or encoder.wait(timeout=90):raise ValueError('ffmpeg_failed')
        if not engine.applied_scenes:raise ValueError('no_verified_scene_bindings')
        stage='verify_output'
        after=probe(partial);outv=next(s for s in after['streams'] if s['codec_type']=='video');outa=[s for s in after['streams'] if s['codec_type']=='audio']
        if len(audios)!=len(outa) or outv['width']!=width or outv['height']!=height or outv['avg_frame_rate']!=v['avg_frame_rate'] or abs(float(after['format']['duration'])-seconds)>.08:raise ValueError('output_stream_mismatch')
        preserved=all(audio_hash(source,i)==audio_hash(partial,i) and abs(float(a.get('start_time',0))-float(outa[i].get('start_time',0)))<.001 for i,a in enumerate(audios))
        if not preserved:raise ValueError('audio_packets_changed')
        subprocess.run([FF,'-v','error','-i',str(partial),'-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)
        partial.rename(target)
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report.update(status='enhanced',video=str(target),duration=seconds,frames=count,elapsed_seconds=round(time.monotonic()-start,3),audio_packets_unchanged=preserved,audio_tracks=len(outa),applied_scenes=sorted(engine.applied_scenes),fallback_scenes=sorted(engine.fallbacks),rights_fallbacks=engine.components.decisions,python_peak_rss_bytes=rss if sys.platform=='darwin' else rss*1024,resource_scope='current Python process; not entire process-tree peak',decode='passed')
    except Exception as error:
        report.update(status='fallback_original',video=str(source),failure_stage=stage,error_code=str(error) if isinstance(error,ValueError) else type(error).__name__,elapsed_seconds=round(time.monotonic()-start,3))
        store.log('module','enhancement_failed_original_preserved',error_type=type(error).__name__)
    finally:
        for p in [decoder,encoder]:
            if p is not None and p.poll() is None:p.kill();p.wait()
        if partial.exists():partial.unlink()
    write(target.parent/(target.stem+'-'+run+'-report.json'),report);return report
