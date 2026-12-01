"""Check public source snapshot only. Private workstation baselines are excluded."""
import hashlib,json,sys
from pathlib import Path

root=Path(__file__).resolve().parent;manifest=root/'config/source-snapshot.json'
if not manifest.exists():
    print(json.dumps({'status':'not_configured','scope':'public source snapshot only'}));raise SystemExit(2)
data=json.loads(manifest.read_text());failures=[]
for name,digest in data['files'].items():
    path=root/name
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:failures.append(name)
print(json.dumps({'scope':'public source snapshot; not private 676-file workstation baseline','checked':len(data['files']),'unchanged':len(data['files'])-len(failures),'failures':failures},ensure_ascii=False,indent=2))
raise SystemExit(bool(failures))
