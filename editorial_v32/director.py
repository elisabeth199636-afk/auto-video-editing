from editorial_v3.director import automatic, plan
from editorial_v31.director import describe, SCENE_TO_COMPONENT
from storyboard_director.planning import tokens

FAMILY = dict(original='retained', collage='offset', document='document-focus',
              type='typographic', data='sequence', broll='bleed', concept='offset')


def related(left, right, threshold):
    if left.get('topic') and right.get('topic'):
        return left['topic'] == right['topic']
    shared = tokens(left.get('title','')) & tokens(right.get('title',''))
    return len(shared) >= threshold or bool(set(left.get('subjects',[])) & set(right.get('subjects',[])))


def build(timeline, assets, beats, profile):
    rules = profile['layout']['continuity']
    groups = []
    for row in beats or automatic(timeline['cues'], assets):
        item = dict(row)
        item['subjects'] = [k for k in item.get('assets',[]) if assets[k]['kind'] in
                            ('photo','object','video','evidence','data') and k != 'layers']
        if not beats and item['scene']=='concept' and not any(
                term in item['title'] for term in ('图层','叠加','分层','拆分')):
            item.update(scene='original',assets=[],subjects=[])
        previous = groups[-1] if groups else None
        merge = (previous and 'original' not in (previous['scene'],item['scene'])
                 and not item.get('cut_reason') and related(previous,item,rules['minimum_shared_terms'])
                 and set(item['subjects']).issubset(previous['subjects']))
        if previous and item['scene']==previous['scene']=='original' and not beats:
            # Keep upstream moving footage intact and retain all cue anchors for review.
            previous['beats'].append(dict(at=item['at'],text=item['title'],
                                          animation='upstream',image=None))
            continue
        if not merge:
            item['assets'] = list(item.get('assets',[]))
            item['beats'] = []
            item.setdefault('cut_reason', '开场' if not previous else '新主体或叙事焦点 · '+item['title'])
            item.setdefault('repeat_reason',item['cut_reason'])
            groups.append(item)
        group = groups[-1]
        group['beats'].append(dict(at=item['at'], text=item.get('detail') or item['title'],
                                   animation=item.get('animation_type','reveal' if merge else 'establish'),
                                   image=item.get('inset')))
        if item.get('inset') and item['inset'] not in group['assets']:
            group['assets'].append(item['inset'])
            group['subjects'].append(item['inset'])
    board = plan(timeline, assets, groups)
    for shot in board['shots']:
        scene = shot['scene']
        shot.update(describe(shot,FAMILY[scene],SCENE_TO_COMPONENT[scene],board))
        if scene=='document' and 'annotations' not in shot and shot['scene_duration']>.8:
            shot['annotations']=[dict(annotation_id=shot['id']+'-quote',annotation_type='highlight',
                target_id='quote',semantic_purpose='标明证据摘要',start_time=.45,end_time=shot['scene_duration'])]
        shot['background_type'] = shot.get('surface') or ('dark' if scene in ('type','broll') else
                                     'document' if scene in ('data','document') else 'light')
        for beat in shot['beats']:
            beat['frame'] = round(beat['at']*board['fps'])-shot['start_frame']
            beat['animation_seconds'] = rules['animation_seconds']
        length = shot['scene_duration']
        kind = 'complex' if length>=rules['seconds']['complex'][0] else (
            'continuous' if len(shot['beats'])>1 else 'normal' if length>=rules['seconds']['normal'][0] else 'transition')
        shot['reading_reference'] = rules['seconds'][kind]
    board.update(schema='editorial-v3.2',profile=profile)
    return board
