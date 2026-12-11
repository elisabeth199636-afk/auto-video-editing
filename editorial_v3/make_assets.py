"""Rebuild the temporary original materials and prepare two licensed photos."""
import hashlib
import json
import random
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).with_name("visual-assets")
INK = "#24221e"
PAPER = "#f2ead9"
GOLD = "#f5be39"

def build(photos):
    assets = {}
    def register(key, path, kind, tags, source="本项目原创", license="本项目原创，可随模块使用", **kw):
        p = ROOT / path
        record = dict(path=path, kind=kind, tags=tags, source=source, license=license, approved=True,
                      temporary=True, sha256=hashlib.sha256(p.read_bytes()).hexdigest(), **kw)
        if p.suffix in (".jpg", ".png"):
            with Image.open(p) as image:
                record.update(dimensions=list(image.size), transparent="A" in image.mode)
        else:
            record.update(dimensions=None, transparent=False)
        assets[key] = record

    rng = random.Random(172)
    for name, base in (("paper", PAPER), ("grain", "#24211e"), ("grid", PAPER), ("halftone", PAPER), ("newsprint", "#ded4bd"), ("flat", GOLD)):
        size = (540, 960)
        img = Image.new("RGB", size, base)
        if name != "flat":
            noise = Image.new("L", size)
            noise.putdata([rng.randrange(0, 256) for _ in range(size[0] * size[1])])
            img = Image.blend(img, noise.convert("RGB"), .045 if name == "grain" else .055)
        d = ImageDraw.Draw(img)
        if name == "grid":
            for x in range(0, 540, 24): d.line((x,0,x,960), fill="#e0d7c4")
            for y in range(0, 960, 24): d.line((0,y,540,y), fill="#e0d7c4")
        if name in ("halftone", "newsprint"):
            for y in range(0, 960, 9):
                for x in range(0, 540, 9):
                    radius = 1 if name == "newsprint" else int((x / 540) * 3)
                    if radius: d.ellipse((x,y,x+radius*2,y+radius*2), fill="#cfc2a6")
            if name == "newsprint":
                for x in (100, 270, 440): d.line((x,0,x,960),fill="#c7bda9")
        rel = f"textures/{name}.png"
        img.save(ROOT / rel, optimize=True)
        register(name, rel, "texture", ["背景", "纸张", name])

    drawings = {
        "ink-arrow": ('<path d="M12 87 Q102 12 230 48 M193 11 L232 48 L184 72"/>', [(12,87),(32,71),(57,56),(88,44),(124,38),(161,36),(194,40),(230,48)], [(193,11),(232,48),(184,72)]),
        "ink-underline": ('<path d="M12 69 Q108 41 229 63 M25 88 Q129 71 216 83"/>', [(12,69),(50,59),(93,54),(138,53),(184,57),(229,63)], [(25,88),(75,82),(131,78),(174,79),(216,83)]),
        "ink-circle": ('<ellipse cx="123" cy="56" rx="105" ry="43" transform="rotate(-8 123 56)"/>', None, None),
        "ink-dash": ('<path stroke-dasharray="15 14" d="M12 60 L232 60"/>', None, None),
        "ink-connect": ('<path d="M12 92 L110 92 L110 32 L232 32"/>', [(12,92),(110,92),(110,32),(232,32)], None),
        "ink-highlight": ('<path stroke="#f5be39" stroke-width="45" d="M18 70 Q127 45 224 57"/>', [(18,70),(65,60),(115,53),(170,53),(224,57)], None),
    }
    for key, (markup, a, b) in drawings.items():
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 244 112"><g fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">{markup}</g></svg>'
        (ROOT / f"markers/{key}.svg").write_text(svg)
        img = Image.new("RGBA", (244,112))
        d = ImageDraw.Draw(img)
        if key == "ink-circle":
            d.ellipse((12,13,232,99),outline=INK,width=6)
        elif key == "ink-dash":
            for x in range(12,225,28): d.line((x,60,x+15,60),fill=INK,width=6)
        else:
            d.line(a,fill=GOLD if key == "ink-highlight" else INK,width=44 if key=="ink-highlight" else 6,joint="curve")
            if b: d.line(b,fill=INK,width=6,joint="curve")
        rel = f"markers/{key}.png"
        img.save(ROOT / rel)
        register(key, rel, "mark", ["标记",key], editable_svg=f"markers/{key}.svg")

    layer = Image.new("RGBA",(420,310))
    d = ImageDraw.Draw(layer)
    d.polygon(((12,101),(280,20),(409,113),(149,200)), fill=PAPER, outline=INK, width=4)
    d.polygon(((12,149),(280,68),(409,161),(149,248)), fill="#8d9b8a", outline=INK, width=4)
    d.polygon(((12,196),(280,116),(409,209),(149,296)), fill=GOLD, outline=INK, width=4)
    layer.save(ROOT / "objects/layers.png")
    register("layers","objects/layers.png","object",["图层","图片","SVG","技术","图形"])
    mask = Image.new("L",(1080,300),0)
    d = ImageDraw.Draw(mask)
    edge = [(x,233+rng.randrange(-24,25)) for x in range(0,1081,18)]
    d.polygon([(0,0),(1080,0),*reversed(edge)],fill=255)
    mask.save(ROOT / "masks/torn-paper.png")
    register("torn-paper","masks/torn-paper.png","mask",["撕纸","转场"])

    for key, name, author, url, tags in (
        ("desk","desk.jpg","Radek Grzybowski","https://commons.wikimedia.org/wiki/File:Laptop_on_a_desk.jpg",["电脑","设计","桌面","编辑","Photoshop"]),
        ("camera","camera.jpg","Chris Lawton","https://commons.wikimedia.org/wiki/File:Vintage_canon_camera_on_wooden_table_(Unsplash).jpg",["摄影","电商","产品","商品"]),
    ):
        im = ImageOps.exif_transpose(Image.open(photos/name)).convert("RGB")
        im.thumbnail((1400,1400),Image.Resampling.LANCZOS)
        rel = f"photography/{name}"
        im.save(ROOT / rel,quality=89,optimize=True)
        register(key,rel,"photo",tags,url,"CC0 1.0",author=author,license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                 derived="缩图；渲染时允许裁切与黑白处理")
    camera = Image.open(ROOT/"photography/camera.jpg").convert("RGBA")
    outline = [(22,65),(30,50),(51,46),(66,35),(110,37),(127,20),(165,18),(189,38),(220,39),(235,31),(256,36),(263,48),(271,52),(273,67),(263,80),(257,143),(241,149),(208,147),(197,159),(179,169),(143,170),(124,162),(109,147),(38,146),(32,127),(29,84)]
    alpha = Image.new("L",camera.size,0)
    ImageDraw.Draw(alpha).polygon([(round(x*camera.width/300),round(y*camera.height/204)) for x,y in outline],fill=255)
    camera.putalpha(alpha)
    camera.crop(alpha.getbbox()).save(ROOT / "photography/camera-cutout.png",optimize=True)
    register("camera-cutout","photography/camera-cutout.png","photo",["商品","透明","抠图"],assets["camera"]["source"],"CC0 1.0",
             author="Chris Lawton",license_url=assets["camera"]["license_url"],derived="基于 CC0 照片手工遮罩抠图")

    blog = "https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/"
    cloud = "https://cloud.google.com/blog/products/ai-machine-learning/announcing-nano-banana-3"
    evidence = {
        "google-blog": ("Google · The Keyword","2026.12.08","Introducing Nano Banana 3","Split any image into layers","从背景、物体、文字开始拆分",blog),
        "google-cloud": ("Google Cloud Blog","2026.12.09","Announcing Nano Banana 3","Split images into reusable layers","设计资产可以继续修改和复用",cloud),
        "google-svg": ("Google Cloud Blog","2026.12.09","Technical announcement","Layered SVG with live editable text","保留可编辑文字的分层 SVG",cloud),
    }
    for key,(publisher,date,title,quote,note,url) in evidence.items():
        rel = f"evidence/{key}.json"
        (ROOT/rel).write_text(json.dumps(dict(publisher=publisher,date=date,title=title,quote=quote,note=note),
                                          ensure_ascii=False,indent=2))
        register(key,rel,"evidence",["Google","发布","官方","设计流程","图层","SVG"],url,"原文短引及原创转述，未复制报道截图；短引仅用于报道说明",
                 scope="sample", use_scope="本视频证据展示，第三方文本权利不转授")
    for key,payload in (
        ("launch-timeline",dict(verified=True, source_url=blog, secondary_source_url=cloud, mode="timeline",
            points=[dict(label="Google 发布", value="12/08"),dict(label="Google Cloud 技术说明",value="12/09")])),
        ("output-map",dict(verified=True, source_url=blog, mode="comparison",
            points=[dict(label="扁平输出",value="成品图"),dict(label="可继续编辑",value="图层文件")])),
    ):
        rel = f"evidence/{key}.json"
        (ROOT/rel).write_text(json.dumps(payload,ensure_ascii=False,indent=2))
        register(key,rel,"data",["发布","时间","图层","交付"],blog,"原始事实／原创图解",scope="sample")
    (ROOT/"index.json").write_text(json.dumps({"schema":1,"assets":assets},ensure_ascii=False,indent=2)+"\n")

if __name__ == "__main__":
    build(Path(sys.argv[1]))
