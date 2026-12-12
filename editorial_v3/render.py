"""Render silent shots, then attach the original AAC stream on its existing clock."""
import hashlib
import json
import os
import resource
import subprocess
import time
import uuid
from pathlib import Path

from .director import plan, read
from .scenes import Canvas, Library
from tts2_extension.client import FF, FP

HERE = Path(__file__).resolve().parent
DEFAULT_INDEX = HERE / "visual-assets/index.json"

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as file:
        for block in iter(lambda: file.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

def child(args, **kwargs):
    env = os.environ.copy()
    env.pop("VOLCENGINE_TTS_API_KEY", None)
    return subprocess.Popen(args, env=env, **kwargs)

def probe(path):
    return json.loads(subprocess.check_output([FP,"-v","error","-show_streams","-show_format","-of","json",str(path)]))

def with_log(args, log, timeout=240):
    with log.open("ab") as err:
        process = child(args, stderr=err, stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            if process.wait(timeout=timeout): raise ValueError(f"FFmpeg 失败，见 {log.name}")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

def encoder(fps, frames):
    return ["-map","0:v:0","-frames:v",str(frames),"-an","-c:v","libx264","-preset","veryfast","-crf","19",
            "-pix_fmt","yuv420p","-bf","0","-threads","3","-r",str(fps),"-video_track_timescale","15360"]

def baseline_shot(original, shot, fps, dst, log):
    frames=shot["end_frame"]-shot["start_frame"]
    with_log([FF,"-v","error","-nostdin","-n","-ss",f'{shot["start_frame"]/fps:.8f}',"-i",str(original),
              *encoder(fps,frames),str(dst)],log)

def draw_shot(lib, board, shot, font, dst, log, canvas_factory=Canvas):
    frames=shot["end_frame"]-shot["start_frame"]
    fps=board["fps"]
    canvas=canvas_factory(lib,font,board,shot)
    media=next((k for k in shot.get("assets",[]) if lib.assets[k]["kind"]=="video"),None)
    source=None
    with log.open("ab") as err:
        try:
            if media:
                data=lib.assets[media]
                start=float(shot.get("source_in",data.get("source_in",0)))
                asset=lib.path(media)
                if start<0 or start+frames/fps>float(probe(asset)["format"]["duration"])+.015:
                    raise ValueError("授权视频片段时长不足")
                source=child([FF,"-v","error","-nostdin","-ss",str(start),"-i",str(asset),"-an",
                              "-vf",f"scale=720:720:force_original_aspect_ratio=decrease,pad=720:720:(ow-iw)/2:(oh-ih)/2,fps={fps}",
                              "-frames:v",str(frames),"-pix_fmt","rgb24","-f","rawvideo","pipe:1"],
                             stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL)
            cmd=[FF,"-v","error","-nostdin","-n","-f","rawvideo","-pixel_format","rgb24","-video_size","1080x1920",
                 "-framerate",str(fps),"-i","pipe:0",*encoder(fps,frames),str(dst)]
            p=child(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=err)
            try:
                for i in range(frames):
                    video=None
                    if source:
                        from PIL import Image
                        raw=source.stdout.read(720*720*3)
                        if len(raw)!=720*720*3:raise ValueError("实拍视频提前结束")
                        video=Image.frombytes("RGB",(720,720),raw)
                    p.stdin.write(canvas.frame(i,video).tobytes())
                p.stdin.close()
                if p.wait(timeout=90) != 0:raise ValueError(f"镜头编码失败，见 {log.name}")
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
                if not p.stdin.closed:p.stdin.close()
        finally:
            if source:
                if source.poll() is None:source.kill()
                source.wait()
                source.stdout.close()

def assert_shot(path, frames, fps):
    video = probe(path)["streams"][0]
    if int(video["nb_frames"]) != frames or abs(float(video["duration"]) - frames/fps) > .002:
        raise ValueError("镜头时钟不一致")

def get_shot(lib, board, shot, original, original_hash, font, folder, version, fail_id, canvas_factory=Canvas):
    fps=board["fps"]
    frames=shot["end_frame"]-shot["start_frame"]
    keydata={"version":version,"shot":shot,"fps":fps,"original":original_hash,
             "assets":lib.assets,"cues":board["cues"],"injection":shot["id"]==fail_id}
    key=hashlib.sha256(json.dumps(keydata,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]
    target=folder/(key+".mp4")
    receipt=folder/(key+".json")
    log=folder/(key+".log")
    partial=folder/(key+"-"+uuid.uuid4().hex[:8]+".mp4")
    if target.is_file() and receipt.is_file():
        prior=read(receipt)
        if digest(target)==prior["sha256"]:
            return dict(prior, cache_hit=True)
    started=time.monotonic()
    errors=[]
    fallback=None
    try:
        if shot["scene"]=="original" or shot.get("layout_fallback"):
            if shot.get("layout_fallback"):
                fallback="original_time_range"
                errors.append(shot["layout_fallback"])
            baseline_shot(original,shot,fps,partial,log)
        else:
            for _ in range(2):
                try:
                    if shot["id"]==fail_id:raise ValueError("注入的镜头故障")
                    for asset in shot.get("assets",[]):lib.path(asset)
                    draw_shot(lib,board,shot,font,partial,log,canvas_factory)
                    assert_shot(partial,frames,fps)
                    break
                except Exception as error:
                    errors.append(f"{type(error).__name__}: {error}")
                    partial.unlink(missing_ok=True)
            else:
                fallback="original_time_range"
                baseline_shot(original,shot,fps,partial,log)
        assert_shot(partial,frames,fps)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    data={"id":shot["id"],"scene":shot["scene"],"path":str(target),"frames":frames,"cache_hit":False,
          "fallback":fallback,"errors":errors,"seconds":round(time.monotonic()-started,3),"sha256":digest(target)}
    save(receipt,data)
    return data

def render(original, timeline, output, work, *, index=DEFAULT_INDEX, beats=None, font=None, limit=None, fail_id=None,
           planner=plan, canvas_factory=Canvas, library_factory=Library, preflight=None, edition="V3"):
    original,output,work=map(lambda p:Path(p).resolve(),(original,output,work))
    if output.exists() or not original.is_file():
        raise ValueError("原视频不存在或输出路径已存在")
    i=probe(original)
    stream=next(s for s in i["streams"] if s["codec_type"]=="video")
    fps=timeline["fps"]
    video_frames=int(stream["nb_frames"])
    if (stream["width"],stream["height"],stream["avg_frame_rate"],video_frames) != (
        1080,1920,f"{fps}/1",round(timeline["duration"]*fps)
    ) or fps!=30 or sum(s["codec_type"]=="audio" for s in i["streams"])!=1:
        raise ValueError("原视频须与实际时间轴同为 1080×1920 / 30 fps，并有一条音轨")
    if font is None:
        from motion_templates import theme
        font=theme()["font"]
    work.mkdir(exist_ok=True,parents=True)
    shot_folder=work/"shot-cache"
    shot_folder.mkdir(exist_ok=True)
    run=work/("run-"+uuid.uuid4().hex[:9])
    run.mkdir()
    lib=library_factory(index,work/"images")
    board=planner(timeline,lib.assets,beats)
    if preflight is not None:
        save(run/"visual-qa.json",preflight(board,lib,font,canvas_factory))
    save(run/"storyboard.json",board)
    report={"status":"rendering","output":str(output),"run":str(run),"shots":[],
            "original":str(original),"input_audio":"copy AAC from original MP4","tts_calls":0,
            "fps":fps,"resolution":[1080,1920],"limit":limit}
    if edition!="V3":
        report.update(edition=edition,profile=board["profile"])
    save(run/"render.json",report)
    started=time.monotonic()
    limit_frames=min(video_frames,round(limit*fps)) if limit is not None else video_frames
    if not 0<limit_frames<=video_frames:raise ValueError("预览时长无效")
    try:
        version=digest(font)+"".join(digest(HERE/name) for name in ("scenes.py","render.py","director.py"))
        if edition!="V3":
            version += board["profile"]["digest"]
            renderer_dir=Path(__import__("inspect").getfile(canvas_factory)).parent
            version += "".join(digest(f) for f in sorted(renderer_dir.glob("*.py")))
        original_hash=digest(original)
        shots=[]
        for shot in board["shots"]:
            if shot["start_frame"]>=limit_frames:break
            # Reuse the complete boundary shot in the subsequent full export.
            entry=get_shot(lib,board,shot,original,original_hash,font,shot_folder,version,fail_id,canvas_factory)
            shots.append(entry)
            report["shots"].append(entry)
            save(run/"render.json",report)
            print(f'{shot["id"]} {shot["scene"]} {entry["seconds"]:.1f}s'
                  +(" cache" if entry["cache_hit"] else "")+(" fallback" if entry["fallback"] else ""),flush=True)
        listing=run/"concat.txt"
        listing.write_text("".join("file '"+s["path"].replace("'","'\\''")+"'\n" for s in shots))
        output.parent.mkdir(exist_ok=True,parents=True)
        temp=output.with_name("."+output.stem+"-"+run.name+".mp4")
        seconds=limit_frames/fps
        log=run/"encode.log"
        cmd=[FF,"-v","error","-nostdin","-n","-f","concat","-safe","0","-i",str(listing),"-i",str(original),
             "-map","0:v:0","-map","1:a:0","-c","copy","-t",f"{seconds:.8f}",
             "-movflags","+faststart","-metadata","comment=Editorial mixed media; AI generated narration",str(temp)]
        try:
            with_log(cmd,log)
            assert_shot(temp,limit_frames,fps)
            with_log([FF,"-v","error","-xerror","-i",str(temp),"-f","null","-"],log)
            if output.exists():raise FileExistsError(output)
            os.link(temp,output)
        finally:
            temp.unlink(missing_ok=True)
        report.update(status="complete",duration=seconds,frames=limit_frames,decode="passed",sha256=digest(output))
        return report
    except Exception as error:
        report.update(status="failed",error=f"{type(error).__name__}: {error}")
        raise
    finally:
        report.update(elapsed_seconds=round(time.monotonic()-started,3),
                      python_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      rss_scope="当前 Python 进程，macOS 字节；不含 FFmpeg")
        save(run/"render.json",report)

def optional(original, task, timeline, options):
    """Post-render opt-in. Errors always return the successful pre-upgrade export."""
    original=Path(original)
    if options.get("enabled") is not True:return original
    task=Path(task)
    work=task/"09_Storyboard/editorial-v3"
    try:
        timeline=read(task/options["timeline"]) if options.get("timeline") else timeline
        beats=read(task/options["beats"]) if options.get("beats") else None
        index=task/options["assets"] if options.get("assets") else DEFAULT_INDEX
        output=task/"10_Output"/(original.stem+"-editorial-v3-"+uuid.uuid4().hex[:8]+".mp4")
        return Path(render(original,timeline,output,work,index=index,beats=beats)["output"])
    except Exception as error:
        try:
            work.mkdir(parents=True,exist_ok=True)
            save(work/("fallback-"+uuid.uuid4().hex[:8]+".json"),{"status":"fallback_original","video":str(original),"error":f"{type(error).__name__}: {error}"})
        except OSError:
            pass
        return original
