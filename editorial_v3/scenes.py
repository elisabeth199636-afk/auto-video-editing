"""Six local scene components sharing one surface, typography and asset contract."""
import hashlib
import json
import math
import subprocess
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1080, 1920
PAPER, INK, GOLD, GREEN = "#f3ecdd", "#25221d", "#f5bf39", "#586957"
BLUE, FAINT, WHITE = "#a0a997", "#a69e8c", "#fffaf0"
SERIF = "/System/Library/Fonts/Times.ttc"
SANS = "/System/Library/Fonts/HelveticaNeue.ttc"

def ease(q):
    return 1 - (1 - max(0, min(1, q))) ** 3

class Library:
    def __init__(self, index, cache):
        self.index = Path(index).resolve()
        self.assets = json.loads(self.index.read_text())["assets"]
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)

    @lru_cache(maxsize=48)
    def path(self, key):
        asset = self.assets[key]
        path = (self.index.parent / asset["path"]).resolve()
        path.relative_to(self.index.parent)
        if not asset.get("approved") or not asset.get("license") or not asset.get("source"):
            raise ValueError(f"缺少素材使用依据：{key}")
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != asset["sha256"]:
            raise ValueError(f"素材缺失或哈希不匹配：{key}")
        return path

    @lru_cache(maxsize=18)
    def image(self, key):
        path = self.path(key)
        if path.suffix.lower() == ".svg":
            cached = self.cache / (self.assets[key]["sha256"] + ".png")
            if not cached.exists():
                subprocess.run(["sips", "-s", "format", "png", str(path), "--out", str(cached)],
                               check=True, capture_output=True, timeout=30)
            path = cached
        with Image.open(path) as img:
            out = ImageOps.exif_transpose(img).convert("RGBA" if "A" in img.mode else "RGB")
        out.thumbnail((1500, 1500), Image.Resampling.LANCZOS)
        return out

    @lru_cache(maxsize=12)
    def json(self, key):
        return json.loads(self.path(key).read_text())

class Canvas:
    def __init__(self, library, font, plan, shot):
        self.lib, self.font, self.plan, self.shot = library, font, plan, shot
        self.scene = shot["scene"]
        self.assets = shot.get("assets", [])
        self.title = shot.get("title", "")
        self.sub = shot.get("sub", "")
        self.dark = self.scene in {"type", "broll"}
        self.ink = PAPER if self.dark else INK
        self.surface = self.pick("texture", "grain" if self.dark else "paper")
        self.base = self.lib.image(self.surface).resize((W, H), Image.Resampling.BILINEAR).convert("RGB")
        self.header = shot.get("kicker") or ""
        self.layout = shot.get("layout", "")
        self.photo = self.pick("photo", None)
        self.caption_items = [
            (c["start"], c["end"], self.caption(c["text"]))
            for c in plan["cues"]
            if c["end"] >= shot["start_frame"] / plan["fps"] and c["start"] <= shot["end_frame"] / plan["fps"]
        ]

    def pick(self, kind, default=None):
        return next((a for a in self.assets if self.lib.assets[a]["kind"] == kind), default)

    @lru_cache(maxsize=22)
    def face(self, size, family="cn"):
        return ImageFont.truetype({"cn":self.font,"serif":SERIF,"sans":SANS}[family],size,
                                  index=1 if family == "serif" else 0)

    @lru_cache(maxsize=50)
    def sprite(self, text, size, color, width=920, family="cn", spacing=9):
        f = self.face(size,family)
        lines = []
        for line in text.split("\n"):
            units = line.split(" ") if family in {"serif","sans"} else list(line)
            sep = " " if family in {"serif","sans"} else ""
            part = ""
            for unit in units:
                trial = part + (sep if part else "") + unit
                if part and f.getlength(trial) > width:
                    lines.append(part)
                    part = unit
                else:
                    part = trial
            lines.append(part)
        line_step = int(size*1.12)+spacing
        sw = max(1, min(width+20, math.ceil(max(f.getlength(s) for s in lines))+10))
        tile = Image.new("RGBA", (sw, len(lines)*line_step+12))
        draw = ImageDraw.Draw(tile)
        for i,line in enumerate(lines):
            draw.text((4,i*line_step+2),line,font=f,fill=color,anchor="lt",stroke_width=1 if size>=80 else 0)
        return tile

    def text(self, im, text, x, y, size=44, color=None, width=900, family="cn", reveal=1):
        if not text:
            return
        tile = self.sprite(text,size,color or self.ink,width,family)
        if reveal < 1:
            tile = tile.crop((0,0,max(1,round(tile.width*reveal)),tile.height))
        im.paste(tile,(round(x),round(y)),tile)

    def caption(self, text):
        tile = self.sprite(text.replace("\n",""),43,WHITE,800)
        caption = Image.new("RGBA",(tile.width+42,tile.height+17),(28,26,21,245))
        caption.alpha_composite(tile,(19,5))
        return caption

    @lru_cache(maxsize=15)
    def photograph(self,key,w,h,mono,crop):
        src = self.lib.image(key)
        if src.mode == "RGBA":
            return ImageOps.contain(src,(w,h),Image.Resampling.BICUBIC)
        # Slight camera offsets are cached. They complement each scene's primary animation.
        out=ImageOps.fit(src,(w,h),Image.Resampling.BICUBIC,centering=crop)
        return ImageOps.colorize(ImageOps.grayscale(out),"#23211e","#f8f0df") if mono else out

    def photo_at(self, im, key, xy, size, mono=False, crop=(.5,.5), border=0, video=None):
        if video is not None:
            tile = ImageOps.fit(video,size,Image.Resampling.BILINEAR,centering=crop)
        else:
            tile = self.photograph(key,*size,mono,crop)
        x,y=map(round,xy)
        if border:
            ImageDraw.Draw(im).rectangle((x-border,y-border,x+tile.width+border,y+tile.height+border),fill=WHITE)
        im.paste(tile,(x,y),tile if tile.mode=="RGBA" else None)

    def source(self, im, key, x=65, y=1380, color=None):
        asset=self.lib.assets[key]
        label=asset.get("author") or urlsplit(asset["source"]).netloc
        self.text(im,label+("  /  CC0" if asset["license"]=="CC0 1.0" else ""),x,y,25,color or self.ink,width=940)

    @lru_cache(maxsize=14)
    def mark_tile(self,key,width):
        a=self.lib.image(key)
        return a.resize((width,round(a.height*width/a.width)),Image.Resampling.LANCZOS)

    def mark(self,im,key,x,y,w,reveal=1):
        a=self.mark_tile(key,w)
        if reveal<1:a=a.crop((0,0,max(1,round(a.width*reveal)),a.height))
        im.paste(a,(round(x),round(y)),a.getchannel("A") if a.mode=="RGBA" else None)

    def heading(self, im, t, y=249, size=105, x=62):
        self.text(im,self.header,x,y-88,34,self.ink,width=930)
        self.text(im,self.title,x,y+round(26*(1-ease(t/.4))),size,width=938)

    def collage(self,im,t,video):
        d = ImageDraw.Draw(im)
        q=ease(t/.53)
        cutout=self.layout in {"cutout","triptych"}
        opening=self.layout=="opening"
        d.polygon([(0,840),(803,597),(1080,745),(1080,1510),(0,1500)],fill=GOLD)
        d.polygon([(0,1238),(466,1098),(1080,1270),(1080,1513),(0,1513)],fill="#c9c8b5")
        self.heading(im,t,y=263,size=122 if opening else 102)
        if cutout:
            for x,y in [(72,825),(455,695),(760,845)]:
                for n in range(5):
                    d.line((x+n*35,y,x+n*35,y+235), fill="#d6a743",width=2)
            if self.layout=="triptych" and self.photo:
                for i,(x,y,fill,tag) in enumerate([(62,770,WHITE,"详情页"),(393,699,GREEN,"广告"),(722,830,WHITE,"橱窗")]):
                    r=ease((t-.16*i)/.48)
                    yy=y+round(180*(1-r))
                    d.rectangle((x,yy,x+279,yy+360),fill=fill)
                    self.photo_at(im,self.photo,(x+9,yy+63),(266,217))
                    self.text(im,tag,x+25,yy+288,35,WHITE if i==1 else INK,width=220)
                self.mark(im,"ink-arrow",544,1161,324,ease((t-.47)/.51))
            else:
                if self.photo:
                    self.photo_at(im,self.photo,(205+110*(1-q),675+67*(1-q)),(726,590))
                self.mark(im,"ink-circle",123,1000,536,ease((t-.27)/.6))
        else:
            if self.photo:
                photo_y=775 if opening else 655
                self.photo_at(im,self.photo,(80-88*(1-q),photo_y+55*(1-q)),(769,515),True,border=13)
            layer=self.pick("object","layers")
            self.mark(im,layer,584+140*(1-q),860-22*q,410)
            if self.layout=="versions":
                d.rectangle((652,935,1020,1133),fill=GREEN)
                self.text(im,"VERSION B",692,1000,43,WHITE,family="sans")
            self.mark(im,"ink-arrow",54,1130,305,ease((t-.29)/.55))
        if self.sub:
            self.text(im,self.sub,62,1305,45,INK,width=905)
        if self.photo:
            self.source(im,self.photo,y=1422,color=INK)

    def broll(self,im,t,video):
        key=self.photo or self.pick("video")
        if not key:raise ValueError("实拍镜头缺少授权素材")
        d=ImageDraw.Draw(im)
        q=ease(t/.55)
        split=self.layout=="split"
        # Keep the original photograph as the dominant image, with a staging crop.
        height=830 if split else 1140
        pan=round(min(t/2.9,1)*5)
        self.photo_at(im,key,(0,0),(W,height),mono=key!="camera",crop=(.46+pan*.012,.46+pan*.012),video=video)
        d.polygon([(0,height-120),(1080,height-285),(1080,1510),(0,1510)],fill=INK)
        d.rectangle((62,height-90,62+round(272*q),height-78),fill=GOLD)
        self.text(im,self.header,61,height-48,35,GOLD,width=940)
        self.text(im,self.title,60,height+16,101 if not split else 112,width=958)
        self.text(im,self.sub,64,height+170,42,PAPER,width=940)
        self.source(im,key,y=1470)
        if split:
            self.mark(im,"layers",657,1132,365)

    @lru_cache(maxsize=5)
    def document_tile(self,key):
        data=self.lib.json(key)
        tile=Image.new("RGB",(902,730),WHITE)
        d=ImageDraw.Draw(tile)
        self.text(tile,data["publisher"],42,44,35,INK,width=800)
        self.text(tile,data["date"],42,103,27,GREEN,width=800,family="sans")
        d.line((43,157,843,157),fill=FAINT,width=2)
        self.text(tile,data["title"],42,208,63,INK,width=805,family="serif")
        d.line((43,407,852,407),fill=FAINT,width=2)
        return tile

    def document(self,im,t,video):
        key=self.pick("evidence")
        if not key:raise ValueError("缺少证据素材")
        d=ImageDraw.Draw(im)
        self.heading(im,t,y=241,size=99)
        q=ease(t/.42)
        y=558+round((1-q)*63)
        x=86
        d.polygon([(56,y+46),(1000,y-18),(1010,y+690),(76,y+741)],fill="#d7c6a3")
        if self.lib.path(key).suffix.lower()!=".json":
            self.photo_at(im,key,(x,y),(900,687),border=6)
            reg=self.lib.assets[key].get("highlight_normalized")
            if reg and t>.35:
                a,b,c,e=reg
                d.rectangle((x+900*a,y+687*b,x+900*c,y+687*e),outline=GOLD,width=8)
            self.source(im,key,y=1340)
            return
        data=self.lib.json(key)
        doc=self.document_tile(key)
        im.paste(doc,(x,y))
        d.rectangle((x+42,y+436,x+42+round(814*ease((t-.53)/.72)),y+574),fill=GOLD)
        self.text(im,data["quote"],x+58,y+450,56,INK,width=760,family="serif")
        self.text(im,"原文摘录  /  "+urlsplit(self.lib.assets[key]["source"]).netloc,x+42,y+645,27,GREEN,width=805)
        self.text(im,data["note"],65,1330,42,INK,width=914)
        if self.shot.get("layout")=="detail" and t>1.3:
            shift=round((1-ease((t-1.3)/.43))*65)
            y0=y+402+shift
            d.line((x+771,y+432,979,y0+64),fill=INK,width=4)
            d.rectangle((66,y0,1009,y0+201),fill=GOLD,outline=INK,width=5)
            self.text(im,data["quote"],91,y0+35,65,INK,width=880,family="serif")

    def concept(self,im,t,video):
        d=ImageDraw.Draw(im)
        multilined="\n" in self.title
        self.heading(im,t,y=266,size=96 if multilined else 111)
        d.polygon([(0,804),(1080,498),(1080,1110),(0,1405)],fill="#dfd4ba")
        colors=[GOLD,"#849486","#f8f0dd"]
        names=["背景","物体","文字"]
        q=ease(t/.88)
        target=self.layout=="target"
        palette=self.layout=="palette"
        for n in range(3):
            w=ease((t-n*.13)/.63)
            offset=round(175*w if not target else 75*w)
            x=123+n*(offset//2)
            y=914-n*offset+(101 if multilined else 0)
            fill=colors[n]
            if palette and n==1 and t>1.1:fill=GREEN
            polygon=[(x,y),(x+555,y-174),(x+727,y-52),(x+170,y+129)]
            d.polygon([(a+10,b+14) for a,b in polygon],fill="#a79e87")
            d.polygon(polygon,fill=fill,outline=INK,width=4)
            if n==1:
                d.ellipse((x+239,y-124,x+412,y+31),fill=INK,outline=PAPER,width=8)
                d.ellipse((x+269,y-97,x+382,y+4),fill=GOLD)
            if n==2:
                label="Aa" if not palette or t<1.2 else "A / B"
                self.text(im,label,x+234,y-129,104,INK,family="serif")
            if not target:
                self.text(im,names[n],x+642,y-8,39,INK,width=157)
        if target:
            xx=414+round(150*(1-q))
            d.rectangle((xx,717,xx+285,1053),outline=GOLD,width=11)
            self.mark(im,"ink-arrow",666,1043,290,ease((t-.35)/.55))
        elif palette:
            for i, fill in enumerate(("#F5BF39","#586957","#25221D")):
                x=113+i*260
                d.rectangle((x,1155,x+89,1244),fill=fill,outline=INK,width=3)
                self.text(im,fill,x,1265,28,INK,family="sans")
        else:
            self.mark(im,self.pick("object","layers"),65,1087,280)
            self.mark(im,"ink-arrow",657,1003,281,ease((t-.32)/.6))
        self.text(im,self.sub,62,1415,44,INK,width=960)

    def type_scene(self,im,t,video):
        d=ImageDraw.Draw(im)
        d.polygon([(0,690),(1080,483),(1080,1240),(0,1450)],fill=GOLD)
        d.line((68,432,1014,432),fill="#7b7569",width=2)
        self.text(im,self.header,63,267,37,PAPER,width=943)
        chunks=self.title.split("\n",1)
        if len(chunks)==1:
            chunks=[chunks[0]]
        for i,line in enumerate(chunks):
            q=ease((t-i*.24)/.52)
            x=59 if i==0 else 118
            self.text(im,line,x+35*(1-q),692+i*215,139 if len(line)<8 else 105,
                      INK,width=940-x+60,reveal=q)
        self.mark(im,"ink-underline",159,1120,681,ease((t-.52)/.5))

    def data(self,im,t,video):
        key=self.pick("data")
        if not key:raise ValueError("没有核实的数据")
        data=self.lib.json(key)
        if not data.get("verified") or not data.get("source_url"):
            raise ValueError("数据缺少可靠来源")
        if all(isinstance(x.get("value"),(int,float)) for x in data.get("points",[])) and len(data.get("points",[]))>1:
            self.legacy_chart(im,data,t)
            return
        d=ImageDraw.Draw(im)
        self.heading(im,t,y=229,size=99)
        if self.photo:self.photo_at(im,self.photo,(63,592),(950,420),True)
        else:d.rectangle((63,592,1013,1012),fill=INK)
        d.polygon([(68,916),(1012,836),(1012,1330),(68,1369)],fill=GOLD)
        q=ease((t-.14)/.73)
        d.line((131,1168,131+round(791*q),1168),fill=INK,width=5)
        for i,p in enumerate(data["points"][:2]):
            if t<i*.45:continue
            x=115+i*474
            d.ellipse((x-5,1155,x+20,1180),fill=INK)
            self.text(im,p["value"],x,1010,113 if data["mode"]=="timeline" else 92,INK,width=445)
            self.text(im,p["label"],x,1214,39,INK,width=422)
        self.source(im,key,y=1418)
        if self.photo:self.source(im,self.photo,x=567,y=1418)

    @lru_cache(maxsize=1)
    def chart_painter(self):
        from motion_templates import Templates, theme
        t=theme()
        t["font"]=self.font
        return Templates(t)

    def legacy_chart(self,im,data,t):
        # Existing T05 renders the data. The new framing adds documentary context.
        chart=self.chart_painter().frame(
            {"title":self.header or "数据", "cues":[],"duration":20},
            {"narration":"","shot_id":"D","start_time":0,"template_id":"T05","data":data,
             "overlay_text":self.title,"animation":{"speed":1}},t)
        self.heading(im,t,size=83)
        if self.photo:self.photo_at(im,self.photo,(61,490),(956,300),True)
        im.paste(chart.crop((62,769,935,1390)),(63,795))

    def transition(self,im,t):
        kind=self.shot["transition"]
        if kind=="paper" and t<.30:
            mask=self.lib.image("torn-paper").convert("L").rotate(90,expand=True)
            strip=Image.new("RGB",mask.size,"#ded1b4")
            edge=round(287*(1-ease(t/.30)))
            for y in (0,1060):
                im.paste(strip,(edge-mask.width,y),mask)
        if kind=="shutter" and t<.24:
            edge=round(1080*(1-ease(t/.24)))
            ImageDraw.Draw(im).polygon([(0,0),(edge+134,0),(edge,1520),(0,1520)],fill=INK)

    def frame(self,frame,video=None):
        t=frame/self.plan["fps"]
        im=self.base.copy()
        renderer={"collage":self.collage,"document":self.document,"broll":self.broll,"concept":self.concept,"data":self.data,"type":self.type_scene}[self.scene]
        renderer(im,t,video)
        self.transition(im,t)
        clock=(self.shot["start_frame"]+frame)/self.plan["fps"]
        cap=next((img for begin,end,img in self.caption_items if begin<=clock<end),None)
        if cap:
            im.paste(cap,((W-cap.width)//2,1570),cap)
        self.text(im,"AI生成配音",63,1789,27,self.ink)
        return im
