import json,shutil,hashlib,os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from tts_extension.client import Settings

from local_runtime import WORKSPACE as ROOT
TASK=ROOT/'outputs/2026-11-24_Anthropic_IPO'

def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(data,(dict,list)):data=json.dumps(data,ensure_ascii=False,indent=2)
    path.write_text(data,encoding='utf-8')

SOURCES=[
 ('S01','Reuters / Investing.com','2026-11-24','https://www.reuters.com/business/anthropic-breaks-below-83-ipo-price-debut-rally-unravels-2026-11-24/','https://www.investing.com/news/economy-news/anthropic-breaks-below-83-ipo-price-as-debut-rally-unravels-5047654','原站不可读；成功读取路透授权转载更新正文；82.78为早盘报道时价格。'),
 ('S02','Reuters / Investing.com','2026-11-19','https://www.reuters.com/business/finance/anthropics-historic-debut-put-ais-promise-peril-wall-st-test-2026-11-19/','https://www.investing.com/news/stock-market-news/anthropics-blockbuster-debut-tests-wall-streets-faith-in-ai-boom-5041688','原站不可读；转载正文记录11/19首笔交易111.50。'),
 ('S03','Anthropic','2026-11-18','https://www.anthropic.com/news/anthropic-prices-initial-public-offering',None,'官网可读；发行价83、ANT、计划11/19交易；基础发行与超额配售分列。'),
 ('S04','Anthropic','2026-11-20','https://www.anthropic.com/news/ipo-close',None,'官网可读；确认11/19开始交易及IPO完成。'),
 ('S05','SEC / Anthropic','2026-11-18','https://www.sec.gov/Archives/edgar/data/2130357/000162828026074944/anthropicpbc-424b4.htm',None,'正式424B4可通过研究读取工具访问；本机直接读取受限。确认发行价格与风险因素。'),
 ('S06','Anthropic IR',None,'https://investor.anthropic.com/sec-filings/default.aspx',None,'入口可读，但动态文件列表为空；本片直接核对S05。'),
 ('S07','Associated Press',None,'https://apnews.com/article/70b660ddf900d90bbf484ecdf1fb441c',None,'本次不可访问；没有将其作为核验依据。'),
]
REFERENCES=[
 ('V01','Nasdaq','https://www.nasdaq.com/videos/anthropic-pbc-rings-nasdaq-stock-market-opening-bell','上市活动页可访问；未确认二次使用授权',2),
 ('V01-article','Nasdaq','https://www.nasdaq.com/newsroom/anthropic-marks-ipo-at-nasdaq','网页可访问；不取视频',2),
 ('V02','Reuters / YouTube','https://www.youtube.com/watch?v=SPIe2nv1GQM','访问限流；不下载',2),
 ('V03','Reuters / YouTube','https://www.youtube.com/watch?v=Hma0R0DSAqU','访问限流；不下载',2),
 ('V04','CNBC / YouTube','https://www.youtube.com/watch?v=8OsSnLEOSDo','访问限流；不下载；未引用嘉宾观点',5),
 ('V05','CNBC / Versant','https://pressroom.versantmedia.com/cnbc/press-releases/cnbc-exclusive-transcript-anthropic-co-founders-dario-and-daniela-amodei-speak','采访文字可读；未用原声/视频',5),
 ('V05-video','CNBC','https://www.cnbc.com/video/2026/11/19/anthropic-sibling-founders-reflect-on-ipo-journey.html','来自采访页链接；未下载，未核准授权',5),
 ('V06','Anthropic / Claude','https://claude.com/resources/videos','产品资料页可读；未确认视频再利用授权',3),
 ('V07','Anthropic / Claude','https://claude.com/resources/webinars/claude-code-live','官方介绍可读；产品能力事实参考，非成片视频素材',3),
 ('V08','Yahoo Finance','https://finance.yahoo.com/video/anthropic-rings-nasdaq-ipo-bell-153912701.html/','429限流；不下载',2),
 ('V09','Yahoo Finance','https://finance.yahoo.com/video/anthropic-officially-ipos-on-the-nasdaq--with-shares-at-11150-165430395.html','429限流；不下载',2),
]
NARRATION=[
 'Claude这么火，为什么母公司上市不到一周，就破发了？',
 '十一月十九日，Anthropic登陆纳斯达克，代码ANT。发行价八十三美元，首笔交易是一百一十一点五美元。',
 'Claude和Claude Code，正在服务办公、编程与企业自动化。',
 '但十一月二十四日早盘，路透报道的价格只有八十二点七八美元，低于发行价。注意，这是报道时的价格，不是收盘价。这些是关键价位，不是连续行情。',
 '产品热，不等于股票就便宜。公司披露，业务需要大量算力投入，未来盈利仍有不确定性。市场也在重新评估AI估值，不能把下跌只归因于算力成本。',
 '技术优势，最后还得转化为可持续的利润。技术的成功，等于商业的成功吗？',
]
CUES=[
 (0,2.0,'Claude这么火'),(2,5,'母公司上市不到一周，就破发了？'),
 (5,8.4,'11月19日，Anthropic登陆纳斯达克'),(8.4,10.4,'股票代码 ANT'),(10.4,12.7,'发行价：83.00美元'),(12.7,15,'首笔交易：111.50美元'),
 (15,18.4,'Claude与Claude Code'),(18.4,21.6,'办公 · 编程'),(21.6,25,'以及企业自动化场景'),
 (25,28.8,'11月24日早盘，路透报道'),(28.8,32.8,'报道时价格82.78美元，低于发行价'),(32.8,36.3,'这是报道时价格，不是收盘价'),(36.3,40,'三个关键价位，不代表连续行情'),
 (40,43,'产品热，不等于股票就便宜'),(43,47.5,'公司披露：重算力投入、盈利不确定'),(47.5,51.3,'市场也在重新评估AI估值'),(51.3,55,'不能把下跌只归因于算力成本'),
 (55,59.3,'技术优势，最终还要变成持续利润'),(59.3,65,'技术的成功，等于商业的成功吗？'),
]

def prepare():
    accessed=datetime.now(ZoneInfo('America/New_York')).isoformat()
    from local_runtime import FONT
    font_source=Path(FONT)
    font=TASK/'06_Graphics/NotoSansSC-Medium.ttf'
    shutil.copy2(font_source,font)
    theme={'background':'#F2EDE4','ink':'#222222','brand':'#D97757','brand_display':'#C16649','brand_small_text':'#9A492F','dark':'#171717','up':'#22966B','down':'#D84C4C','down_small_text':'#A93434','muted':'#9D9A95','small_text':'#66615B','safe':{'left':80,'right':180,'top':120,'bottom':240},'font':str(font),'width':1080,'height':1920,'fps':30,'duration':65}
    save(TASK/'06_Graphics/theme.json',theme)
    sources=[dict(source_id=i,publisher=p,published_at=d,source_url=u,read_url=m or u,accessed_at=accessed,status='unavailable' if i=='S07' else 'verified' if i not in ['S06'] else 'index_only',notes=n) for i,p,d,u,m,n in SOURCES]
    save(TASK/'01_Sources/sources.json',sources)
    facts=[
      {'id':'F01','claim':'发行价83.00美元','value':83.0,'unit':'USD/share','as_of':'2026-11-18','sources':['S03','S05'],'verified':True},
      {'id':'F02','claim':'11月19日开始在Nasdaq Global Select Market交易，代码ANT','as_of':'2026-11-19','sources':['S04','S05'],'verified':True},
      {'id':'F03','claim':'首笔交易111.50美元；不是首日最高或收盘价','value':111.5,'unit':'USD/share','as_of':'2026-11-19 opening trade','sources':['S01','S02'],'verified':True},
      {'id':'F04','claim':'11月24日早盘报道时82.78美元；不是当前报价或收盘价','value':82.78,'unit':'USD/share','as_of':'2026-11-24 early trading, Reuters updated article','sources':['S01'],'verified':True},
      {'id':'F05','claim':'业务资本密集，算力投入显著，未来盈利不确定','sources':['S05'],'locator':'Risk Factors: history of net losses; capital intensive; compute commitments; full-document text anchors','verified':True,'type':'issuer_risk_disclosure'},
      {'id':'F06','claim':'市场重新审视AI估值与算力投入；非单一股价下跌因果认定','sources':['S01'],'verified':True,'type':'reported_market_context_and_editorial_analysis'},
      {'id':'F07','claim':'Claude Code用于编程；产品覆盖知识工作和企业任务','sources':['V07','S05'],'verified':True},
    ]
    save(TASK/'01_Sources/facts.json',{'core_verified':True,'timezone':'America/New_York','facts':facts,'excluded':['未核验的财务金额','未经核验的解禁数量或创始人售股','连续股价曲线','当前/收盘报价']})
    save(TASK/'02_Documents/filing-records.json',{'documents':sources[2:6],'offering_reconciliation':{'base_public_offering_shares':980000000,'base_gross_usd':81340000000,'full_overallotment_shares':147000000,'total_public_offering_shares':1127000000,'total_ipo_gross_usd_approx':93500000000,'issuer_ipo_gross_usd_approx':91600000000,'concurrent_private_placement_usd_approx':26000000000,'combined_ipo_including_selling_stockholders_plus_private_usd_approx':119500000000,'source':'S03/S04/S05','used_in_video':False},'financial_amounts_in_video':False,'note':'原文通过研究工具核验；此处保存来源与事实记录，不镜像转载完整新闻/招股书正文。'})
    scenes=[]
    names=['开场钩子','上市背景','产品功能示意','关键价位对照','成本与盈利','技术与商业']
    ranges=[(0,5),(5,15),(15,25),(25,40),(40,55),(55,65)]
    comps=['price_comparison_reveal','listing_information','product_task_flow','price_nodes_bar_comparison','compute_cost_relationship','technology_business_comparison']
    for i,((start,end),name,component,text) in enumerate(zip(ranges,names,comps,NARRATION),1):
        scenes.append({'scene':i,'title':name,'start':start,'end':end,'startFrame':round(start*30),'endFrame':round(end*30),'component':component,'narration':text,'audio':'pending_doubao_configuration','timingSource':'editorial_reading_plan_NOT_audio_alignment','asset_id':f'G{i:02d}','fallback_asset':f'06_Graphics/scene-{i}.png','sources':[['S01','S03'],['S02','S04'],['V07','S05'],['S01','S02','S03'],['S01','S05'],['S05']][i-1]})
    storyboard={'schemaVersion':'news-storyboard-1','timezone':'America/New_York','news_date':'2026-11-24','width':1080,'height':1920,'fps':30,'duration':65,'audioMode':'silent','timingStatus':'reading-preview; replace with official TTS alignment before voiced release','scenes':scenes,'cues':[{'id':i,'start':s,'end':e,'text':t,'timingSource':'editorial_reading_plan_NOT_audio_alignment'} for i,(s,e,t) in enumerate(CUES,1)]}
    save(TASK/'storyboard.json',storyboard);save(TASK/'09_Storyboard/timeline.json',storyboard)
    def record(i,title,url,publisher,license_type,allowed,verified,status,scene,notes,local=None):
        return {'asset_id':i,'title':title,'source_url':url,'publisher':publisher,'published_at':None,'accessed_at':accessed,'local_path':local,'license_type':license_type,'commercial_use_allowed':allowed,'attribution_required':False,'permission_verified':verified,'usage_status':status,'suggested_start_time':None,'suggested_end_time':None,'related_scene':scene,'fallback_asset':f'G{scene:02d}' if isinstance(scene,int) else None,'used_in_release':False,'notes':notes}
    assets=[record(i,i,u,p,'not_verified',False,False,'reference_only',scene,n) for i,p,u,n,scene in REFERENCES]
    for id in [23219,23215,20822,20853]:
        title,url={23219:('Long hallway in data center','long-hallway-in-data-center'),23215:('Close up of server racks lights','close-up-of-server-racks-lights'),20822:('Large servers in a datacenter','large-servers-in-a-datacenter'),20853:('Fans cooling a datacenter','fans-cooling-a-datacenter')}[id]
        assets.append(record(f'M{id}',title,f'https://mixkit.co/free-stock-video/{url}-{id}/','Mixkit','Restricted License - free 720p personal only',False,True,'rejected',5,'单素材页明确免费版只允许个人使用；不下载，不用于发布。'))
    assets.append(record('P7140928','Pexels server-room search candidate','https://www.pexels.com/video/7140928/','Pexels','Pexels License; item-specific provenance incomplete',None,False,'pending_review',5,'搜索提供下载跳转，但单素材页不可读、作者与画面内容未核实；不下载。'))
    for i in range(1,7):
        a=record(f'G{i:02d}',names[i-1],None,'Original production','original graphics',True,True,'approved',i,'原创程序图形；产品/机房为标注的示意，不是官方实拍。',f'06_Graphics/scene-{i}.png')
        a['used_in_release']=True;assets.append(a)
    a=record('FONT01','Noto Sans SC Medium','https://github.com/notofonts/noto-cjk/blob/main/Sans/LICENSE','Noto / Adobe','SIL OFL 1.1',True,True,'approved',None,'字体内嵌name表与官方OFL核对，保持原字库，许可证随任务保存。','06_Graphics/NotoSansSC-Medium.ttf');a['used_in_release']=True;assets.append(a)
    save(TASK/'manifest.json',{'schemaVersion':'media-manifest-1','assets':assets})
    save(TASK/'03_Reference/reference-log.json',assets[:len(REFERENCES)])
    for folder in ['04_Footage','05_Stock']:save(TASK/folder/'README.txt','本次发布成片未使用第三方视频。新闻视频仅作参考；Mixkit候选免费版为Restricted，Pexels候选溯源未完成，均已替换为原创动效。\n')
    settings=Settings.load(ROOT/'work/autoclip-v2-phase1-20261124/tts_extension/defaults.json')
    save(TASK/'07_Audio/tts-config.json',{'provider':'doubao_seed_tts_3','voice_id':settings.voice_id,'model_id':settings.model_id,'voice_settings':{'speed':settings.speed,'volume':settings.volume,'pitch':settings.pitch,'instructions':list(settings.instructions)},'output_format':settings.output_format,'enable_subtitle':True,'key_environment_variable':'VOLCENGINE_TTS_API_KEY','key_value_saved':False})
    save(TASK/'07_Audio/status.json',{'status':'blocked_missing_api_key','voiceover_produced':False,'paid_api_calls':0,'music':None,'sfx':None,'fallback':'silent_reading_preview_as_requested','narration_text':'narration.txt'})
    save(TASK/'07_Audio/narration.txt','\n\n'.join(NARRATION)+'\n')
    def stamp(s):
        ms=round(s*1000);return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'
    save(TASK/'08_Subtitles/阅读预览_非配音对齐.srt','\n\n'.join(f'{i}\n{stamp(s)} --> {stamp(e)}\n{t}' for i,(s,e,t) in enumerate(CUES,1))+'\n')
    save(TASK/'08_Subtitles/README.txt','本SRT是按语义编排的无配音阅读时轴，不是实际语音字幕。豆包配置完成后，必须用官方alignment替换；本次没有平均分配字词或编造词时标。\n')
    save(TASK/'script.md','# 中文旁白稿\n\n状态：完整定稿文本，尚未合成配音。计划65秒，真实配音后依据官方alignment调整到60–75秒。\n\n'+'\n\n'.join(f'## Scene {i}｜{a}–{b}秒\n\n{text}' for i,((a,b),text) in enumerate(zip(ranges,NARRATION),1))+'\n\n价格为2026年11月24日美东早盘报道快照，不代表收盘价或当前报价。\n')
    facttext='''# 事实核验｜2026-11-24 美东新闻

结论：核心事件与三个价格节点通过核验，可制作事实与授权检查通过的无配音信息版。配音版尚未完成。

| 信息 | 核验结果 | 原文依据 |
|---|---|---|
| 83.00美元发行价 | 通过 | [官方定价公告](https://www.anthropic.com/news/anthropic-prices-initial-public-offering)、[SEC正式424B4](https://www.sec.gov/Archives/edgar/data/2130357/000162828026074944/anthropicpbc-424b4.htm)封面 |
| ANT、Nasdaq、11月19日开始交易 | 通过 | [官方完成公告](https://www.anthropic.com/news/ipo-close) |
| 111.50美元 | 通过；首笔交易，不是最高价或收盘价 | [Reuters上市首日转载](https://www.investing.com/news/stock-market-news/anthropics-blockbuster-debut-tests-wall-streets-faith-in-ai-boom-5041688)正文 |
| 82.78美元 | 通过；11月24日早盘报道时快照 | [Reuters更新转载](https://www.investing.com/news/economy-news/anthropic-breaks-below-83-ipo-price-as-debut-rally-unravels-5047654)正文 |
| 算力、资本密集、盈利不确定 | 公司风险披露，不直接等同单日下跌原因 | SEC Risk Factors 中历史净亏损、资本密集与算力承诺相关段落 |

## 时点与口径

- 正式报道正文为82.78，早期搜索缓存有82.59盘前版本；采用实际打开的更新正文，不混用。
- 转载页面显示更新时间09:42 AM，页面显示时区未独立确认；成片只标“11月24日早盘报道时”，不擅自写成精确成交时刻。
- 新闻日期固定为America/New_York的2026-11-24，使用ZoneInfo处理夏令时；本次11月为EST（UTC−05:00）。本地北京时间跨日不改变新闻交易日。
- 11月19日至24日为5个日历日；“不到一周”成立。没有把它写成5个交易日。
- 图形只比较发行价、首笔交易和报道时价格，没有补造K线、盘中轨迹、连续走势或收盘价。
- 发行价与报道价差−0.22美元、约−0.27%是基于83和82.78的计算；不是Reuters报道的当日−5.4%日涨跌口径。

## 风险和财务

SEC披露历史亏损与资本密集、持续算力投入等风险；本片不展示未经必要核对的具体财务金额。不能把净亏损直接说成现金算力支出，非现金公允价值变动与经营支出不可混为一谈。
官方IPO完成公告将含超额配售的IPO、发行人所得、老股出售和同期私募分别列示；明细记录在02_Documents/filing-records.json，本片为避免信息负担不引用融资总额。
解禁/创始人售股在Reuters报道中出现，但未继续逐项核对交易文件，因此没有纳入65秒脚本。

## 访问及未使用来源

Reuters原站、本机直接SEC访问及AP文章有访问限制；没有绕过登录或付费墙。使用可公开读取的Reuters授权转载、官网公告及研究工具中可读取的SEC原文核验。AP未访问成功，未作为事实支持。
视频素材权限与新闻事实引用分开检查；公开可观看不代表拥有视频再传播授权。
'''
    save(TASK/'fact_check.md',facttext)
    save(TASK/'publish_copy.md','''# 发布文案｜无配音信息版

标题：Claude这么火，为什么母公司上市不到一周就破发了？

简介：Anthropic于2026年11月19日登陆纳斯达克，代码ANT。发行价83美元，首笔交易111.50美元；Reuters于11月24日早盘报道时的价格为82.78美元。三个数字属于不同时点，不是连续行情，也不是当前报价或收盘价。

这期从产品热度、算力投入与盈利预期讨论技术和商业价值的区别，不把算力成本认定为单一下跌原因，不提供买卖建议。独立编辑制作，非Anthropic官方内容。当前为无配音信息版。

来源：[Reuters报道](https://www.investing.com/news/economy-news/anthropic-breaks-below-83-ipo-price-as-debut-rally-unravels-5047654)、[Anthropic官方](https://www.anthropic.com/news/ipo-close)、[SEC正式文件](https://www.sec.gov/Archives/edgar/data/2130357/000162828026074944/anthropicpbc-424b4.htm)。

标签：#Claude #Anthropic #AI商业 #科技财经 #IPO

抖音/小红书：使用同名标题，保留“早盘报道时”限定。
B站：简介保留来源与不同时间节点说明。
YouTube Shorts：标题可用“Claude很火，Anthropic为何上市不到一周就破发？ #Shorts”，简介保留中文来源说明。

若后续加入AI配音，须在成片和平台发布声明中补充对应标识并重新验收，不把无配音版的验收直接移作配音版验收。
''')
    save(TASK/'09_Storyboard/preflight.json',{'core_facts':'passed','source_permissions':'passed_for_selected_original_assets','external_news_footage_in_release':False,'unlicensed_assets_replaced':True,'storyboard':'six_scenes_65_seconds','voiceover':'blocked_missing_key','audio_aligned_subtitles':'not_available_reading_srt_only','release_kind':'silent_information_video','render_allowed':True,'generated_at':accessed})
    print(json.dumps({'task':str(TASK),'facts':len(facts),'assets':len(assets),'preflight':'passed_for_silent_video','tts':'missing_key'},ensure_ascii=False))

if __name__=='__main__':prepare()
