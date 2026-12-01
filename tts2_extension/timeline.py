"""Provider timestamps define captions, semantic scene cuts and graphic cues."""
import math
import unicodedata
from tts_extension.client import TTSError
from tts_extension.timing import display, _stamp


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKC', text).casefold() if c.isalnum())


def make_timeline(paragraphs, words, audio_seconds):
    expected = normalized(''.join(paragraphs))
    observed = normalized(''.join(display([w]) for w in words))
    if not expected or expected != observed:
        raise TTSError('official_subtitle_text_does_not_match_manuscript')
    spans = []; offset = 0
    for w in words:
        text = normalized(display([w]))
        spans.append((offset, offset+len(text), w)); offset += len(text)
    scenes = []; cues = []; consumed = 0
    duration = max(60, math.ceil((audio_seconds + .12)*30)/30)
    for i, paragraph in enumerate(paragraphs):
        left = consumed; right = left+len(normalized(paragraph)); consumed = right
        selected = [w for a,b,w in spans if b>left and a<right]
        if not selected:
            raise TTSError('scene_has_no_official_word_timing')
        start = 0 if i == 0 else selected[0]['start']
        scenes.append({'scene':i+1, 'start':start, 'end':None, 'narration':paragraph,
            'words':selected, 'timing_source':'provider_seed_tts_2_subtitle'})
        group = []
        for w in selected:
            if group and (len(display(group))+len(display([w]))>32 or w['end']-group[0]['start']>4.5 or w['start']-group[-1]['end']>.5):
                cues.append(cue(len(cues)+1, i+1, group)); group = []
            group.append(w)
            if display([w]).endswith(('。','？','！','；','!','?',';')):
                cues.append(cue(len(cues)+1, i+1, group)); group = []
        if group:
            cues.append(cue(len(cues)+1, i+1, group))
    for i,s in enumerate(scenes):
        s['end'] = scenes[i+1]['start'] if i+1 < len(scenes) else duration
        if s['end'] <= s['start']:
            raise TTSError('invalid_scene_time')
        s['startFrame'] = round(s['start']*30)
        s['endFrame'] = round(s['end']*30)
    srt = '\n\n'.join(f"{c['id']}\n{_stamp(c['start'])} --> {_stamp(c['end'])}\n{c['text']}" for c in cues)+'\n'
    return {'schemaVersion':'autoclip-tts2-timeline-1','width':1080,'height':1920,'fps':30,
        'durationInFrames':round(duration*30),'duration':duration,'audioDurationSeconds':audio_seconds,
        'targetDurationMet':60 <= duration <= 75,'timingSource':'provider_seed_tts_2_subtitle',
        'captionsBurnOnce':True,'aiLabel':'AI生成配音','scenes':scenes,'cues':cues}, srt


def cue(i, scene, group):
    return {'id':i,'scene':scene,'start':group[0]['start'],'end':group[-1]['end'],
        'text':display(group),'words':group,'timing_source':'provider_seed_tts_2_subtitle'}


def phrase_time(scene, phrase):
    text = ''; parts = []
    for w in scene['words']:
        left = len(text); text += normalized(display([w])); parts.append((left,len(text),w))
    at = text.find(normalized(phrase))
    if at < 0:
        raise TTSError('semantic_phrase_not_in_official_subtitles')
    return next(w['start'] for a,b,w in parts if a<=at<b)


def graphic_anchors(scene):
    # Original animation offsets are only a visual clock. Every phrase trigger
    # is anchored to actual provider timestamps; narration is never stretched.
    patterns = {
        1:[(2.0,'破发')],
        2:[(3.4,'代码'),(5.4,'发行价'),(7.7,'首笔交易')],
        3:[(3.4,'办公'),(4.9,'编程'),(6.6,'企业')],
        4:[(.3,'八十二点七八美元'),(4.2,'低于'),(6.4,'发行价')],
        5:[(7.5,'市场'),(11.3,'不能')],
        6:[(4.3,'技术的成功'),(5.0,'等于')],
    }
    ends={1:5,2:10,3:10,4:15,5:15,6:10}
    points=[{'audio_time':scene['start'],'graphic_age':0,'phrase':'scene_start'}]
    for age,phrase in patterns[scene['scene']]:
        at=phrase_time(scene,phrase)
        if at>points[-1]['audio_time']:
            points.append({'audio_time':at,'graphic_age':age,'phrase':phrase})
    points.append({'audio_time':scene['end'],'graphic_age':ends[scene['scene']],'phrase':'scene_end'})
    return points


def graphic_age(points, t):
    for a,b in zip(points,points[1:]):
        if t <= b['audio_time']:
            ratio=max(0,min(1,(t-a['audio_time'])/(b['audio_time']-a['audio_time'])))
            return a['graphic_age']+ratio*(b['graphic_age']-a['graphic_age'])
    return points[-1]['graphic_age']
