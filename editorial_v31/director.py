"""Select spatial arrangements independently of the content component."""
import re
from collections import Counter
from editorial_v3.director import automatic, plan as v3_plan

CHOICES = {
    'image': ('offset', 'bleed', 'split-vertical', 'split-horizontal', 'close-up'),
    'evidence': ('document-focus', 'split-horizontal', 'offset', 'close-up'),
    'data': ('sequence', 'split-horizontal', 'split-vertical', 'offset'),
    'legacy': ('sequence', 'offset', 'split-horizontal', 'split-vertical'),
    'concept': ('split-horizontal', 'split-vertical', 'offset', 'sequence', 'close-up'),
    'type': ('typographic', 'split-horizontal', 'offset'),
    'original': ('retained',),
}
SCENE_TO_COMPONENT = {
    'collage':'image', 'broll':'image', 'document':'evidence',
    'data':'data', 'concept':'concept', 'type':'type', 'original':'original',
}
SHAPES = {
    'offset': ('left', 'lower', 'medium'), 'bleed': ('full', 'middle', 'large'),
    'split-vertical': ('full', 'upper', 'medium'), 'split-horizontal': ('right', 'middle', 'medium'),
    'close-up': ('full', 'middle', 'large'), 'document-focus': ('left', 'middle', 'large'),
    'sequence': ('full', 'lower', 'medium'), 'typographic': ('left', 'middle', 'large'),
    'retained': ('original', 'original', 'original'),
}
GEOMETRY = {
    ('bleed','close-up'): .86, ('close-up','document-focus'): .74,
    ('offset','document-focus'): .67, ('offset','sequence'): .61,
    ('typographic','close-up'): .71,
}

def segment(timeline, beats, limits):
    """Split only at timestamped phrase boundaries, leaving a usable reading interval."""
    result = []
    fps = timeline['fps']
    start_min = limits['min_seconds']
    max_seconds = limits['max_seconds']
    cues = timeline['cues']
    for i, original in enumerate(beats):
        beat = dict(original)
        result.append(beat)
        start = beat['at']
        end = beats[i+1]['at'] if i+1 < len(beats) else timeline['duration']
        if beat['scene']=='original':
            continue
        anchors = sorted({round(c['start']*fps)/fps for c in cues} |
                         {round(c['end']*fps)/fps for c in cues})
        while end-start > max_seconds+.2:
            nearby = [x for x in anchors if start+start_min <= x <= min(end-start_min,start+max_seconds+.25)]
            if not nearby:
                result[-1].setdefault('reading_reason','完整短语需要连读，保持该画面')
                break
            point=max(nearby)
            continuation=dict(beat,at=point,transition='cut',camera_behavior='detail',annotations=[],
                              repeat_reason='同一议题切到细节')
            continuation.pop('family_hint',None)
            result.append(continuation)
            start=point
    return result

def similarity(a,b):
    left,right=a['layout_family'],b['layout_family']
    if left==right:
        return 1.0
    pair=tuple(sorted((left,right)))
    if pair in GEOMETRY:
        return GEOMETRY[pair]
    s,t=a['composition_signature'],b['composition_signature']
    # Typography and source placement do not by themselves make the same stage distinct.
    same=sum(s[k]==t[k] for k in ('subject_x','subject_y','scale'))
    if a['dominant_visual']!=b['dominant_visual']:
        same *= .55
    return round(same*.26,2)

def describe(shot, family, component, profile):
    x,y,scale=SHAPES[family]
    return dict(layout_family=family,component_type=component,
        composition_signature={'subject_x':x,'subject_y':y,'scale':scale,
                               'overlay': family in {'offset','bleed','close-up','typographic'}},
        dominant_visual=shot.get('dominant_visual',component),
        background_type=shot.get('surface') or ('dark' if family in {'bleed','typographic'} else 'document' if component=='evidence' else 'light'),
        card_count=2 if shot.get('legacy_template')=='T06' else int(component=='evidence'),
        camera_behavior=shot.get('camera_behavior') or ('crop-follow' if family in {'bleed','close-up'} else 'focus' if component in {'evidence','legacy','data'} else 'reveal'),
        scene_duration=(shot['end_frame']-shot['start_frame']) / profile['fps'])

def build(timeline, assets, beats, profile):
    if beats:
        points = beats
    else:
        points = automatic(timeline['cues'],assets)
        # When the old local rule has no media match, let a meaningful line carry the scene.
        for beat in points:
            if beat['scene']!='concept':
                continue
            text=next((c['text'] for c in timeline['cues'] if c['end']>beat['at']),'')
            items=[item.strip(" 。；") for item in re.split(r"[、；]",text)]
            if 2<=len(items)<=3 and all(2<=len(item)<=13 for item in items):
                beat.update(component='legacy',legacy_template='T12',legacy_items=items,
                            dominant_visual='points')
            elif not re.search(r"图层|拆分|叠加|分层",text):
                beat.update(scene='type',assets=[])
    limits = profile['layout']['diversity']
    points = segment(timeline,points,limits)
    board = v3_plan(timeline,assets,points)
    total=board['duration_frames']
    use=Counter()
    recent=[]
    for shot in board['shots']:
        component=shot.get('component') or SCENE_TO_COMPONENT[shot['scene']]
        if component in {'concept','image'} and not shot.get('asset') and not any(
                assets[k]['kind'] in ('photo','object','video') for k in shot.get('assets',[])):
            component='type'
        fps=board['fps']
        frames=shot['end_frame']-shot['start_frame']
        candidates=CHOICES[component]
        if shot.get('treatment')=='slant':
            candidates=('typographic',)
        ranking=[]
        for preference,family in enumerate(candidates):
            d=describe(shot,family,component,{'fps':fps})
            scores=[similarity(d,p) for p in recent]
            score=preference*.13
            if recent:
                score+=scores[-1]*.95+(2.8 if family==recent[-1]['layout_family'] else 0)
                score+=sum(scores[:-1])*.35
            if (use[family]+frames)/total > limits['max_family_share']:
                score+=4
            if shot.get('family_hint')==family:
                score-=1.7
            ranking.append((score,preference,d))
        _,_,picked=min(ranking,key=lambda item:(item[0],item[1]))
        shot.update(picked,scene_history=[s['layout_family'] for s in recent])
        use[shot['layout_family']]+=frames
        recent=(recent+[picked])[-limits['recent']:]
    board.update(schema='editorial-v3.1',profile=profile)
    return board

def baseline(timeline, assets, beats):
    """Classify the actual V3 renderer paths by their visible location of the subject."""
    families={'collage':'offset','broll':'bleed','document':'document-focus',
              'type':'typographic','data':'sequence','concept':'offset','original':'retained'}
    board = v3_plan(timeline,assets,beats)
    for shot in board['shots']:
        family=families[shot['scene']]
        shot.update(describe(shot,family,SCENE_TO_COMPONENT[shot['scene']],{'fps':board['fps']}))
    return board
