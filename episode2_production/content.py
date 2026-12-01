import json,shutil,hashlib
from pathlib import Path
from dataclasses import asdict
from episode_production.content import ROOT,SETTINGS,PILOT,save

TASK=ROOT/'outputs/2026-12-01_Karpathy_AI实操_第02期'
TITLE='别只和AI聊天，给它选对工具'
PARAGRAPHS=[
 'OpenAI联合创始人卡帕西，使用AI时不只在聊天。第二期，我们把三类任务拆开：要最新事实、要读你的材料、要做可靠计算，分别该让AI用什么工具？',
 '先记住一个区别：模型本身掌握的知识，和工具刚刚查到的内容，不是一回事。搜网页、读文件、运行代码，都是把新的证据或计算结果带回来。回答写得流畅，不能代替这些过程。',
 '第一类，问题里带着今天、最新、最近，就先检查是否需要联网。卡帕西在原演示中，用追剧的更新日期说明这件事。我们换个日常例子：想知道某个活动下周何时开始，应让AI查主办方公告，给出链接和发布日期。',
 '你可以这样问：请查主办方官网，确认下一场活动的时间和地点；列出来源和更新时间；找不到就明确说未确认。拿到答案后，点开原链接看一眼。搜索摘要，和主办方的原始通知，可能并不一样。',
 '第二类，你已经有产品手册或课程资料。卡帕西的做法，是把具体文件交给AI，一起读。可以让它先概括结构，再找出结论对应的段落或页码，最后列出材料没有说明的问题。资料里没有的内容，不要顺手补成事实。',
 '举个原创练习：上传产品说明书，问：它支持哪些功能？每条请标注页码；文档没提到的，就写未说明。这样你能从答案回到证据。遇到扫描件、表格和图片，也要抽查识别有没有漏读。',
 '第三类，是统计、算账和画图。复杂计算时，要求AI使用计算器或代码，并展示计算口径。比如我们准备三笔演示开支：一百二十、八十、五十。用程序求和，结果是二百五十，再保留过程供检查。这里都是测试数据，不是真实账单。',
 '不过，用了工具也不等于结果一定正确。卡帕西在画图示例里，就检查到模型给缺失数据填入了一个值。因此至少核对三样：来源对不对，数据有没有漏，计算假设有没有变。让AI把事实、推断和未知分开写。',
 '最后记住这个选择顺序：最新事实去搜索，手头材料给文件，精确计算用程序。工具是否可用，要看当前产品和账号；重要结论，仍由你复核。下一期，我们再讲怎样把这些步骤连成可检查的工作流。',
]
NAMES=['先选对工具','知识与工具结果','最新信息：去搜索','搜索后回到原始来源','手头材料：给文件','带着页码一起读','精确计算：用程序','工具结果仍须检查','把选择变成习惯']
READING_DURATIONS=[14,16,19,18,20,17,23,21,18]
DARK_SCENES={2,7,8}
SOURCE_RANGES=[(1860,2070,'联网搜索的原理与追剧示例'),(3057,3240,'把具体文件加入上下文并共同阅读'),(3540,3675,'用Python运行计算'),(3875,4000,'数据分析与检查缺失值假设')]


def prepare():
    if TASK.exists():raise FileExistsError('Existing task protected')
    for d in ['01_Sources','02_Documents','03_Reference','04_Footage','05_Stock','06_Graphics','07_Audio','08_Subtitles','09_Storyboard','10_Output']:(TASK/d).mkdir(parents=True)
    source=ROOT/'outputs/2026-11-28_Karpathy_AI实操_第01期'
    for name in ['NotoSansSC-Medium.ttf','NotoSansSC-OFL.txt']:shutil.copy2(source/'06_Graphics'/name,TASK/'06_Graphics'/name)
    save(TASK/'07_Audio/narration.txt','\n\n'.join(PARAGRAPHS)+'\n')
    save(TASK/'07_Audio/tts2-config.json',{'provider':'doubao_seed_tts_2',**asdict(SETTINGS),'key_env':'VOLCENGINE_TTS_API_KEY','key_saved':False,'pilot':'reuse existing same-voice same-settings cache when present'})
    save(TASK/'script.txt',TITLE+'\n\n'+'\n\n'.join(f'{i+1:02d} / {NAMES[i]}\n{p}' for i,p in enumerate(PARAGRAPHS)))
    refs=[{'id':'YT01','source':'Andrej Karpathy / How I use LLMs','url':'https://www.youtube.com/watch?v=EWvNQjAaOHw','original_publication_month':'2025-02','read_method':'reuse previously exported English auto captions; names checked against original chapter list','ranges':[{'start_seconds':a,'end_seconds':b,'topic':c} for a,b,c in SOURCE_RANGES]},
      {'id':'OAI01','source':'OpenAI / Introducing OpenAI','url':'https://openai.com/index/introducing-openai/','claim':'Andrej Karpathy is listed among the founding members','read_method':'reuse Episode 1 verified official-source record'}]
    save(TASK/'01_Sources/sources.json',refs)
    facts={'core_verified':True,'episode':2,'claims':[
      {'claim':'Andrej Karpathy为OpenAI联合创始人之一','source':'OAI01; founding-members list; verified in Episode 1'},
      {'claim':'联网搜索把外部信息引入回答过程','source':'YT01','start':'00:31:01','end':'00:34:30'},
      {'claim':'可上传具体文档一起阅读','source':'YT01','start':'00:50:57','end':'00:54:00'},
      {'claim':'Python解释器运行程序并返回结果','source':'YT01','start':'00:59:00','end':'01:01:15'},
      {'claim':'原演示发现绘图代码对缺失值擅自填值','source':'YT01','start':'01:04:35','end':'01:06:40'},
      {'claim':'活动公告、产品说明书与120/80/50开支','source':'original illustrative examples','not_source_quote':True},
      {'claim':'120+80+50=250','source':'local Python sum; inputs explicitly fictional test data','verified':sum([120,80,50])==250}],
      'excluded':['2025模型排名或当时各产品功能限制被表述成2026现状','原演示中的历史估值数字','工具结果保证准确','虚构当前活动公告或真实账单']}
    save(TASK/'01_Sources/facts.json',facts)
    save(TASK/'06_Graphics/演示数据.json',{'label':'测试数据，非真实账单','inputs':[120,80,50],'calculation':'sum([120,80,50])','result':sum([120,80,50]),'source':'locally executed Python; not a claim of live LLM execution'})
    save(TASK/'fact_check.txt','本期复用作者2025年2月原视频的私有字幕缓存，按31:01–34:30、50:57–54:00、59:00–61:15、64:35–66:40核对。时间码属于作者原视频，不是X转发剪辑。\n三类工具与复核清单是本片编辑组织，不冒充作者逐字方法清单。活动公告和产品手册为原创示意，未声称实际查到活动或测过某款产品。算例输入明确为测试数据，250为本地Python真实求和结果，不是AI实际回答截图。工具可用性不作当前套餐或地区承诺。\n')
    save(TASK/'02_Documents/授权检查.txt','沿用第一期的授权判断：作者允许教育和内部培训，但未确认外部商业再传播权限。因此不用作者视频、肖像、原声、原屏录制；只参考事实概念，使用原创图形与示例。字体保留OFL文件。公开文字稿全文不随交付包分发。\n')
    save(TASK/'03_Reference/系列规划.txt','02｜搜索、文件、计算：给AI选对工具。\n03候选｜如何把这些步骤组织成可检查的工作流。下一期尚未制作，也不把转发帖中的Harness/Loops/Graphs宣传归到Karpathy原话。\n')
    assets=[{'asset_id':'YT01','title':'How I use LLMs','source_url':refs[0]['url'],'publisher':'Andrej Karpathy','published_at':'2025-02','accessed_at':'2026-12-01','local_path':None,'license_type':'educational/internal use; external redistribution not verified','commercial_use_allowed':False,'permission_verified':False,'attribution_required':True,'usage_status':'reference_only','related_scene':'all','suggested_start_time':None,'suggested_end_time':None,'fallback_asset':'ORIGINAL','notes':'不使用原片像素或原声；字幕全文留在private缓存。'},
      {'asset_id':'ORIGINAL','title':'第二集原创工具选择与操作示意','source_url':None,'publisher':'Original production','published_at':'2026-12-01','accessed_at':'2026-12-01','local_path':'06_Graphics','license_type':'original code-native graphics; Noto font OFL','commercial_use_allowed':True,'permission_verified':True,'attribution_required':False,'usage_status':'approved','related_scene':'all','suggested_start_time':0,'suggested_end_time':None,'fallback_asset':None,'notes':'不含第三方截图；活动/说明书/算例明确标为演示。'}]
    save(TASK/'manifest.json',{'assets':assets,'public_footage_gate':'original_only_passed','voice_gate':'pending_local_key'})
    save(TASK/'publish_copy.txt','OpenAI联合创始人Andrej Karpathy的AI实操拆解，第2集：什么时候该让AI用工具？\n\n这次讲得更具体：最新事实去搜索，手头材料给文件，精确计算用程序。每一类都给出一个提问示例，并说明拿到结果后该检查什么。\n\n工具调用只是过程，来源、数据和假设仍要复核。你最想让AI帮你完成哪一类任务？\n\n参考Karpathy《How I use LLMs》（2025年2月）。案例为本片原创整理；图形为操作示意；AI生成配音。\n\n#OpenAI #Karpathy #AI实操 #AI工具 #人工智能 #效率提升\n')
    save(TASK/'操作说明.txt','第二集目标2–3分钟，延续咪仔2.0与深色（02）系列封面。\n本地配音页输入Key后，复用同设置的短试听缓存，并生成第二集全文与实际时间戳，再渲染含1秒封面的版本。没有保存上次Key，本次只在内存使用。\n无配音预览的SRT是阅读时间，不是配音对齐字幕。\n')
    print(json.dumps({'task':str(TASK),'characters':sum(map(len,PARAGRAPHS)),'reading_seconds':sum(READING_DURATIONS)},ensure_ascii=False))

if __name__=='__main__':prepare()
