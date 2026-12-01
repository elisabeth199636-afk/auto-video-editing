News Evidence Engine 0.1 — 映刻 AutoClip 画面增强插件

范围

本次实现第一、第二阶段：真实新闻/X的可见DOM截图、正文与元数据、来源库、2x关键词坐标、手动截图导入、按视图记录权利、三种截图动效、既有时间轴接入及自动后处理。
当前不是已完成的新闻视频下载/ASR/镜头切分引擎，也没有把规则和人工核对伪称为已训练的AI语义模型。第三、四阶段保留接口，后续实现。
DataMotion沿用原任务图形实现；InterviewClip、EventTimeline通用组件尚未在本模块实现。Remotion未安装，现有Pillow/FFmpeg满足当前三组件需求。

环境与依赖

Apple Silicon arm64，已验证现有AutoClip Python3.13.13、Playwright1.65.2、Pillow11.3.0、系统Chrome及AutoClip捆绑FFmpeg。代码的离线测试也可用系统Python3.9/Pillow运行。
无需pip/npm安装、无需新浏览器下载、无需API Key。trafilatura为可选适配器，当前未安装；已通过可见DOM与JSON-LD完成正文和元数据获取。方案与11个参考项目的许可/维护快照见TECH_SELECTION.json。

运行（项目根目录）

python3 -B -m news_evidence doctor

采集会自动使用AutoClip已有的Playwright Python。每次新捕获生成新asset_id，保留旧截图，不更改新闻原文，不隐藏登录/付费墙。

python3 -B -m news_evidence collect --request /绝对路径/sources.json --store /绝对路径/任务/06_Graphics/evidence

sources.json示例：
{
  "sources": [{
    "url": "https://原始媒体/新闻地址",
    "kind": "news",
    "keywords": ["原文关键词"],
    "summary": "已另行核验的原创中文摘要，可省略",
    "summary_verified": false
  }]
}
X链接使用kind=x。不会从URL猜作者/时间，必须匹配目标status ID的可见time与User-Name。普通、图片、引用、长文本沿用实际article截图；正常Show more可展开。不重建假推文，不添加互动数据。
可选 --storage-state /用户明确提供的/合法会话.json，仅在用户提供合法会话时使用，不自动读取Chrome主资料、不导出或保存新cookie。
X真实访问本次失败；本地四类DOM夹具通过，不等于已验证真实X登录访问可用。

手动导入真实截图：
python3 -B -m news_evidence import --store /绝对路径/evidence --url https://x.com/作者/status/ID --image /绝对路径/真实截图.png --metadata /绝对路径/人工核对信息.json

导入默认仍为reference_only，作者/发布时间等记录为用户提供，不伪称DOM核验。metadata.capture_verified只在真实截图已经核验时置true。

版权与发布门槛

软件许可证不授予新闻截图/视频的使用权。所有采集默认reference_only。即使标注来源，也不会自动获得发布许可。
记录独立rights receipt后才允许相应视图进入默认公开模式。至少含：
{
  "permission_verified": true,
  "basis_url": "可核查的许可或授权依据",
  "license_type": "具体许可及使用范围",
  "reviewed_at": "实际复核日期",
  "reviewed_by": "复核人或流程",
  "allowed_views": ["title", "paragraph-1"],
  "conditions": "发布、署名、编辑用途等具体条件",
  "commercial_use_allowed": true
}

python3 -B -m news_evidence approve --store /绝对路径/evidence --asset-id NE-实际ID --receipt /绝对路径/rights.json

该命令记录已完成的审核，不替代实际权利核查。公开模式要求capture_verified、permission_verified、commercial_use_allowed均true，且视图在allowed_views中；文件hash也必须一致。原始整页不因title获准而获准。允许非商用但不允许商用的素材默认也回退摘要。
未批准/损坏/访问失败时，使用明确标为“新闻摘要·原创整理（非网页截图）”的卡片。未核验摘要不展示主张，只显示资料待核验状态。纯凭关键词低分或不相关的绑定保持原画面，不随机配图。

存储

evidence/manifest.json记录全部素材、状态、元数据、URL、原始发布时间和获取时间。每个NE-ID包含原始页面PNG、原生元素PNG、透明圆角派生PNG、正文、metadata.json；views保存相对路径、尺寸、2x比例、原始DOM边界、DOM_Range关键词坐标、SHA256。
events.jsonl保存稳定失败码、权利记录和场景回退；不保存cookie、鉴权头、API Key、原始服务错误正文。
原始研究素材不要打包进公开发布文件；按选定许可范围导出最终MP4。--research-preview允许研究渲染，但全程显示“研究预览·未确认素材授权”。

三个动效组件

NewsHighlight：真实原文截图、逐词高亮、缓慢推进、关键区域放大、来源和日期；key_takeaway可加入已核对的中文整理，显式标记为中文整理，不冒充原文。
TweetCard：原生截图入场、内容揭示、DOM关键词高亮、约4度参数化透视。用户导入截图和本地测试页有不同标签，不冒充真实X截图。
NewsCollage：最多三条资料卡依次进入，逐条显示媒体和日期。可以同源对照；不得把同源或同一转载说成三方独立证实。
统一Token见tokens.json。正文区域默认x80/y400/820×940，加16px清理边缘；字幕1395–1603不覆盖，来源区保留。可按既有字幕位置调整，但配置冲突会拒绝。

时间轴绑定

绑定至少包含用户要求的scene_id、narration、start_time、end_time、asset_type、asset_id、source_url、evidence_text、relevance_score、source_start_time、source_end_time、highlight_regions、animation_type、rights_status、fallback_asset。
截图source_start/end为null，不伪造视频时间码。另有view_id、context_verified、match_method等。evidence_text须实际出现在来源标题/正文/已核验摘要，context_verified需经过上下文核对；relevance_score是编辑绑定信号，不是模型概率。
animation_type是NewsHighlight/TweetCard/NewsCollage。Collage可设asset_ids/view_ids。原声时钟直接复用已生成时间轴，highlight_at可以设为旁白关键词的官方字词时间；无声预览只能使用明确标注的阅读时钟。

推荐在既有渲染器encode前挂载（不需要改TTS/字幕/编码器）：

from news_evidence.store import Store
from news_evidence.integration import attach
attach(renderer, Store(task/'06_Graphics/evidence'), bindings, enabled=job['news_evidence']['enabled'], release=True)
renderer.encode(new_output, existing_audio)

enabled默认False，不挂载时frame不变。detach(renderer)恢复原frame。每场景错误返回该帧原图，并只记录一次错误；既有字幕、音轨、时间轴和操作入口均沿用。

如果现有内部渲染接口不适合，聊天调度器自动执行后处理：

python3 -B -m news_evidence render --store /绝对路径/evidence --bindings /绝对路径/evidence-bindings.json --input /绝对路径/原版.mp4 --output /绝对路径/证据增强版.mp4 --enable

不带--enable直接返回原片。当前后处理验证范围为9:16、30fps；尺寸按原片比例保留，默认1080×1920。音频使用packet copy，并比较音频hash，不变速、不再次TTS、不加第二层字幕。原MP4不覆盖；模块整体失败返回原路径并记录failure_stage，渲染partial清除。
后处理会重新编码画面；内部挂载通常画质和速度更好。字幕安全区必须与原片布局相符，裁切/遮挡仍需视觉复核。

测试与样例

python3 -B -m unittest discover -s tests -q
现有68项加新增16项（共84项）：授权范围/hash、禁止未核验发布、失效摘要、弱/错匹配、启停一致、场景/全模块故障、字幕安全、源码截图不变、3组件、透视、逐段显示、导入与音频包保持。

'/Applications/AutoClip Desktop.app/Contents/Resources/resources/python/bin/python3.13' -B tests/evidence_browser_check.py
仅本地夹具，8组通过：新闻JSON-LD/跨节点2x坐标、紧行高标题坐标、ASCII整词、付费墙停止，以及4种X DOM（含逐段几何）。夹具明确不是实际新闻/推文，无远程请求。

python3 -B verify_protected.py
676个初始文件保持不变。修改范围：新增news_evidence/及测试/技能说明；共享episode_production/render.py仅增加可选export_comment，旧默认不变，避免新主题继承旧Karpathy文件注释。TTS/字幕/API/模型/识别设置未改。

本次真实验收：NASA 2025-02-04、2025-07-24、2026-05-07三篇原始报道，84秒竖屏画面样片。纯文字截图按NASA媒体准则逐视图复核，不含照片、标志或人物，不暗示背书。阅读SRT不是实际配音对齐；本次没有TTS请求或新增付费调用。
最终文件、渲染耗时、当前Python进程峰值RSS、截图/失败记录见本次独立输出目录。RSS不冒充整个进程树峰值。

回滚

任务配置news_evidence.enabled=false，或不调用attach/不加render的--enable，即回原画面流程。原AutoClip产品默认不变，旧视频保留。
Git分支codex/news-evidence-engine，开发前标签pre-news-evidence-20261201。不要reset --hard或删除用户项目来回滚。取消本模块不影响既有配音及字幕缓存。

后续阶段

3：在确认视频使用依据后接已有yt-dlp、字幕/本地ASR、镜头分割、精确切片和原/成片时间码。目前未下载视频或ASR权重。
4：使用既有AI规划器/本地可选模型做跨语种上下文匹配、片段视觉复核、自动排序。当前是显式经过上下文核对的绑定及可靠的拒绝/回退机制，没有把文本关键词当视觉复核。
5：84秒画面路径已验证，新的完整有声科技新闻测试仍需用户现有TTS运行进程的Key；不会为测试升级额外付费服务。
