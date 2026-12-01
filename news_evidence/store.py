"""Immutable capture files, provenance, rights receipts and safe fallbacks."""
import hashlib,json,os,shutil,uuid
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit

STATUSES={'approved','reference_only','pending_review','rejected'}

def now():return datetime.now(timezone.utc).isoformat()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(value,ensure_ascii=False,indent=2) if isinstance(value,(dict,list)) else value
    temporary=path.with_name('.'+path.name+'.'+uuid.uuid4().hex[:8])
    temporary.write_text(raw,encoding='utf-8');os.replace(temporary,path)

def clean_url(value,allow_local=False):
    p=urlsplit(value)
    if p.scheme not in ['http','https'] or not p.hostname or p.username or p.password:raise ValueError('public_http_url_required')
    if not allow_local and p.hostname in ['localhost','127.0.0.1','::1']:raise ValueError('public_http_url_required')
    if p.hostname.lower() in ['x.com','www.x.com','twitter.com','www.twitter.com','mobile.twitter.com','mobile.x.com']:
        import re
        match=re.fullmatch(r'/([^/]+)/status/(\d+)(?:/.*)?',p.path)
        if not match:raise ValueError('single_x_status_url_required')
        return 'https://x.com/'+match[1]+'/status/'+match[2]
    return urlunsplit((p.scheme,p.netloc,p.path,p.query,''))

class Store:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.catalog=self.root/'manifest.json'
        self.data=json.loads(self.catalog.read_text()) if self.catalog.exists() else {'schema':'news-evidence-1','assets':[]}

    def allocate(self,url,kind):
        asset_id='NE-'+uuid.uuid4().hex[:12];directory=self.root/asset_id;directory.mkdir()
        asset={'asset_id':asset_id,'asset_type':kind,'title':None,'source_url':url,'publisher':None,'author':None,'published_at':None,'accessed_at':now(),'local_path':asset_id,'capture_status':'pending','capture_verified':False,'license_type':'unverified','commercial_use_allowed':None,'attribution_required':True,'permission_verified':False,'usage_status':'reference_only','usage_conditions':None,'rights_receipt':None,'views':[],'highlight_regions':[],'evidence_text':'','summary':None,'summary_verified':False,'suggested_start_time':None,'suggested_end_time':None,'related_scene':None,'fallback_asset':'original_summary','notes':[]}
        return asset,directory

    def save(self,asset):
        known=next((a for a in self.data['assets'] if a['asset_id']==asset['asset_id']),None)
        if known is not None:self.data['assets'][self.data['assets'].index(known)]=asset
        else:self.data['assets'].append(asset)
        write(self.root/asset['local_path']/'metadata.json',asset);write(self.catalog,self.data)
        return asset

    def get(self,asset_id):
        return next(a for a in self.data['assets'] if a['asset_id']==asset_id)

    def path(self,relative):
        path=(self.root/relative).resolve()
        if self.root not in path.parents:raise ValueError('asset_path_outside_store')
        return path

    def log(self,asset_id,code,**details):
        # Codes and bounded diagnostics only, no cookies/auth state/provider bodies.
        event={'at':now(),'asset_id':asset_id,'code':code,**details}
        with (self.root/'events.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(event,ensure_ascii=False)+'\n')

    def approve(self,asset_id,receipt):
        required=['basis_url','license_type','reviewed_at','reviewed_by','allowed_views','conditions']
        if any(not receipt.get(k) for k in required) or receipt.get('permission_verified') is not True:raise ValueError('incomplete_rights_receipt')
        asset=self.get(asset_id)
        view_ids={v['view_id'] for v in asset['views']}
        if not set(receipt['allowed_views'])<=view_ids:raise ValueError('rights_scope_contains_unknown_view')
        if not asset.get('capture_verified'):raise ValueError('capture_not_verified')
        asset.update(usage_status='approved',permission_verified=True,license_type=receipt['license_type'],commercial_use_allowed=receipt.get('commercial_use_allowed'),usage_conditions=receipt['conditions'],rights_receipt=receipt)
        self.log(asset_id,'rights_receipt_recorded',allowed_views=receipt['allowed_views']);return self.save(asset)

    def can_publish(self,asset,view_id):
        r=asset.get('rights_receipt') or {}
        if not (asset.get('usage_status')=='approved' and asset.get('permission_verified') is True and asset.get('commercial_use_allowed') is True and asset.get('capture_verified') is True and r.get('permission_verified') is True and r.get('basis_url') and view_id in r.get('allowed_views',[])):return False
        view=next((v for v in asset['views'] if v['view_id']==view_id),None)
        return bool(view and self.path(view['file']).is_file() and sha(self.path(view['file']))==view['sha256'])

    def import_screenshot(self,url,image,metadata=None):
        from PIL import Image
        asset,directory=self.allocate(clean_url(url),'manual_screenshot')
        # Re-encode a copy; keep original bytes for traceability.
        source=Path(image);shutil.copy2(source,directory/('original'+source.suffix.lower()))
        im=Image.open(source);im.load();im.convert('RGBA').save(directory/'manual.png')
        fields=metadata or {}
        for key in ['title','publisher','author','published_at','evidence_text']:
            if key in fields:asset[key]=fields[key]
        asset.update(capture_status='manual_import',capture_verified=fields.get('capture_verified') is True,metadata_origin='user_supplied_not_dom_verified')
        asset['views']=[{'view_id':'manual','file':asset['local_path']+'/manual.png','width':im.width,'height':im.height,'sha256':sha(directory/'manual.png'),'highlight_regions':[],'coordinate_space':'view_pixels'}]
        self.log(asset['asset_id'],'manual_screenshot_imported');return self.save(asset)
