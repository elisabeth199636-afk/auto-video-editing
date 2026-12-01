import json,hashlib
from pathlib import Path
from dataclasses import asdict
from tts2_extension.client import Settings

from local_runtime import WORKSPACE as ROOT,FONT
TASK=ROOT/'outputs/2026-11-28_Karpathy_AI实操_第01期'
TITLE='AI总说套话？先把这三件事说清楚'
PARAGRAPHS=[
 '为什么同样用AI，你得到的总是套话？第一期，跟OpenAI联合创始人卡帕西，学一个操作习惯：管理上下文。',
 '他把对话画成一条不断延长的词元序列。你的问题和模型的回答，都会进入这次任务的上下文。可以把它理解为，AI当前参考的工作台。',
 '比如，只问：帮我做学习计划。试着补成：我刚入门，每天二十分钟，想用七天学会用AI整理资料。请用表格列出练习和成果。这是我们设计的应用示例。',
 '变化就在三件事：任务是什么，你有什么背景，输出要满足哪些约束。把相关资料放上工作台，减少让模型猜的部分。',
 '卡帕西还建议，换到不相关的话题时，新开一个聊天，减少旧内容干扰。注意，新聊天不等于关闭产品的记忆功能；重要事实仍要核对。',
 '现在就试一次：说清任务，补足背景，写明约束。下一期，继续拆解AI该在什么时候使用工具。',
]
PILOT='同样用AI，为什么你得到的总是套话？先说清任务，补足背景，再写明约束。把相关资料放到同一张工作台上。这是一段人工智能配音试听。'
SETTINGS=Settings(speaker='zh_female_mizai_uranus_bigtts',speed=.90,instruction='自然清晰的中文教程解说，语速适中，条理分明。重点词适度强调，不使用夸张卡通腔。英文AI、OpenAI和token发音清晰。',audible_watermark=False)
THEME={'background':'#F2EDE4','ink':'#222222','dark':'#171717','brand':'#B95536','light_brand':'#E9C4AF','muted':'#66615B','line':'#C5BFB4','green':'#227D60','font':FONT}
NAMES=['先整理工作台','对话如何变成上下文','把需求说具体','三件事逐一补齐','换话题时整理上下文','带走这三个动作']
READING_DURATIONS=[9,13,17,11,14,9]

def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2) if isinstance(data,(dict,list)) else data,encoding='utf-8')

def prepare():
    if TASK.exists():raise FileExistsError('Task exists; original outputs protected')
    for d in ['01_Sources','02_Documents','03_Reference','04_Footage','05_Stock','06_Graphics','07_Audio','08_Subtitles','09_Storyboard','10_Output']:(TASK/d).mkdir(parents=True,exist_ok=False)
    sources=[
      {'id':'X01','url':'https://x.com/ecommartinez/status/2126380535383515379','publisher':'Alejo / @ecommartinez','published_at':'2026-11-27T18:20:00.532Z','access':'Read public post in browser; video briefly visible; later login redirect','status':'reference_only','note':'转发声称70分钟及最新发布，不能当原视频元数据；画面与作者Excalidraw演示匹配。'},
      {'id':'YT01','url':'https://www.youtube.com/watch?v=EWvNQjAaOHw','publisher':'Andrej Karpathy','title':'How I use LLMs','duration_seconds_approx':7872,'published_at':'2025-02','status':'verified','note':'英文检索显示2/27，中文作者页面显示2/28；未获取UTC元数据，成片使用2025.02。英文自动字幕已导出供私有研究，未分发全文。'},
      {'id':'OAI01','url':'https://openai.com/index/introducing-openai/','status':'verified','note':'2015介绍文章将Andrej Karpathy列为创始团队成员。'},
      {'id':'MEM01','url':'https://help.openai.com/en/articles/8590148-memory-in-chatgpt','status':'verified','note':'记忆可引用过往聊天、保存记忆、自定义指令等；不把新聊天讲成所有上下文归零。'},
      {'id':'VOICE01','url':'https://docs.volcengine.com/docs/doubao-voice/tone-list-3?lang=zh','status':'verified','note':'官方表列黑猫侦探社咪仔2.0：zh_female_mizai_uranus_bigtts。列入音色表不代表账号实时权限已测试。'},
    ]
    save(TASK/'01_Sources/sources.json',sources)
    facts={'core_verified':True,'original_video_month':'2025-02','references':[
        {'claim':'聊天往返在演示中被解释为共同扩展的token序列','source':'YT01','start':'00:06:01','end':'00:07:55'},
        {'claim':'换到无关话题时建议新开聊天以减少干扰','source':'YT01','start':'00:16:22','end':'00:18:00'},
        {'claim':'新聊天不等于关闭产品记忆功能','source':'MEM01','kind':'current product caveat, not Karpathy quotation'},
        {'claim':'七天/每天20分钟的AI学习计划','kind':'original illustrative prompt, not source quotation or measured AI output'}]}
    save(TASK/'01_Sources/facts.json',facts)
    save(TASK/'fact_check.txt','事实核验通过：人物为Andrej Karpathy，OpenAI联合创始人之一。原片为How I use LLMs，2025年2月发布，约2小时11分；X转发不是原始发布日期。第一期参考原片06:01–07:55与16:22–18:00，均为已读自动字幕时间码，不是转发剪辑时间码。原片自动字幕有专名识别错误，中文稿已按实际术语改写。任务/背景/约束是本片编辑整理的应用结构，不冒充作者逐字清单。\n')
    save(TASK/'02_Documents/授权检查.txt','作者YouTube说明允许教育/内部培训用途，但排除商业转售、再分发和外部商业使用。本次未确认短视频平台外部剪辑发布许可，不下载原片、不使用原声、肖像截图或原屏录制。输出为原创图形、操作示意与中文解说，注明来源；学习计划界面不冒充真实ChatGPT输出。\n')
    save(TASK/'03_Reference/参考章节.txt','原作者：https://www.youtube.com/watch?v=EWvNQjAaOHw\n第一期：06:01–07:55（token序列与上下文）；16:22–18:00（换话题建议）。\n后续可选：第二期22:54–31:00思考模型；第三期31:00–42:04搜索；第四期50:57–59:00提供文件。章节存在不代表后续每期内容已核验或制作。\n')
    save(TASK/'07_Audio/narration.txt','\n\n'.join(PARAGRAPHS)+'\n')
    save(TASK/'07_Audio/tts2-config.json',{'provider':'doubao_seed_tts_2','resource':'seed-tts-2.0',**asdict(SETTINGS),'key_env':'VOLCENGINE_TTS_API_KEY','key_saved':False})
    save(TASK/'06_Graphics/theme.json',THEME)
    save(TASK/'script.txt',TITLE+'\n\n'+'\n\n'.join(f'{i+1:02d}｜{NAMES[i]}\n{p}' for i,p in enumerate(PARAGRAPHS)))
    save(TASK/'publish_copy.txt','标题：AI总说套话？先把这三件事说清楚｜Karpathy实操拆解01\n\n同一个问题，补上任务、背景和约束，会有哪些变化？这期结合Karpathy的演示，用一个原创学习计划示例，讲清楚上下文该怎么整理。原视频发布于2025年2月，画面为原创操作示意，非作者原屏录制。\n\n来源：Andrej Karpathy《How I use LLMs》。AI生成配音，独立编辑整理。\n\n#AI实操 #Karpathy #人工智能 #提示词 #效率工具\n')
    assets=[]
    for i,s in enumerate(sources):
        assets.append({'asset_id':s['id'],'title':s.get('title',s['id']),'source_url':s['url'],'publisher':s.get('publisher','official documentation'),'published_at':s.get('published_at'),'accessed_at':'2026-11-28','local_path':None,'license_type':'research reference only','commercial_use_allowed':False,'attribution_required':True,'permission_verified':False,'usage_status':'reference_only','suggested_start_time':None,'suggested_end_time':None,'related_scene':None,'fallback_asset':'ORIGINAL-GRAPHICS','notes':'不进入成片的第三方影像，仅参考事实与概念。'})
    assets.append({'asset_id':'ORIGINAL-GRAPHICS','title':'原创上下文工作台与操作示意','publisher':'Original production','source_url':None,'published_at':'2026-11-28','accessed_at':'2026-11-28','local_path':'06_Graphics','license_type':'original graphics; Noto Sans SC font under OFL','commercial_use_allowed':True,'attribution_required':False,'permission_verified':True,'usage_status':'approved','suggested_start_time':0,'suggested_end_time':None,'related_scene':'all','fallback_asset':None,'notes':'不含原片像素、录音和界面截图；示例提示词自行编写。'})
    save(TASK/'manifest.json',{'assets':assets,'public_footage_gate':'original_only_passed','voice_gate':'pending_local_key_and_pilot'})
    save(TASK/'09_Storyboard/preflight.json',{'facts':'passed','source_media':'reference_only_not_used','selected_graphics':'original','voice':'pending_key','original_audio_speed':'will be preserved','subtitles':'silent preview uses editorial reading timing only'})

if __name__=='__main__':prepare()
