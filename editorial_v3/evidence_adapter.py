"""Copy explicitly approved evidence views into a new project asset index."""
import json
import shutil
from pathlib import Path
from PIL import Image
from news_evidence.store import Store
from storyboard_director.assets import from_evidence
from storyboard_director.planning import approved
from .render import digest

def import_views(store_root, index_path, bindings):
    """bindings maps exact existing view IDs to the tags for this story."""
    store_root, index_path = Path(store_root), Path(index_path)
    if not (store_root / "manifest.json").is_file() or not index_path.is_file():
        raise ValueError("证据库或目标资产索引不存在")
    store = Store(store_root)
    candidates = {a["asset_id"]:a for a in from_evidence(store) if approved(a)}
    data = json.loads(index_path.read_text())
    files = []
    for key, tags in bindings.items():
        if key not in candidates or key in data["assets"]:
            raise ValueError(f"证据未获授权或已存在：{key}")
        asset = candidates[key]
        source = Path(asset["local_path"])
        if source.suffix.lower() not in {".png",".jpg",".jpeg",".webp"} or digest(source) != asset["sha256"]:
            raise ValueError("证据格式或哈希不一致")
        relative = Path("evidence") / (key + source.suffix.lower())
        destination = index_path.parent / relative
        if destination.exists():
            raise FileExistsError(destination)
        with Image.open(source) as image:
            width,height = image.size
            transparent = "A" in image.mode
        entry = dict(path=str(relative),kind="evidence",tags=tags,source=asset["source_url"],
                     license=asset["license_basis"]["license_type"],
                     license_url=asset["license_basis"]["basis_url"],approved=True,
                     temporary=False,sha256=asset["sha256"],dimensions=[width,height],
                     transparent=transparent,author=asset.get("publisher"))
        for region in asset.get("highlight_regions",[]):
            if region.get("coordinate_space") == "view_pixels":
                x,y,w,h = [region[n] for n in ("x","y","width","height")]
                if 0 <= x < x+w <= width and 0 <= y < y+h <= height:
                    entry["highlight_normalized"] = [x/width,y/height,(x+w)/width,(y+h)/height]
                    break
        data["assets"][key] = entry
        files.append((source,destination))
    # Stage the new index last so failures cannot publish an unverified binding.
    for source,destination in files:
        destination.parent.mkdir(parents=True,exist_ok=True)
        with source.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src,dst)
    from news_evidence.store import write
    write(index_path,data)
    return list(bindings)
