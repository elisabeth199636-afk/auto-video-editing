# 分镜导演 MVP 的实际接入

工作目录为local-runtime.json的runtime_root；用户入口仍是映刻聊天。用户只要方案时仅分析，等待用户明确确认后才制作。

1. 沿用原事实/权利核对、文稿、豆包2.0、缓存和实际字幕时间轴。不要为导演测试新买API、生成新配音或假设已有视觉识别模型。
2. 将真实时间轴JSON交给`python3 -B -m storyboard_director plan --timeline <timeline.json> --audio <audio.wav> --output <新的导演项目目录> --title <标题>`；也可用`--srt`和实际音频。`--assets`读取显式登记的素材清单。SRT须确实对应配音，不能把阅读预览标成真实对齐。
3. 当前聊天负责语义和镜头叙事，结合原文及真实素材修订生成的shots；输出proposal.json后运行`python3 -B -m storyboard_director import-plan <导演项目> <proposal.json>`。它保留原音频和字幕，校验连续时钟、口播一致性及锁定镜头。规则规划是确定性基础，不是已经调用过的付费模型。
4. 对需要审核的任务，`python3 -B -m storyboard_director serve <项目目录>`打开只监听127.0.0.1的token保护本地页；可编辑文字/模板、选择已审核素材、锁定、撤销/恢复、重渲染单镜头、调整不切断字幕的边界。URL token只用于本机预览，不存GitHub。没有强制增加每次人工操作。
5. `python3 -B -m storyboard_director render <项目目录>`自动缓存逐镜头视频，合成单音轨MP4，并导出无字幕无声动效、SRT、原配音的测试区间、来源清单、合法原素材、实际源片切片及参数源文件。`--shot S001`只渲染一镜头。每次完整导出写入新的renders/run-...，不覆盖原片。关闭功能或模块失败时保留既有结果。
6. 既有第一、二集voice_server在Basic渲染后有显式可选钩子，只读task.json的storyboard_director.enabled；无该配置时返回原路径。不要运行固定旧TASK来制作新主题。

真实截图复用news_evidence.Store，由`storyboard_director.assets.from_evidence(store)`转成素材目录；其按视图的授权/哈希校验继续有效。未授权、失败或低相关素材不会自动绑定。原始视频须有使用依据、源时间码和文件哈希；只裁切明确可用的本地文件，不自动下载受限媒体。

模板参数在shots及motion_templates/theme.json集中配置；`visual_items`用于同一模板内的要点/节点，必须与对应口播一致。T05当前支持显式核验数据的柱状对比；没有合法数据时显示缺失状态，不制造行情折线。T11默认标为观点整理，不能当逐字引用。截图/产品示意标签与真实证据区分。

HyperFrames0.10.4在private/hyperframes-probe隔离验证，HTML/GSAP3秒1080×1920/30fps与透明MOV已实跑。适配器`storyboard_director.hyperframes.render_html`只渲染明确编写的本地composition，不自动安装、不使用云/TTS；遥测关闭。它不是默认逐镜头引擎，GSAP有独立Standard License，字体/资产许可也不继承Apache许可。剪辑软件实机导入尚未验证。

验收样本为已有科技教程的43.83秒片段，复用原配音；不是新新闻发布。当前仍缺：自动视频视觉语义识别、长片场景检测、镜头复制/重排与同步重配音、设计工具Token导入、全自动网上素材检索，以及12模板的完整美术设计。不要把本MVP说成完整Phase2–5产品。


## V3 混合媒介

用户在聊天里说“启用 V3 视觉”时，新任务使用 `new_task.py --editorial-v3`，已有任务可通过本次配置显式启用 `editorial_v3.enabled`。先按原流程出一版成片。处理已有成片时直接复用原音轨和真实字幕时钟，保留原视频。配音、分析和字幕仍由现有流程负责。

用完整口播规划画面，按 2–5 秒的语义节奏选择拼贴、真实文档、实拍、概念动画、数据或动态排版。用任务 `beats` 和素材索引记录同题事实及授权；自动规划使用本地规则。带片头的成片必须使用已经包含片头偏移的时钟。常规后处理钩子收到匹配的成片和时钟时会应用 V3。任务专用导出器若绕开钩子，在最终版产生后调 `python3 -B -m editorial_v3`，用 `--limit 30` 先看样片，然后去掉时长限制导出全片。单镜头故障回退原版对应区间，整段失败保留原版。细节见运行目录的 `editorial_v3/README.md`。

## V3.1 视觉编排和布局预检

制作前在工作流目录运行 `python3 -B -m editorial_v31 read-guide`。配置指向 Obsidian Visual-Library。用 `new_task.py --editorial-v31` 或显式配置 `editorial_v31.enabled`。复用已经导出的原片和同钟字幕，使用 `python3 -B -m editorial_v31 render --help` 查阅直接后处理参数。首次先做短样片和关键帧检查，再导出全长。

程序读取同一套视觉和排版参数，以语义组件与可组合区域编排，通过预检记录构图占比、画面几何与语义标注。若任务同时启用 V3，设计库不可用或 V3.1 整体失败会进入 V3，其他情况保留已经成功的上游成片。旧版工作流按原入口使用。

## V3.2 导演指令

通读全稿和真实时钟。先列出 V3 原画面应保护的标题、照片、图表、事实、文档与来源。仅修正已定位的缺陷。按事件、观点和主体写 topic，主场景首节点填 cut_reason、scene、title、assets，后续沿用同一 topic，用 at、detail、可选 inset 写局部推进。切场时解释上一场容纳不了哪些信息。把分镜和资产索引相对路径写入 task.json 的 editorial_v32.beats 与 assets。缺少专题分镜时走离线语义规划。核对 preservation、continuity 和编码关键帧，尤其关注新闻摘要与直接引语的区别。--no-editorial-v32 可关闭。
