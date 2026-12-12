"""Pre-render checks for geometry, provenance, marks and repeated layouts."""
from collections import Counter
from itertools import combinations
import subprocess
from PIL import Image
from tts2_extension.client import FF
from .director import similarity
from .layout import Box

def annotations(shot, duration, report):
    allowed={'arrow','connector','pointer','highlight','circle','underline','label'}
    valid=[]
    ids=set()
    for a in shot.get('annotations',[]):
        mark=dict(a)
        ident=mark.get('annotation_id','')
        typ=mark.get('annotation_type')
        start,end=a.get('start_time',0),a.get('end_time',duration)
        reasons=[]
        if not ident or ident in ids or typ not in allowed or not a.get('target_id') or not a.get('semantic_purpose'):
            reasons.append('缺少标注 ID、类型或真实语义目标')
        if not isinstance(start,(int,float)) or not isinstance(end,(int,float)) or not 0<=start<end<=duration+.035:
            reasons.append('标注时钟超出本镜头')
        if typ in {'arrow','connector'} and (
             not a.get('source_id') or a.get('source_id')==a.get('target_id') or not a.get('relation_basis')
        ):
            reasons.append('存在关系线但缺少有效起终点或依据')
        if typ=='label' and not a.get('label'):
            reasons.append('指示标签缺少文案')
        if reasons:
            report['removed_annotations'].append({'shot':shot['id'],'id':ident,'reason':'；'.join(reasons)})
            continue
        ids.add(ident)
        mark.update(start_time=start,end_time=min(duration,end),anchor_position='per_frame_box',
                    visibility_condition='both anchors visible and within safe area')
        valid.append(mark)
    return valid

def repetition(board, rules):
    counter=Counter()
    durations=Counter()
    similar=[]
    consecutive=[]
    shots=board['shots']
    frames=board['duration_frames']
    fps=board['fps']
    card_frames=0
    for i,shot in enumerate(shots):
        family=shot['layout_family']
        counter[family]+=1
        elapsed=shot['end_frame']-shot['start_frame']
        durations[family]+=elapsed
        if shot['card_count']>=2:card_frames+=elapsed
        for prev in shots[max(0,i-rules['recent']):i]:
            score=similarity(shot,prev)
            if score>=rules['similarity_threshold']:
                similar.append({'earlier':prev['id'],'later':shot['id'],'score':score})
        if i and family==shots[i-1]['layout_family']:
            consecutive.append([shots[i-1]['id'],shot['id']])
    shares={f:{'count':n,'seconds':round(durations[f]/fps,2),'percent':round(100*durations[f]/frames,2)}
            for f,n in counter.items()}
    return {'families':shares,'near_repeats':similar,'consecutive_same_family':consecutive,
            'family_over_limit':[f for f,n in durations.items() if n/frames>rules['max_family_share']],
            'multi_card_percentage':round(100*card_frames/frames,2),
            'multi_card_over_limit':card_frames/frames>rules['max_multicard_share']}

def geometry_issues(canvas):
    errors=[]
    warnings=[]
    stage=canvas.stage
    screen=Box(0,0,canvas.W,canvas.H)
    elements={k:(box,kind,allowed) for k,(box,kind,allowed) in canvas.elements.items()
              if kind!='caption' and k!='ai-label'}
    for name,(box,kind,allowed) in elements.items():
        if not box.area:
            errors.append(f'{name}: 空白或无效边界')
        if not allowed and box.intersect(stage).area!=box.area:
            errors.append(f'{name}: 超出内容安全区')
        if kind=='text' and canvas.rules['caption_top']-box.bottom<canvas.rules['caption_gap']:
            errors.append(f'{name}: 与字幕安全区冲突')
    subtitle=canvas.elements.get('caption')
    if subtitle and subtitle[0].intersect(screen).area!=subtitle[0].area:
        errors.append('字幕裁切')
    for (first,(a,ka,aa)),(second,(b,kb,ab)) in combinations(elements.items(),2):
        if aa or ab or min(a.area,b.area)<=0:continue
        if a.intersect(b).area/min(a.area,b.area)>canvas.rules['qa']['overlap_fraction']:
            errors.append(f'{first} 与 {second}: 未声明重叠')
    for x in canvas.measures:
        if x['metric']=='optical_balance':
            if abs(x['actual']-x['expected'])>canvas.rules['optical_tolerance']:
                warnings.append('文字组重心偏离可用色块')
        elif x['actual']<x['expected']:
            warnings.append(f"{x['metric']}: 低于指定间距")
    return errors,warnings

def preview_video(shot,lib):
    """Check measured layout on a decoded frame, using the export decoder's input geometry."""
    key=next((key for key in shot.get('assets',[]) if lib.assets[key]['kind']=='video'),None)
    if key is None:
        return None
    offset=float(shot.get('source_in',lib.assets[key].get('source_in',0)))
    raw=subprocess.check_output([FF,'-v','error','-nostdin','-ss',str(offset),'-i',str(lib.path(key)),
        '-map','0:v:0','-vf','scale=720:720:force_original_aspect_ratio=decrease,pad=720:720:(ow-iw)/2:(oh-ih)/2',
        '-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],timeout=30)
    if len(raw)!=720*720*3:
        raise ValueError(f'无法解码已登记视频的首帧：{key}')
    return Image.frombytes('RGB',(720,720),raw)

def inspect(board,lib,font,factory):
    rules=board['profile']['layout']
    report={'schema':'visual-qa-v3.1','profile':board['profile']['version'],
            'removed_annotations':[], 'measurements':[], 'shots':[], 'hard_errors':[], 'suggestions':[]}
    for shot in board['shots']:
        ident=shot['id']
        count=shot['end_frame']-shot['start_frame']
        if shot['component_type']=='original':
            report['shots'].append({'shot':ident,'state':'retained_from_verified_baseline'})
            continue
        shot['annotations']=annotations(shot,count/board['fps'],report)
        failures=set()
        warnings=set()
        visible=set()
        mark_samples={}
        try:
            for asset in dict.fromkeys(shot.get('assets',[])+([shot['asset']] if shot.get('asset') else [])):
                lib.path(asset)
            video=preview_video(shot,lib)
            c=factory(lib,font,board,shot)
            frames={min(count-1,round((count-1)*q)) for q in rules['qa']['sample_fraction']}
            for a in shot['annotations']:
                frames.add(min(count-1,round((a['start_time']+a['end_time'])*board['fps']/2)))
            for n in sorted(frames):
                c.frame(n,video)
                hard,soft=geometry_issues(c)
                failures.update(hard)
                warnings.update(soft)
                visible.update(x['id'] for x in c.annotation_state)
                for anno in c.annotation_state:
                    mark_samples.setdefault(anno['id'],[]).append({'frame':shot['start_frame']+n,**anno['anchor_position']})
                report['measurements'] += [dict(m,shot=ident,frame=shot['start_frame']+n) for m in c.measures]
        except Exception as error:
            failures.add(str(error))
        if failures:
            shot['layout_fallback']='；'.join(sorted(failures))
            report['hard_errors'].append({'shot':ident,'issues':sorted(failures),'action':'same-time original'})
        if warnings:
            report['suggestions'].append({'shot':ident,'issues':sorted(warnings)})
        kept=[]
        for mark in shot['annotations']:
            key=mark['annotation_id']
            if key not in visible:
                report['removed_annotations'].append({'shot':ident,'id':key,'reason':'预检未找到可见目标或有效锚点'})
            else:
                kept.append(mark)
        shot['annotations']=kept
        report['shots'].append({'shot':ident,'state':'fallback' if failures else 'checked',
                                'annotations':mark_samples})
    report['repetition']=repetition(board,rules['diversity'])
    return report
