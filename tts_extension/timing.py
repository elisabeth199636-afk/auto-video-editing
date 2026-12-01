"""Use provider word timestamps; never infer timing from text length."""
import math
import textwrap
from .client import TTSError


def aligned_words(events,duration):
    words=[];seen=set();prefix=''
    for event in events:
        for row in event['words']:
            if not isinstance(row,dict) or not isinstance(row.get('word'),str):raise TTSError('invalid_alignment_word')
            start,end=row.get('startTime'),row.get('endTime')
            if any(isinstance(t,bool) or not isinstance(t,(int,float)) or not math.isfinite(t) for t in [start,end]):
                raise TTSError('invalid_alignment_timestamp')
            if start<0 or end<start or end>duration+.03:raise TTSError('alignment_outside_audio')
            text=row['word'];identity=(text,start,end)
            if identity in seen:continue
            seen.add(identity)
            # Punctuation can legitimately have zero duration. Retain it in raw
            # events but never invent a duration to produce word highlighting.
            if not text.strip():continue
            if end==start:
                # Preserve untimed punctuation in display text without claiming
                # an invented word highlight interval.
                if words:words[-1]['punctuation_after']=words[-1].get('punctuation_after','')+text
                else:prefix+=text
                continue
            if words and start<words[-1]['end']-.002:raise TTSError('alignment_clock_reset_or_overlap')
            record={'text':text,'start':float(start),'end':float(end),'source':'provider_http_v3_alignment'}
            if prefix:record['punctuation_before']=prefix;prefix=''
            words.append(record)
    if not words:raise TTSError('alignment_missing')
    return words


def _stamp(t):
    ms=round(t*1000)
    return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'


def display(words):
    text=''
    for word in words:
        part=word.get('punctuation_before','')+word['text']+word.get('punctuation_after','')
        if text and part and text[-1].isascii() and text[-1].isalpha() and part[0].isascii() and part[0].isalpha():
            text+=' '
        text+=part
    return text


def subtitle_artifacts(words,duration,fps=30):
    groups=[];group=[]
    for word in words:
        if group and (len(display(group))+len(word['text'])>36 or word['end']-group[0]['start']>5 or word['start']-group[-1]['end']>.45):
            groups.append(group);group=[]
        group.append(word)
        if display([word]).rstrip().endswith(('。','！','？','!','?','；',';')):
            groups.append(group);group=[]
    if group:groups.append(group)
    cues=[];scenes=[];end_frame=0;total=math.ceil(duration*fps)
    for index,group in enumerate(groups,1):
        text=display(group)
        start,end=group[0]['start'],group[-1]['end']
        # Frame rounding is for display only. Official seconds remain intact.
        first=max(end_frame,round(start*fps));last=min(total,max(first+1,round(end*fps)))
        if last<=first:raise TTSError('alignment_exceeds_frame_budget')
        end_frame=last
        cue={'id':index,'start':start,'end':end,'text':text,'words':group}
        cues.append(cue)
        scenes.append({'id':f'cue-{index}','startFrame':first,'endFrame':last,'from':first,'durationInFrames':last-first,'cueIds':[index],'text':text,'component':'semantic_planner_pending','timingSource':'provider_http_v3_alignment'})
    srt='\n\n'.join(f"{c['id']}\n{_stamp(c['start'])} --> {_stamp(c['end'])}\n"+'\n'.join(textwrap.wrap(c['text'],width=18,break_long_words=True,break_on_hyphens=False)) for c in cues)+'\n'
    return srt,{'schemaVersion':'tts-remotion-timeline-1','width':1080,'height':1920,'fps':fps,'durationInFrames':total,'audioDurationSeconds':duration,'audio':{'src':'audio.wav','speed':1.0,'singleTrack':True},'captions':{'src':'captions.srt','burnOnce':True},'captionSource':'provider_http_v3_alignment','cues':cues,'scenes':scenes,'gapsPolicy':'retain_original_visual','aiLabel':'AI生成配音'}
