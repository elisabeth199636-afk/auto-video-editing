from PIL import ImageChops
from editorial_v31.qa import inspect as layout_check
from .director import related


def inspect(board,lib,font,factory):
    report = layout_check(board,lib,font,factory)
    rules = board['profile']['layout']['continuity']
    preservation, continuity = [], []
    previous = None
    for shot in board['shots']:
        issues = []
        if previous and related(previous,shot,rules['minimum_shared_terms']):
            issues.append('复核同主题换场或局部替代')
        previous = shot
        frames = [b['frame'] for b in shot['beats']]
        length = shot['end_frame']-shot['start_frame']
        gaps = [(b-a)/board['fps'] for a,b in zip(frames,frames[1:]+[length])]
        if max(gaps)>rules['review_gap']:
            issues.append('复核长时间无新节点')
        if frames!=sorted(set(frames)) or frames[0]!=0 or frames[-1]>=length:
            raise ValueError('节点不在主场景时间范围')
        continuity.append(dict(scene=shot['id'],reason=shot['cut_reason'],gaps=gaps,review=issues))
        if shot['scene']=='original' or shot.get('layout_fallback'):
            continue
        stage = factory(lib,font,board,shot)
        expected = set(shot.get('preserve',shot['subjects']))
        observed = set()
        for i, beat in enumerate(shot['beats']):
            end = frames[i+1] if i+1<len(frames) else length
            n = min(end-1,frames[i]+round(board['fps']*1.55))
            image = stage.frame(n)
            observed.update(stage.drawn)
            if i:
                before = stage.frame(frames[i]-1)
                delta = ImageChops.difference(before,image).crop((0,0,1080,1505))
                if not delta.getbbox():
                    issues.append('局部节点未推动画面')
            if not any(c['start']< (shot['start_frame']+end)/board['fps'] and
                       c['end']>beat['at'] for c in board['cues']):
                issues.append('节点未覆盖解说')
        missing = sorted(expected-observed)
        preservation.append(dict(scene=shot['id'],expected=sorted(expected),drawn=sorted(observed),missing=missing))
        if missing:
            shot['layout_fallback'] = '有效图层丢失 ' + ', '.join(missing)
            report['hard_errors'].append(dict(shot=shot['id'],issues=[shot['layout_fallback']],
                                               action='same-time original'))
    report.update(preservation=preservation,continuity=continuity)
    return report
