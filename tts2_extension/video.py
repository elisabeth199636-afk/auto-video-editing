"""Reuse the shipped editorial graphics; replace silent reading cues once."""
import json
import math
import subprocess
import time
from pathlib import Path
from PIL import Image,ImageDraw
from news_production.render import EditorialRenderer, FF, FP
from tts_extension.client import TTSError, digest, write_json
from .timeline import graphic_anchors, graphic_age


class VoicedRenderer(EditorialRenderer):
    def __init__(self, task, timeline):
        # Validate the existing task's facts, permissions and visual review first.
        super().__init__(task)
        self.preflight(visual=True)
        self.timeline=timeline
        self.motion_points={s['scene']:graphic_anchors(s) for s in timeline['scenes']}
        self.caption_layers={}
        for c in timeline['cues']:
            rows=self.wrap_caption(c['text'])
            layer=Image.new('RGBA',(820,198))
            color=self.theme['background'] if c['scene']==5 else self.theme['ink']
            for i,row in enumerate(rows):
                sprite=self.sprite(row,46,color)
                layer.paste(sprite,((820-sprite.width)//2,18+i*64),sprite)
            self.caption_layers[c['id']]=layer
        for i,im in self.bases.items():
            dark=i==5; bg=self.theme['dark'] if dark else self.theme['background']
            ImageDraw.Draw(im).rectangle((76,1740,760,1804),fill=bg)
            self.put(im,'AI生成配音 · 豆包2.0',(80,1760),25,'#BDB8AF' if dark else self.theme['small_text'])

    def wrap_caption(self,text):
        rows=[]; row=''
        # Break at measured glyph widths; retain Latin names as whole tokens.
        import re
        tokens=re.findall(r'[A-Za-z0-9]+(?:[ .\-][A-Za-z0-9]+)*|.',text)
        for token in tokens:
            if row and self.sprite(row+token,46,self.theme['ink']).width>820:
                rows.append(row);row=''
            if self.sprite(token,46,self.theme['ink']).width>820:
                raise TTSError('subtitle_token_too_wide')
            row+=token
        if row:rows.append(row)
        if len(rows)>3:raise TTSError('subtitle_exceeds_safe_area')
        return rows

    def frame(self,t,mode='motion',fail_scenes=()):
        if not hasattr(self,'timeline'):
            return super().frame(t,mode,fail_scenes)
        s=next((s for s in self.timeline['scenes'] if s['start']<=t<s['end']),self.timeline['scenes'][-1])
        try:
            if s['scene'] in fail_scenes:raise RuntimeError('injected_scene_failure')
            im=self.main_graphics(s,graphic_age(self.motion_points[s['scene']],t),static=mode=='basic')
        except Exception as error:
            self.fallback_scenes.add(s['scene'])
            if not any(e['scene']==s['scene'] for e in self.errors):
                self.errors.append({'scene':s['scene'],'fallback':'same_scene_static','code':type(error).__name__})
            im=self.main_graphics(s,2,static=True)
        c=next((c for c in self.timeline['cues'] if c['start']<=t<c['end']),None)
        if c:
            layer=self.caption_layers[c['id']];im.paste(layer,(80,1350),layer)
        ImageDraw.Draw(im).rectangle((80,1820,80+round(820*t/self.timeline['duration']),1824),fill=self.theme['brand'])
        return im

    def render_video(self, directory, audio, filename='04_豆包2.0配音版.mp4', frame_limit=None):
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
        total=frame_limit or self.timeline['durationInFrames']
        silent=directory/'画面中间文件_无字幕轨.mp4'
        started=time.monotonic();mode='motion'
        for attempt in range(2):
            partial=directory/'.rendering.mp4'
            cmd=[FF,'-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-framerate','30',
                '-i','pipe:0','-an','-frames:v',str(total),'-c:v','libx264','-preset','veryfast',
                '-crf','20','-pix_fmt','yuv420p','-threads','4','-movflags','+faststart',str(partial)]
            try:
                with (directory/'render-errors.log').open('ab') as err:
                    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=err)
                    try:
                        for f in range(total):
                            p.stdin.write(self.frame(f/30,mode).tobytes())
                        p.stdin.close()
                        if p.wait(timeout=120)!=0:raise TTSError('ffmpeg_frame_encoding_failed')
                    finally:
                        if p.poll() is None:p.kill();p.wait()
                partial.rename(silent);break
            except Exception:
                if partial.exists():partial.unlink()
                if attempt:raise TTSError('static_fallback_also_failed') from None
                mode='basic'
        target=directory/filename
        seconds=total/30
        subprocess.run([FF,'-v','error','-i',str(silent),'-i',str(audio),'-map','0:v:0','-map','1:a:0',
            '-map_metadata','1','-c:v','copy','-c:a','aac','-b:a','160k','-ar','48000',
            '-af','apad','-t',str(seconds),'-movflags','+faststart',
            '-metadata','comment=AI生成配音；豆包语音合成2.0；独立编辑，非Anthropic官方',str(target)],
            check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        stats={'mode':mode,'elapsed_seconds':round(time.monotonic()-started,3),
            'file':str(target),'sha256':digest(target.read_bytes()),'fallback_scenes':sorted(self.fallback_scenes),
            'errors':self.errors,'graphics':'existing news_production renderer reused',
            'subtitle_source':'official 2.0 word timestamps, burned once','voice_speed_changed_locally':False}
        write_json(directory/'render-report.json',stats)
        return target


def verify_video(video, timeline, directory):
    meta=json.loads(subprocess.check_output([FP,'-v','error','-count_frames','-show_entries',
        'format=duration:stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,sample_rate',
        '-of','json',str(video)],stderr=subprocess.DEVNULL))
    v=[s for s in meta['streams'] if s['codec_type']=='video'];a=[s for s in meta['streams'] if s['codec_type']=='audio']
    if len(v)!=1 or len(a)!=1 or len(meta['streams'])!=2:
        raise TTSError('duplicate_or_missing_media_tracks')
    if (v[0]['width'],v[0]['height'],v[0]['avg_frame_rate'])!=(1080,1920,'30/1'):
        raise TTSError('video_format_verification_failed')
    if int(v[0]['nb_read_frames'])!=timeline['durationInFrames'] or abs(float(meta['format']['duration'])-timeline['duration'])>.07:
        raise TTSError('video_timing_verification_failed')
    decode=subprocess.run([FF,'-v','error','-i',str(video),'-f','null','-'],capture_output=True)
    if decode.returncode or decode.stderr.strip():raise TTSError('video_full_decode_failed')
    check=subprocess.run([FF,'-hide_banner','-i',str(video),'-vf','blackdetect=d=0.1:pix_th=0.02:pic_th=0.995',
        '-an','-f','null','-'],capture_output=True,text=True,check=True)
    if 'black_start:' in check.stderr:raise TTSError('black_frame_detected')
    report={'status':'passed','metadata':meta,'single_audio_track':True,'subtitles_burned_once':True,
        'full_decode':'passed','black_frames':'none','official_word_timestamps':True,
        'target_60_to_75_seconds':timeline['targetDurationMet'],
        'human_full_audio_review':'pending; pilot listening does not certify all pronunciations'}
    write_json(Path(directory)/'quality-report.json',report)
    return report
