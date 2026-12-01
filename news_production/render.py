"""Optional editorial motion over the existing Pillow + bundled FFmpeg stack.

Numbers are verified snapshots. Animated bar reveals are presentation effects,
never interpolated historical quotations. Silent mode invents no ASR timing.
"""
import argparse,json,math,subprocess,time,shutil,hashlib,uuid
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from .prepare import TASK,ROOT,save

from local_runtime import FF,FP

def ease(x):return 1-(1-max(0,min(1,x)))**3


class EditorialRenderer:
    def __init__(self,task=TASK):
        self.task=Path(task);self.theme=json.loads((self.task/'06_Graphics/theme.json').read_text())
        self.story=json.loads((self.task/'storyboard.json').read_text())
        facts=json.loads((self.task/'01_Sources/facts.json').read_text())['facts']
        self.prices={f['id']:f['value'] for f in facts if 'value' in f}
        self.fonts={};self.layers={};self.errors=[];self.fallback_scenes=set()
        self.bases={};self.scene_layers={}
        self.build()

    def font(self,size):
        if size not in self.fonts:self.fonts[size]=ImageFont.truetype(self.theme['font'],size)
        return self.fonts[size]

    def sprite(self,text,size,color):
        key=(text,size,color)
        if key not in self.layers:
            font=self.font(size);box=font.getbbox(text)
            im=Image.new('RGBA',(box[2]+6,box[3]-box[1]+8))
            ImageDraw.Draw(im).text((1,-box[1]),text,font=font,fill=color,stroke_width=0)
            self.layers[key]=im
        return self.layers[key]

    def put(self,im,text,xy,size=48,color=None,progress=1,dy=0):
        sprite=self.sprite(text,size,color or self.theme['ink'])
        if progress<1:sprite=sprite.crop((0,0,max(1,round(sprite.width*max(0,progress))),sprite.height))
        x,y=xy;im.paste(sprite,(round(x),round(y+dy)),sprite)

    def build(self):
        th=self.theme
        for scene in self.story['scenes']:
            i=scene['scene'];dark=i==5
            im=Image.new('RGB',(1080,1920),th['dark'] if dark else th['background']);d=ImageDraw.Draw(im)
            fg=th['background'] if dark else th['ink'];muted='#BDB8AF' if dark else th['small_text']
            self.put(im,'AI / CAPITAL',(80,126),28,th['brand'] if dark else th['brand_small_text'])
            self.put(im,'2026.11.24  /  美东早盘',(80,184),28,muted)
            d.line((80,268,900,268),fill=muted,width=1)
            self.put(im,f'{i:02d} / {scene["title"]}',(80,320),28,th['brand'] if dark else th['brand_small_text'])
            d.line((80,1308,900,1308),fill=muted,width=1)
            sources={1:['来源：Reuters / Anthropic','82.78为11/24早盘报道时价格'],2:['来源：Anthropic官方IPO完成公告 / Reuters','发行价、首笔交易价采用不同口径'],3:['来源：Claude官方产品介绍 / SEC','原创功能示意，非产品界面截图'],4:['来源：Reuters 11/24更新报道 / Anthropic','关键价格节点比较，非连续行情'],5:['来源：SEC正式424B4风险因素 / Reuters','公司披露与市场分析分开呈现'],6:['技术与商业的关系：本片编辑分析','不提供股票买卖建议']}[i]
            for n,line in enumerate(sources):self.put(im,line,(80,1578+n*44),28,muted)
            self.put(im,'独立编辑 · 非Anthropic官方',(80,1712),25,muted)
            self.put(im,'无配音信息版',(80,1760),25,muted)
            self.put(im,f'{i:02d} / 06',(786,1760),25,muted)
            d.rectangle((80,1820,900,1824),fill=muted)
            self.bases[i]=im
        self.caption_layers={}
        for cue in self.story['cues']:
            # Readable semantic cue cards, explicitly not voice-aligned captions.
            text=cue['text'];rows=[text]
            if self.sprite(text,46,th['ink']).width>820:
                candidates=[]
                for cut in range(1,len(text)):
                    a,b=text[:cut],text[cut:]
                    if a[-1].isascii() and a[-1].isalnum() and b[0].isascii() and b[0].isalnum():continue
                    wa=self.sprite(a,46,th['ink']).width;wb=self.sprite(b,46,th['ink']).width
                    if max(wa,wb)<=820:candidates.append((abs(wa-wb)-(130 if a[-1] in '，。；？ ' else 0),a,b))
                assert candidates,'Caption needs editorial shortening'
                _,a,b=min(candidates);rows=[a,b]
            layer=Image.new('RGBA',(820,190));draw=ImageDraw.Draw(layer)
            color=self.theme['background'] if 40<=cue['start']<55 else self.theme['ink']
            for n,line in enumerate(rows):
                sprite=self.sprite(line,46,color);x=(820-sprite.width)//2
                layer.paste(sprite,(x,26+n*66),sprite)
            self.caption_layers[cue['id']]=layer
        # Dark scene has two semantically separate layouts. No fake financial
        # magnitude is assigned to this explanatory relationship diagram.
        disclosure=Image.new('RGBA',(1080,980))
        self.put(disclosure,'公司披露',(80,16),30,self.theme['brand'])
        self.put(disclosure,'资本密集',(80,87),76,self.theme['background'])
        d=ImageDraw.Draw(disclosure)
        for row in range(3):
            for col in range(3):
                x=80+col*100;y=256+row*82
                d.rectangle((x,y,x+78,y+58),outline=self.theme['brand'],width=3)
                for k in range(3):d.line((x+12,y+16+k*10,x+60,y+16+k*10),fill='#66615B',width=2)
        self.put(disclosure,'算力投入',(446,270),65,self.theme['background'])
        self.put(disclosure,'盈利不确定',(446,374),56,self.theme['background'])
        self.put(disclosure,'收入 → 成本 → 利润',(80,550),60,self.theme['background'])
        self.put(disclosure,'简化关系示意 · 非真实机房',(80,650),27,'#BDB8AF')
        analysis=Image.new('RGBA',(1080,980))
        self.put(analysis,'市场分析',(80,16),30,self.theme['brand'])
        for n,text in enumerate(['估值','风险','盈利预期']):self.put(analysis,text,(80,120+n*150),94,self.theme['background'])
        self.put(analysis,'不能归结为单一原因',(80,590),60,self.theme['brand'])
        self.scene_layers['disclosure']=disclosure;self.scene_layers['analysis']=analysis

    def main_graphics(self,scene,age,static=False):
        i=scene['scene'];im=self.bases[i].copy();d=ImageDraw.Draw(im);c=self.theme
        ipo,opening,reported=(self.prices[k] for k in ['F01','F03','F04'])
        p=lambda delay=0,length=.6:1 if static else ease((age-delay)/length)
        if i==1:
            self.put(im,'CLAUDE',(80,444),176,progress=p(0,.5))
            self.put(im,'上市不到一周',(80,690),76,progress=p(.35))
            self.put(im,'就破发了？',(80,828),110,c['down'],dy=36*(1-p(.7)))
            d.line((80,1006,80+round(820*p(1.1,.8)),1006),fill=c['brand'],width=4)
            self.put(im,f'${ipo:.2f}',(80,1056),86,c['ink'],progress=p(1.5))
            self.put(im,'→',(426,1076),58,c['brand_display'],progress=p(1.8))
            self.put(im,f'${reported:.2f}',(522,1056),86,c['down'],progress=p(2.0))
            self.put(im,'发行价',(80,1186),29,c['small_text'])
            self.put(im,'早盘报道时',(522,1186),29,c['small_text'])
        elif i==2:
            self.put(im,'NASDAQ',(80,440),100,progress=p())
            self.put(im,'11.19',(80,580),174,c['brand_display'],progress=p(.3,.8))
            d.line((80,822,80+round(820*p(1.0)),822),fill=c['ink'],width=2)
            self.put(im,'ANT  /  上市交易',(80,865),49,progress=p(3.4))
            for n,(label,value,color) in enumerate([('IPO发行价',f'${ipo:.2f}',c['ink']),('首笔交易',f'${opening:.2f}',c['up'])]):
                x=80+n*430
                self.put(im,label,(x,1040),29,c['small_text'],progress=p(5.4+n*2.3))
                self.put(im,value,(x,1115),85,color,progress=p(5.4+n*2.3,.8))
        elif i==3:
            self.put(im,'CLAUDE / CLAUDE CODE',(80,440),43,c['brand_small_text'])
            self.put(im,'从对话，到任务',(80,536),82,progress=p())
            labels=[('01','办公','处理文档与知识工作'),('02','编程','阅读、编写与修改代码'),('03','企业','自动化工作流')]
            for n,(number,title,desc) in enumerate(labels):
                progress=p([3.4,4.9,6.6][n],.8);y=740+n*170
                d.line((80,y-24,80+round(820*progress),y-24),fill=c['muted'],width=2)
                self.put(im,number,(80,y+8),30,c['brand_small_text'],progress=progress)
                self.put(im,title,(170,y),54,progress=progress)
                self.put(im,desc,(170,y+76),30,c['small_text'],progress=progress)
            self.put(im,'功能示意 · 非真实界面',(80,1250),26,c['small_text'])
        elif i==4:
            self.put(im,'回到发行价之下',(80,438),80,progress=p())
            self.put(im,f'${reported:.2f}',(80,570),166,c['down'],progress=p(.3,.6))
            self.put(im,'关键节点对比 · 非连续行情',(80,760),27,c['small_text'])
            bottom=1180;scale=300/max(120,math.ceil(max(ipo,opening,reported)/20)*20);basis=bottom-ipo*scale
            for n,(value,color,x,label) in enumerate([(opening,c['up'],240,'11.19 首笔交易'),(reported,c['down'],670,'11.24 早盘报道时')]):
                growth=p(4.2+n*2.2,1.1);top=bottom-value*scale*growth
                d.rectangle((x-76,top,x+76,bottom),fill=color)
                value_sprite=self.sprite(f'${value:.2f}',61,color)
                im.paste(value_sprite,(round(x-value_sprite.width/2),round(bottom-value*scale-94)),value_sprite)
                label_sprite=self.sprite(label,26,c['small_text']);im.paste(label_sprite,(round(x-label_sprite.width/2),1210),label_sprite)
            for x in range(80,900,24):d.line((x,basis,min(x+12,900),basis),fill=c['ink'],width=2)
            self.put(im,f'虚线：发行价{ipo:g}美元',(80,1260),26,c['small_text'])
            self.put(im,f'低于发行价 ${ipo-reported:.2f}',(510,1260),26,c['down_small_text'])
        elif i==5:
            self.put(im,'市场在重估什么？',(80,438),79,c['background'])
            if static:im.paste(self.scene_layers['disclosure'],(0,590),self.scene_layers['disclosure'])
            elif age<7.5:
                self.put(im,'',(80,590),30,c['brand'])
                layer=self.scene_layers['disclosure'];im.paste(layer,(0,round(590+32*(1-p(.15,.7)))),layer)
                # A bounded scan identifies original hardware symbols only.
                scan_y=846+round(210*((age%3)/3));d.line((80,scan_y,360,scan_y),fill=c['brand'],width=3)
            else:
                self.put(im,'市场分析',(80,606),30,c['brand'],progress=p(7.5))
                for n,text in enumerate(['估值','风险','盈利预期']):
                    self.put(im,text,(80,710+n*150),94,c['background'],progress=p(7.6+n*1.35))
                self.put(im,'不能归结为单一原因',(80,1180),60,c['brand'],progress=p(11.3))
        else:
            for n,(en,zh) in enumerate([('TECHNOLOGY','技术'),('BUSINESS','商业')]):
                x=80+n*440
                self.put(im,en,(x,484),40,c['brand_small_text'],progress=p(n*.3))
                self.put(im,zh,(x,592),104,progress=p(.2+n*.3))
            self.put(im,'≠',(437,788),135,c['brand_display'],progress=p(1.0))
            self.put(im,'技术的成功，',(80,1000),76,progress=p(4.3))
            self.put(im,'等于商业的成功吗？',(80,1130),76,progress=p(5.0))
        return im

    def frame(self,t,mode='motion',fail_scenes=()):
        scene=next((s for s in self.story['scenes'] if s['start']<=t<s['end']),self.story['scenes'][-1])
        try:
            if scene['scene'] in fail_scenes:raise RuntimeError('injected_scene_failure')
            im=self.main_graphics(scene,t-scene['start'],static=mode=='basic')
        except Exception as error:
            self.fallback_scenes.add(scene['scene'])
            if not any(e['scene']==scene['scene'] for e in self.errors):self.errors.append({'scene':scene['scene'],'error_type':type(error).__name__,'fallback':'static_original_scene'})
            im=self.main_graphics(scene,2,static=True)
        cue=next((c for c in self.story['cues'] if c['start']<=t<c['end']),None)
        if cue:
            layer=self.caption_layers[cue['id']];im.paste(layer,(80,1350),layer)
        ImageDraw.Draw(im).rectangle((80,1820,80+round(820*t/65),1824),fill=self.theme['brand'])
        return im

    def save_previews(self):
        for scene in self.story['scenes']:
            self.frame(scene['start']+2,'basic').save(self.task/f'06_Graphics/scene-{scene["scene"]}.png')
        cover=self.bases[1].copy();d=ImageDraw.Draw(cover)
        d.rectangle((70,315,950,1555),fill=self.theme['background'])
        self.put(cover,'CLAUDE',(80,440),171)
        self.put(cover,'上市不到一周',(80,700),80)
        self.put(cover,'跌破发行价？',(80,850),99,self.theme['down'])
        self.put(cover,f'${self.prices["F04"]:.2f}',(80,1065),151,self.theme['down'])
        self.put(cover,f'IPO ${self.prices["F01"]:.2f}',(80,1260),42,self.theme['small_text'])
        self.put(cover,'11.24 美东早盘报道时',(80,1400),31,self.theme['small_text'])
        cover.save(self.task/'10_Output/封面_1080x1920.png')
        shot_times=[3.5,14.5,24,38,46,63.5]
        sheet=Image.new('RGB',(324*3,576*2))
        for i,t in enumerate(shot_times):
            im=self.frame(t);im.save(self.task/f'09_Storyboard/scene-{i+1}-preview.png');im.thumbnail((324,576));sheet.paste(im,((i%3)*324,(i//3)*576))
        sheet.save(self.task/'09_Storyboard/分镜总览.png')

    def preflight(self,visual=False):
        facts=json.loads((self.task/'01_Sources/facts.json').read_text())
        assert facts['core_verified'] and all(f['verified'] for f in facts['facts'])
        manifest=json.loads((self.task/'manifest.json').read_text())
        for asset in manifest['assets']:
            if asset['used_in_release']:
                assert asset['usage_status']=='approved' and asset['permission_verified'] and asset['commercial_use_allowed']
                assert (self.task/asset['local_path']).is_file()
        for scene in self.story['scenes']:
            assert scene['end']>scene['start']
        assert self.story['scenes'][-1]['end']==65
        if visual:
            gate=json.loads((self.task/'09_Storyboard/visual-gate.json').read_text())
            assert gate['status']=='passed'
            assert gate['theme_sha256']==hashlib.sha256((self.task/'06_Graphics/theme.json').read_bytes()).hexdigest()
        return True

    def encode(self,output,mode='motion',duration=65,fail_scenes=(),basic_video=None,inject_global_failure=False):
        output=Path(output)
        if output.exists():raise FileExistsError('Existing exports are protected')
        self.preflight(visual=True);start=time.monotonic();partial=output.with_name('.'+output.stem+'.partial.mp4')
        stats={'mode':mode,'seconds':duration,'frames':round(duration*30),'width':1080,'height':1920,'audio':'none; intentionally silent','fallback_scenes':[]}
        try:
            if inject_global_failure:raise RuntimeError('injected_renderer_failure')
            if mode=='basic':
                folder=ROOT/'work/anthropic-production'/('basic-frames-'+uuid.uuid4().hex[:8]);folder.mkdir(exist_ok=False)
                listing=['ffconcat version 1.0']
                for cue in self.story['cues']:
                    path=folder/f'{cue["id"]:02d}.png';self.frame(cue['start']+.01,'basic').save(path)
                    listing += [f"file '{path}'",f'duration {cue["end"]-cue["start"]:.9f}']
                listing += [f"file '{path}'"]
                plan=folder/'frames.ffconcat';plan.write_text('\n'.join(listing)+'\n')
                cmd=[FF,'-v','error','-f','concat','-safe','0','-i',str(plan),'-an','-vf','setpts=PTS-STARTPTS,fps=30','-frames:v',str(round(duration*30)),'-r','30','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','4','-movflags','+faststart',str(partial)]
                subprocess.run(cmd,check=True,capture_output=True)
            else:
                cmd=[FF,'-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-framerate','30','-i','pipe:0','-an','-frames:v',str(round(duration*30)),'-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','4','-movflags','+faststart',str(partial)]
                with (ROOT/'work/anthropic-production/ffmpeg.log').open('wb') as errorlog:
                    process=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=errorlog)
                    try:
                        for frame in range(round(duration*30)):
                            process.stdin.write(self.frame(frame/30,mode,fail_scenes).tobytes())
                            if frame%300==0:print(json.dumps({'frame':frame,'of':round(duration*30),'elapsed':round(time.monotonic()-start,2)}),flush=True)
                        process.stdin.close();assert process.wait(timeout=120)==0
                    finally:
                        if process.poll() is None:process.kill();process.wait()
            data=json.loads(subprocess.check_output([FP,'-v','error','-show_entries','format=duration:stream=width,height,codec_type','-of','json',str(partial)],text=True))
            assert abs(float(data['format']['duration'])-duration)<1/30+.001
            partial.rename(output)
            stats.update(status='completed',fallback_scenes=sorted(self.fallback_scenes),errors=self.errors)
        except Exception as error:
            if partial.exists():partial.unlink()
            if basic_video is None:raise
            shutil.copy2(basic_video,output)
            stats.update(status='degraded_to_basic',error_type=type(error).__name__)
        stats.update(elapsed_seconds=round(time.monotonic()-start,3),file=str(output),sha256=hashlib.sha256(output.read_bytes()).hexdigest())
        return stats


def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['frames','basic','motion','all'],default='basic');args=p.parse_args()
    r=EditorialRenderer();r.save_previews();r.preflight()
    if args.mode=='frames':print('Pre-render frames, facts, rights and storyboard gates passed.');return
    out=TASK/'10_Output';results=[]
    basic=out/'01_基础静态预览_无配音.mp4'
    if args.mode in ['basic','all']:results.append(r.encode(basic,'basic'))
    if args.mode in ['motion','all']:
        results.append(r.encode(out/'03_公开信息版_无配音.mp4','motion',basic_video=basic if basic.exists() else None))
    save(TASK/'10_Output/render-log.json',results)
    print(json.dumps(results,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
