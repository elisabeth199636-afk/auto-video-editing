"""Explainable semantic rules over real caption clocks; no equal-time slicing."""
import copy, math, re

TEMPLATES = {
 'T01':'开场标题', 'T02':'新闻原文', 'T03':'社交公告', 'T04':'核心数字',
 'T05':'数据图表', 'T06':'双栏对比', 'T07':'事件时间线', 'T08':'产品展示',
 'T09':'视频画面', 'T10':'流程图', 'T11':'引用观点', 'T12':'要点总结',
}
ROLES = [
 ('takeaways','T12',r'最后|总结|记住|核心结论|带走'),
 ('comparison','T06',r'相比|对比|而不是|分别|区别|一边|另一边|只问|试着补成'),
 ('technical_explanation','T10',r'流程|步骤|原理|首先|接着|然后|工作流|上下文|词元|序列|工作台'),
 ('instructions','T12',r'列出|表格|补足|约束|说清'),
 ('official_announcement','T03',r'官方|宣布|发布|公告|推出'),
 ('core_data','T04',r'\d[\d,.]*\s*(?:%|美元|亿元|万|亿|倍|元)'),
 ('news_event','T02',r'报道|路透|美联社|新闻|上市|发生'),
 ('market_impact','T06',r'市场|投资者|成本|盈利|利润|风险'),
 ('quote','T11',r'表示|认为|指出|建议|说过'),
 ('product','T08',r'产品|功能|Claude|编程|工具|模型'),
 ('background','T07',r'此前|去年|背景|过去|年\d+月|\d+月\d+日'),
]

def normalize(text):
    return re.sub(r'[\W_]+','',text,flags=re.UNICODE).casefold()

def read_srt(path):
    text=path.read_text(encoding='utf-8-sig').replace('\r\n','\n')
    pattern=r'(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)'
    cues=[]
    for block in re.split(r'\n\s*\n',text.strip()):
        m=re.search(pattern,block)
        if not m:raise ValueError('invalid_srt_block')
        n=list(map(int,m.groups())); seconds=lambda a:a[0]*3600+a[1]*60+a[2]+a[3]/1000
        cues.append({'id':len(cues)+1,'start':seconds(n[:4]),'end':seconds(n[4:]),'text':block[m.end():].strip()})
    return cues

def role_for(text,first=False):
    if first:return 'hook','T01','开场优先建立问题与主题'
    for role,template,regex in ROLES:
        m=re.search(regex,text,re.I)
        if m:return role,template,'语义线索：'+m.group()
    return 'explanation','T08','解释段：保留产品/资料主体'

def tokens(text):
    latin=set(re.findall(r'[a-z0-9]{2,}',text.casefold()))
    chinese=re.findall(r'[\u3400-\u9fff]{2,}',text)
    return latin|{s[i:i+2] for s in chinese for i in range(len(s)-1)}

def asset_score(text,asset):
    a=tokens(text);b=tokens(asset.get('description','')+' '+ ' '.join(asset.get('keywords',[])))
    return len(a&b)/max(1,min(len(a),len(b)))

def approved(asset):
    return asset.get('license_status')=='approved' and asset.get('permission_verified') is True and bool(asset.get('license_basis')) and asset.get('context_verified') is True

def assign(shot,assets,used):
    ranked=sorted(((asset_score(shot['narration'],a),a) for a in assets if approved(a) and a.get('asset_id') not in used),key=lambda x:x[0],reverse=True)
    if ranked and ranked[0][0]>=.25:
        score,a=ranked[0];used.add(a['asset_id'])
        shot.update(asset_id=a['asset_id'],asset_type=a['asset_type'],source_url=a.get('source_url'),local_asset_path=a.get('local_path'),license_status='approved',relevance_score=round(score,3),evidence_text=a.get('description',''),license_basis=a['license_basis'])
        shot['highlight_regions']=a.get('highlight_regions',[])
        shot['publisher']=a.get('publisher');shot['published_at']=a.get('published_at')
        if a['asset_type']=='video':
            shot.update(template_id='T09',source_in=a.get('source_in',0),source_out=a.get('source_in',0)+shot['duration'])
            if a.get('source_crop'):shot['source_crop']=a['source_crop']
        elif a['asset_type'] in ['news_screenshot','x_screenshot','image']:
            shot['template_id']='T03' if a['asset_type']=='x_screenshot' else ('T02' if a['asset_type']=='news_screenshot' else 'T08')
    return shot

def plan(timeline,title='未命名项目',assets=(),script=None):
    cues=copy.deepcopy(timeline.get('cues',[]));duration=timeline.get('duration');fps=timeline.get('fps',30)
    timing=timeline.get('timingSource',timeline.get('timing_source',''))
    if not timing or re.search(r'reading|NOT_audio|not_planned',timing,re.I):raise ValueError('actual_audio_alignment_required')
    if not cues or not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<=0:raise ValueError('invalid_timeline')
    if type(fps) is not int or not 1<=fps<=60:raise ValueError('invalid_fps')
    for i,c in enumerate(cues):
        c['id']=str(c.get('id',i+1))
        if not isinstance(c.get('text'),str) or not c['text'].strip():raise ValueError('empty_caption')
        if not all(isinstance(c.get(k),(int,float)) and math.isfinite(c[k]) for k in ['start','end']) or not 0<=c['start']<c['end']<=duration+.001:raise ValueError('invalid_caption_clock')
        if i and c['start']<cues[i-1]['end']-.001:raise ValueError('overlapping_captions')
    if len({c['id'] for c in cues})!=len(cues):raise ValueError('duplicate_caption_id')
    if script is not None and normalize(script)!=normalize(''.join(c['text'] for c in cues)):raise ValueError('script_caption_mismatch')
    groups=[];group=[]
    for c in cues:
        if group:
            text=''.join(x['text'] for x in group);age=c['start']-group[0]['start']
            changed=role_for(c['text'])[0]!=role_for(text)[0]
            if age>=8 or (age>=3 and (changed or re.search(r'[。！？!?]$',text))):groups.append(group);group=[]
        group.append(c)
    if group:groups.append(group)
    shots=[];used=set();total=round(duration*fps)
    for i,group in enumerate(groups):
        start=0 if i==0 else shots[-1]['end_time']
        end=(round(groups[i+1][0]['start']*fps)/fps) if i+1<len(groups) else total/fps
        text=''.join(c['text'] for c in group);role,template,reason=role_for(text,i==0)
        shot={'shot_id':f'S{i+1:03d}','start_time':start,'end_time':end,'duration':end-start,'narration':text,'narrative_role':role,
          'visual_description':reason+'；围绕口播主张展示证据或原创信息图','asset_type':'original_graphic','asset_id':None,
          'search_keywords':list(sorted(tokens(text),key=lambda t:(-len(t),t)))[:8], 'source_url':None,'local_asset_path':None,'source_in':None,'source_out':None,
          'template_id':template,'overlay_text':text[:24],'layout':'stacked' if i%2==0 else 'split','animation':{'speed':1,'style':'reveal'},'transition':'cut',
          'fallback':{'template_id':'T12','label':'原创解说图示'},'license_status':'original','status':'planned','review_status':'pending','locked':False,
          'cue_ids':[c['id'] for c in group],'selection_reason':reason,'data':None}
        shots.append(shot if i==0 else assign(shot,assets,used))
    result={'schema':'ai-storyboard-director-1','title':title,'version':1,'fps':fps,'width':timeline.get('width',1080),'height':timeline.get('height',1920),
       'duration':total/fps,'audio':copy.deepcopy(timeline.get('audio',{})),'timing_source':timing,'cues':cues,'shots':shots,
       'planner':'explainable_rules_no_paid_model','warnings':[]}
    result['warnings']=[{'shot_id':b['shot_id'],'code':'adjacent_template_repeat'} for a,b in zip(shots,shots[1:]) if a['template_id']==b['template_id']]
    validate(result);return result

def validate(board):
    fps=board['fps'];duration=board['duration'];shots=board['shots'];cues=board['cues']
    if not shots or not math.isfinite(duration) or duration<=0:raise ValueError('empty_storyboard')
    last=0;ids=set();assigned=[]
    for s in shots:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',s['shot_id']):raise ValueError('invalid_shot_id')
        if not all(isinstance(s.get(k),(int,float)) and math.isfinite(s[k]) for k in ['start_time','end_time','duration']):raise ValueError('invalid_shot_clock')
        if s['shot_id'] in ids:raise ValueError('duplicate_shot_id')
        ids.add(s['shot_id'])
        if abs(s['start_time']-last)>1e-6 or s['end_time']<=last or abs(s['duration']-(s['end_time']-last))>1e-6:raise ValueError('shot_gap_or_overlap')
        if abs(s['end_time']*fps-round(s['end_time']*fps))>1e-5:raise ValueError('shot_boundary_not_frame_aligned')
        if s['template_id'] not in TEMPLATES:raise ValueError('unsupported_template')
        if s['transition'] not in ['cut','fade']:raise ValueError('unsupported_transition')
        if s['transition']=='fade':raise ValueError('fade_transition_not_yet_supported_use_cut')
        if s['review_status'] not in ['pending','approved','changes_requested']:raise ValueError('invalid_review_status')
        if s['local_asset_path'] and s['license_status']!='approved':raise ValueError('unapproved_asset_binding')
        if s['asset_type']=='video' and not (isinstance(s['source_in'],(int,float)) and s['source_in']>=0 and s['source_out']>s['source_in'] and abs(s['source_out']-s['source_in']-s['duration'])<.001):raise ValueError('invalid_source_clock')
        related=[c for c in cues if c['id'] in s['cue_ids']]
        if normalize(s['narration'])!=normalize(''.join(c['text'] for c in related)):raise ValueError('narration_changed_requires_realignment')
        if any(c['start']<s['start_time']-1/fps or c['end']>s['end_time']+1/fps for c in related):raise ValueError('caption_outside_shot')
        assigned+=s['cue_ids'];last=s['end_time']
    if abs(last-duration)>1e-6:raise ValueError('storyboard_duration_mismatch')
    if assigned!=[c['id'] for c in cues]:raise ValueError('captions_missing_duplicated_or_reordered')
    return True
