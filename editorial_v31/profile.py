"""Read the single authoritative design library through a local opt-in path."""
import hashlib
import json
import os
import re
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1] / 'config/visual-library.local.json'
REQUIRED = (
    'STYLE_GUIDE.md', 'COMPOSITION_RULES.md', 'LAYOUT_RULES.md',
    'TYPOGRAPHY_RULES.md', 'ANNOTATION_RULES.md', 'MOTION_RULES.md', 'VISUAL_QA.md',
)

def configured_path(explicit=None):
    raw = explicit or os.environ.get('YINGKE_VISUAL_LIBRARY')
    if not raw and LOCAL.is_file():
        raw = json.loads(LOCAL.read_text())['library']
    if not raw:
        raise ValueError('未配置 Visual-Library 路径')
    return Path(raw).expanduser().resolve()

def load(explicit=None):
    root = configured_path(explicit)
    guide = (root.parent / 'AGENT_GUIDE.md').read_text(encoding='utf-8')
    style = root / 'style'
    if not all((style / name).is_file() for name in REQUIRED) or '3.1' not in guide:
        raise ValueError('设计指南或规范文件不完整')
    tables = [style / name for name in ('visual-tokens.json', 'layout-tokens.json')]
    texts = [path.read_text(encoding='utf-8') for path in tables]
    visual, layout = [json.loads(t) for t in texts]
    valid_colors = all(re.fullmatch(r'#[0-9a-fA-F]{6}', c) for c in visual['colors'].values())
    if (not valid_colors or visual['version'] != layout['version'] or layout['spacing'][0] != 8
            or layout['content_bottom'] + layout['caption_gap'] > layout['caption_top']
            or not 0 < layout['diversity']['max_family_share'] <= 1):
        raise ValueError('Visual-Library 颜色、版本或安全区参数无效')
    return {'visual': visual, 'layout': layout, 'source': str(root), 'version': visual['version'],
            'digest': hashlib.sha256(''.join(texts).encode()).hexdigest()}

def agent_files(explicit=None):
    p = load(explicit)
    root = Path(p['source'])
    files = [root.parent / 'AGENT_GUIDE.md', *(root / 'style' / name for name in REQUIRED)]
    if 'continuity' in p['layout']:
        files.insert(3, root / 'style/STORYBOARD_RULES.md')
    return files
