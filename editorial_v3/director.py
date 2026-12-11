"""Plan visual beats on the production clock without touching script or subtitles."""
import json
import math
import re
from pathlib import Path

SCENES = {
    "collage": ("把对象与语境放在同一张桌面", "错位叠放", "纸纹", "实拍裁切与主题色纸", "手绘标记", "分层入场与局部揭示", "轻微视差"),
    "document": ("交代可查证的第一手出处", "文档与说明分轴", "细网格纸", "已审核文档或原文短引", "框线和荧光笔", "先呈现来源，随后标记证据", "推近引用行"),
    "broll": ("把抽象说法落到真实对象", "全幅或分屏", "真实素材或深色底", "相关的授权实拍", "来源与短标签", "揭幕或切换裁切焦点", "跟随主体"),
    "concept": ("让对象运动说明因果关系", "斜向拆解", "网点或深色底", "原创图形与对象", "路径与定位标记", "按解说顺序拆分、移动、重组", "跟随拆解方向"),
    "data": ("说明有核实依据的量或先后关系", "编辑式图解", "网格纸", "事实时间线或原数据组件", "实拍、来源与数值", "按时间或数值揭示", "强调相关节点"),
    "type": ("在叙事转折处给关键判断定调", "非对称大字", "黑纸或强调色", "关键词组", "标记与遮罩", "逐词露出", "固定构图"),
}

def plan(timeline, assets, beats=None):
    fps = timeline["fps"]
    duration = round(timeline["duration"] * fps)
    cues = timeline["cues"]
    timing = timeline.get("timingSource", timeline.get("timing_source", ""))
    if not cues or not timing or re.search("reading|not_audio|not_planned", timing, re.I):
        raise ValueError("需要原音频对齐的时间轴")
    last = 0
    for cue in cues:
        start, end = cue["start"], cue["end"]
        if not all(math.isfinite(x) for x in (start, end)) or not 0 <= start < end <= (duration + 1) / fps or start < last - .002:
            raise ValueError("字幕时钟无效")
        last = end
    if not beats:
        beats = automatic(cues, assets)
    shots = []
    for i, beat in enumerate(beats):
        start = round(beat.get("at", 0) * fps)
        end = round(beats[i + 1]["at"] * fps) if i + 1 < len(beats) else duration
        scene = beat["scene"]
        if end <= start or (shots and start != shots[-1]["end_frame"]) or (not shots and start != 0):
            raise ValueError("分镜时间不连续或超出视频")
        if not all(asset_id in assets for asset_id in beat.get("assets", [])):
            raise ValueError("分镜引用了未登记的素材")
        if scene == "original":
            details = ("保留原片头", "原版", "原版", "原版", "原版", "原版", "固定")
        else:
            details = SCENES[scene]
        purpose, composition, background, middle, foreground, animation, camera = details
        if i >= 2 and scene == shots[-1]["scene"] == shots[-2]["scene"] and not beat.get("repeat_reason"):
            raise ValueError("连续三个镜头使用相同类型")
        script = [c["text"] for c in cues if c["start"] < end / fps and c["end"] > start / fps]
        asset_ids = beat.get("assets", [])
        shot = dict(beat, id=f"MM{i+1:02d}", start_frame=start, end_frame=end,
                    narration="".join(script), purpose=beat.get("purpose", purpose),
                    composition=beat.get("composition", composition),
                    layers={"foreground": foreground, "midground": middle, "background": background},
                    animation=beat.get("animation", animation), camera=beat.get("camera", camera),
                    transition=beat.get("transition", "cut"),
                    sources=[{"id": k, "source": assets[k]["source"], "license": assets[k]["license"]} for k in asset_ids],
                    fallback="同一时段的原成片画面")
        shots.append(shot)
    return {"schema": "editorial-v3.0", "fps": fps, "width": timeline.get("width", 1080),
            "height": timeline.get("height", 1920), "duration_frames": duration, "timing_source": timing,
            "cues": cues, "shots": shots}

def automatic(cues, assets):
    """Offline rules rank approved assets and split scenes at clause or cue anchors."""
    from storyboard_director.planning import tokens
    beats = []
    for cue in cues:
        start = 0 if not beats else cue["start"]
        if beats and start - beats[-1]["at"] < 2.1:
            continue
        text = cue["text"].strip()
        labels = tokens(text)
        ranked = sorted(
            (len(labels & tokens(" ".join(asset.get("tags", [])))), key, asset["kind"])
            for key, asset in assets.items() if asset.get("approved") and asset.get("scope") != "sample"
            and asset["kind"] in {"photo", "video", "evidence", "data"}
        )
        candidates = []
        for score, key, kind in reversed(ranked):
            if score > 0:
                candidates.append(({"photo": "collage", "video": "broll", "evidence": "document", "data": "data"}[kind], [key]))
        candidates += [("concept", ["layers"] if "layers" in assets else []), ("type", [])]
        if not beats:
            candidates.insert(0, ("type", []))
        scene, selected = next((s, a) for s, a in candidates if not (len(beats) > 1 and s == beats[-1]["scene"] == beats[-2]["scene"]))
        beats.append({"at": start, "scene": scene, "title": re.split(r"[，。；！？]", text)[0][:15], "assets": selected})
    if len(beats) > 1 and cues[-1]["end"] - beats[-1]["at"] < 1.15:
        beats.pop()
    return beats

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
