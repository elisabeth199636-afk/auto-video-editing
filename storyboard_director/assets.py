"""Adapters for existing evidence and permissioned local media. No downloader."""
import json,subprocess
from pathlib import Path
from tts2_extension.client import FF
from .planning import approved
from .project import digest

def from_evidence(store):
    result=[]
    for asset in store.data['assets']:
        for v in asset.get('views',[]):
            allowed=store.can_publish(asset,v['view_id'])
            result.append({'asset_id':asset['asset_id']+'-'+v['view_id'],'asset_type':'x_screenshot' if 'x' in asset['asset_type'] else 'news_screenshot',
              'local_path':str(store.path(v['file'])),'source_url':asset['source_url'],'description':asset.get('evidence_text') or asset.get('title') or '',
              'publisher':asset.get('publisher'),'published_at':asset.get('published_at'),'accessed_at':asset.get('accessed_at'),
              'license_status':'approved' if allowed else 'reference_only','permission_verified':allowed,'context_verified':asset.get('capture_verified') is True,
              'license_basis':asset.get('rights_receipt'),'sha256':v['sha256'],'highlight_regions':v.get('highlight_regions',[])})
    return result

def cut(asset,target,source_in,source_out):
    if not approved(asset):raise ValueError('video_permission_required')
    from .rendering import probe,safe_env
    if not 0<=source_in<source_out<=float(probe(asset['local_path'])['format']['duration']):raise ValueError('source_clock_out_of_bounds')
    if digest(asset['local_path'])!=asset.get('sha256'):raise ValueError('source_integrity_failed')
    target=Path(target)
    if target.exists():raise FileExistsError('original_or_existing_clip_protected')
    subprocess.run([FF,'-v','error','-nostdin','-n','-ss',str(source_in),'-i',asset['local_path'],'-t',str(source_out-source_in),'-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p',str(target)],check=True,capture_output=True,env=safe_env())
    return {'file':str(target),'source_url':asset.get('source_url'),'source_in':source_in,'source_out':source_out,'sha256':digest(target)}
