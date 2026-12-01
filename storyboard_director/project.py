"""Versioned storyboard editing. Locked shots and original audio remain intact."""
import copy, hashlib, json, os, re, threading, uuid
from pathlib import Path
from .planning import plan, validate, role_for, TEMPLATES

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_name('.'+path.name+uuid.uuid4().hex[:8])
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2) if not isinstance(data,str) else data,encoding='utf-8');os.replace(temp,path)

class Project:
    def __init__(self,path):
        self.root=Path(path).resolve();self.lock=threading.RLock();self._redo=[]
        self.board=json.loads((self.root/'storyboard.json').read_text())
        self.assets=json.loads((self.root/'source_manifest.json').read_text())['assets']
        validate(self.board)

    @classmethod
    def create(cls,path,timeline,title,assets=(),script=None):
        root=Path(path).resolve();root.mkdir(parents=True,exist_ok=False)
        for d in ['versions','shots','screenshots','source_assets','video_clips','motion_assets','motion_sources','audio','subtitles','renders']:(root/d).mkdir()
        board=plan(timeline,title,assets,script)
        for asset in assets:
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',asset.get('asset_id','')):raise ValueError('invalid_asset_id')
        save(root/'source_manifest.json',{'assets':list(assets)})
        save(root/'storyboard.json',board);p=cls(root);p.persist('initial_plan');return p

    def persist(self,reason):
        validate(self.board)
        save(self.root/'storyboard.json',self.board)
        save(self.root/'versions'/f"{self.board['version']:06d}.json",{'reason':reason,'board':self.board})
        lines=['# '+self.board['title'],'',f"时长 {self.board['duration']:.3f}s · {len(self.board['shots'])}镜头 · v{self.board['version']}",f"规划方式：{self.board['planner']}；时间来源：{self.board['timing_source']}",'']
        for s in self.board['shots']:
            lines += [f"## {s['shot_id']} | {s['start_time']:.3f}–{s['end_time']:.3f}",s['narration'],f"模板 {s['template_id']} · {s['selection_reason']} · {s['license_status']} · {s['review_status']}",s['visual_description'],'']
        save(self.root/'storyboard.md','\n'.join(lines))

    def commit(self,board,reason):
        validate(board);board['version']=self.board['version']+1;self.board=board;self.persist(reason)

    def edit(self,shot_id,changes,expected_version=None):
        with self.lock:
            if expected_version is not None and expected_version!=self.board['version']:raise ValueError('stale_version_reload_project')
            b=copy.deepcopy(self.board);s=next(x for x in b['shots'] if x['shot_id']==shot_id)
            if s['locked'] and set(changes)!={'locked'}:raise ValueError('shot_locked')
            allowed={'overlay_text','visual_description','template_id','layout','animation','transition','locked','review_status','asset_id'}
            if set(changes)-allowed:raise ValueError('unsupported_edit_or_audio_realignment_required')
            if 'asset_id' in changes:
                from .planning import approved
                asset=next((a for a in self.assets if a['asset_id']==changes['asset_id']),None)
                if not asset or not approved(asset):raise ValueError('asset_not_approved')
                if any(x['asset_id']==asset['asset_id'] and x['shot_id']!=shot_id for x in b['shots']):raise ValueError('repeated_asset_requires_explicit_narrative_review')
                s.update(asset_id=asset['asset_id'],asset_type=asset['asset_type'],local_asset_path=asset['local_path'],source_url=asset.get('source_url'),license_status='approved',license_basis=asset['license_basis'])
                if asset['asset_type']=='video':s.update(source_in=asset.get('source_in',0),source_out=asset.get('source_in',0)+s['duration'])
                else:s.update(source_in=None,source_out=None)
            for k,v in changes.items():
                if k!='asset_id':s[k]=v
            if len(s['overlay_text'])>100 or len(s['visual_description'])>2000:raise ValueError('text_too_long')
            if type(s['locked']) is not bool:raise ValueError('invalid_lock')
            if s['layout'] not in ['stacked','split','full']:raise ValueError('invalid_layout')
            a=s['animation']
            if set(a)-{'speed','style'} or not isinstance(a.get('speed',1),(int,float)) or not .25<=a.get('speed',1)<=3 or a.get('style','reveal') not in ['reveal','static']:raise ValueError('invalid_animation')
            self._redo=[];self.commit(b,'edit:'+shot_id);return self.board

    def regenerate(self,shot_id=None):
        with self.lock:
            b=copy.deepcopy(self.board)
            for i,s in enumerate(b['shots']):
                if s['locked'] or (shot_id and s['shot_id']!=shot_id):continue
                role,template,reason=role_for(s['narration'],i==0)
                s.update(narrative_role=role,template_id='T09' if s['asset_type']=='video' else template,selection_reason=reason,status='planned',review_status='pending')
            self._redo=[];self.commit(b,'regenerate_unlocked');return self.board

    def import_plan(self,proposal):
        """Current chat model may propose visuals, but cannot move the audio clock."""
        with self.lock:
            b=copy.deepcopy(self.board);shots=copy.deepcopy(proposal['shots'])
            for old in b['shots']:
                if old['locked'] and next((s for s in shots if s['shot_id']==old['shot_id']),None)!=old:raise ValueError('import_changes_locked_shot')
            b['shots']=shots;b['planner']='chat_import_validated';validate(b)
            self._redo=[];self.commit(b,'import_chat_plan');return self.board

    def undo(self):
        with self.lock:
            versions=sorted((self.root/'versions').glob('*.json'));current=self.board
            candidates=[json.loads(p.read_text()) for p in versions[:-1]]
            if not candidates:raise ValueError('nothing_to_undo')
            # The restore is a new auditable version; repeated undo follows its target.
            cursor=self.board.get('_undo_cursor',len(versions)-1)-1
            if cursor<0:raise ValueError('nothing_to_undo')
            target=copy.deepcopy(json.loads(versions[cursor].read_text())['board']);target['_undo_cursor']=cursor
            self._redo.append(copy.deepcopy(current));self.commit(target,'undo');return self.board

    def redo(self):
        with self.lock:
            if not self._redo:raise ValueError('nothing_to_redo')
            target=self._redo.pop();target.pop('_undo_cursor',None);self.commit(target,'redo');return self.board

    def boundary(self,left_id,end):
        with self.lock:
            b=copy.deepcopy(self.board);i=next(i for i,s in enumerate(b['shots']) if s['shot_id']==left_id)
            if i+1>=len(b['shots']):raise ValueError('final_boundary_is_audio_duration')
            left,right=b['shots'][i:i+2]
            if left['locked'] or right['locked']:raise ValueError('adjacent_shot_locked')
            fps=b['fps'];end=round(float(end)*fps)/fps
            if not left['start_time']<end<right['end_time']:raise ValueError('boundary_outside_adjacent_shots')
            cues=[c for c in b['cues'] if c['id'] in left['cue_ids']+right['cue_ids']]
            if any(c['start']+1/fps<end<c['end']-1/fps for c in cues):raise ValueError('boundary_splits_spoken_caption')
            left['end_time']=end;right['start_time']=end
            for s in [left,right]:
                selected=[c for c in cues if s['start_time']-1/fps<=c['start']<s['end_time']-1/fps/2]
                if not selected:raise ValueError('shot_must_keep_narration')
                s.update(duration=s['end_time']-s['start_time'],cue_ids=[c['id'] for c in selected],narration=''.join(c['text'] for c in selected))
                if s['asset_type']=='video':s['source_out']=s['source_in']+s['duration']
            self._redo=[];self.commit(b,'boundary:'+left_id);return self.board
