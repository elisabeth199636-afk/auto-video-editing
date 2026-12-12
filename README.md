# 自动视频剪辑 · 映刻 AutoClip

在Codex聊天中提交链接、合法素材或文稿，调度本机工具制作中文竖屏短视频。此仓库保存**映刻 AutoClip 的增量源码与技能**，包括AI分镜导演MVP、本地分镜编辑器、独立镜头缓存与渲染、新闻证据截图、豆包2.0配音、字幕时间轴及素材包导出。

当前入口仍是聊天，由Codex完成内容核对和模块调度。通用分镜CLI消费已经对齐的文稿/字幕/音频；它不等于任意链接自动调研到成片的无人值守CLI。历史案例适配器保留原主题，不能直接改名运行来制作新视频。AutoClip Desktop作为外部本机环境使用，其安装程序及资源不在本仓库分发。

## 工作流程

素材输入 → 来源与事实核验 → 脚本 → 豆包2.0配音 → 精确字幕时间轴 → 分镜导演规划 → 素材匹配与权限核对 → 可选分镜审核 → 独立镜头渲染 → 合成、视觉检查 → MP4、字幕、素材包、封面和发布文案。

默认输出1080×1920、9:16、30fps。Motion可回退Basic；保留原片，新增任务与增强版分别保存。配音预设为豆包语音合成2.0「黑猫侦探社咪仔2.0」，语速0.90、音量1.0、音高0、48kHz。

## 当前实现范围

| 环节 | 当前状态 |
| --- | --- |
| 新闻原始页面、标题/正文截图 | 已实现；可见DOM、JSON-LD、2倍像素比 |
| 关键词位置 | DOM Range几何，包含跨节点与标题边界处理；不依赖OCR |
| X截图 | 已实现采集/导入接口；本次真实公开访问失败，支持用户提供合法会话或真实截图 |
| X普通、图片、引用和长文本结构 | 明确标记的本地夹具通过，不等同于真实X访问已打通 |
| NewsHighlight、TweetCard、NewsCollage | 已实现；高亮、局部放大、逐段显示、透视和多卡片入场 |
| TTS/字幕/合成 | 复用现有2.0客户端、缓存、官方词时间与FFmpeg |
| AI Storyboard Director | Phase0/1和最小渲染闭环已验收；当前聊天视觉方案导入 + 可解释规则回退，无新增付费分镜模型 |
| 本地分镜工作台 | 编辑文字/模板/已审核素材、锁定、撤销/恢复、单镜头预览、受约束的相邻边界调整 |
| 独立镜头与素材包 | 内容哈希缓存、无字幕无声动效、合法本地源片裁切、参数源文件和完整MP4；每次导出新目录 |
| T01–T12模板 | 统一临时Theme的参数化基础实现；T05为显式核验数据柱状图，精细美术和复杂图表尚待完成 |
| HyperFrames | 0.10.4隔离验证HTML/GSAP竖屏MP4及透明MOV；可选适配，尚未替代默认Pillow/FFmpeg引擎 |
| 新闻视频获取、ASR、镜头切分 | 尚未接入本引擎的完整生产链 |
| AI自动排序及视频视觉语义复核 | 尚未完成；目前使用经过上下文核对的显式绑定 |
| Remotion | 已评估许可，当前未安装、未作为运行时依赖 |

完整开源项目对应关系见 [OPEN_SOURCE.md](OPEN_SOURCE.md)。软件许可与新闻/推文/视频内容使用权分别审核。

本次升级的接入设计、阶段结果与回滚说明见 [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)、[PHASE_REPORT.md](PHASE_REPORT.md)。长片视觉理解、ASR、自动网络素材排序、镜头复制/重排与同步重配音、Figma/MasterGo导入和稳定X登录会话仍未完成。

## V3.2 连续叙事

在 Codex 聊天中说“用映刻 AutoClip 把这篇文稿做成中文竖屏短视频”，再附上文稿或链接。新 Motion 任务默认选择 V3.2。重做旧片时可说“用 V3.2 重做这个项目的画面，复用原配音和字幕，先出 30 秒预览”，并提供项目目录。

V3.2 按主题组织主场景，在同一画面内用多个信息节点推进。视觉继承和连续性检查记录在 visual-qa.json。基础版用 `--mode basic`，历史版用 `--editorial-v3` 或 `--editorial-v31`，单独关闭新版用 `--no-editorial-v32`。

### 本地设计库与重放

先按下文配置运行环境。将环境变量 `YINGKE_VISUAL_LIBRARY` 指向已配置的 Visual-Library 目录。设计库由外部维护，父目录的 AGENT_GUIDE.md 需注明 3.1 基础样式版本。库内 style/ 包含 STYLE_GUIDE、COMPOSITION_RULES、STORYBOARD_RULES、LAYOUT_RULES、TYPOGRAPHY_RULES、ANNOTATION_RULES、MOTION_RULES、VISUAL_QA 八份 Markdown，以及 visual-tokens.json 和 layout-tokens.json。后者的 continuity 提供 version、seconds、animation_seconds、minimum_shared_terms 和 review_gap。缺库时，聊天制片的后处理记录错误并回到上游成片。独立命令会直接报告缺失项。

```bash
python3 -B -m editorial_v31 read-guide
python3 -B -m editorial_v31 render --edition 3.2 --original input.mp4 --timeline timeline.json --work work/v32 --output preview.mp4 --limit 30
```

完整导出时去掉 `--limit 30` 并指定新文件名。可通过 `--beats` 传入专题分镜，通过 `--assets` 传入已审核的素材索引。详见[导演指令](reusable_skills/yingke-autoclip/references/director-workflow.md)和[设计库接入](editorial_v31/README.md)。

## V3 混合媒介视觉

在现有聊天入口说“启用 V3 视觉”，为本次任务添加可选的混合媒介画面。V3 使用原片、已对齐字幕和单条原声，按镜头缓存并导出新 MP4。镜头失败时使用原片同一时段，模块失败时返回已成功的上游成片。新的任务脚手架也支持 `--editorial-v3`。本机验收交付了 30 秒样片和 95.57 秒完整片。替换素材、复跑与回滚见 [V3 视觉模块](editorial_v3/README.md)。

## 分镜导演的最小运行方式

先完成下方本机路径配置，再提供实际配音时间轴或已对齐的SRT。无阅读预览冒充实际配音时钟，无额外TTS调用。

```bash
python3 -B -m storyboard_director plan \
  --srt /path/to/aligned.srt --audio /path/to/narration.wav \
  --output /path/to/new-director-project --title 科技选题
python3 -B -m storyboard_director serve /path/to/new-director-project
python3 -B -m storyboard_director render /path/to/new-director-project
python3 -B -m storyboard_director render /path/to/new-director-project --shot S001
```

已有时间轴可用`--timeline /path/to/timeline.json`代替`--srt`。分镜可先由当前聊天模型理解内容后导入；规则为离线基础，不冒充已调用额外AI服务。细节见[模块运行说明](storyboard_director/README.md)。分镜页只监听127.0.0.1，地址含临时访问token，不应公开分享。

旧任务缺少启用配置时继续原路径。新Motion任务开启导演；Basic关闭，或将`task.json`的`storyboard_director.enabled`设为false。单镜头失败回退原创画面，整个模块失败保留旧视频。历史样片/音频没有随源码公开，因此`storyboard_director.demo`需要你自有的对应样本；通用CLI及自包含测试不要求这些私有文件。

HyperFrames是可选项，普通路径不需要Node依赖。如需自行复测隔离CLI：

```bash
npm install --ignore-scripts --no-audit --no-fund \
  --prefix private/hyperframes-probe hyperframes@0.10.4
```

需要Node>=22.19、系统Chrome与FFmpeg；独立适配器不自动安装或调用云服务。HyperFrames与GSAP、字体/素材的许可分别适用。透明通道像素已验证，Premiere/Resolve等软件的实机导入尚未验证。

## 本机配置

已经有AutoClip Desktop、系统Chrome与Pillow的macOS Apple Silicon环境可以优先复用。已验收环境包括AutoClip捆绑Python3.13.13、Playwright1.65.2、Pillow11.3.0和arm64 FFmpeg；离线代码也在系统Python3.9运行。

```bash
python3 -B tools/configure_runtime.py
python3 -B -m news_evidence doctor
```

配置脚本只记录本地路径，不安装程序、不联网、不接收Key。生成的`config/runtime.local.json`不提交Git。缺少FFmpeg或字体时，显式提供路径：

```bash
python3 -B tools/configure_runtime.py \
  --ffmpeg /path/to/ffmpeg --ffprobe /path/to/ffprobe \
  --font /path/to/NotoSansSC-Medium.ttf \
  --font-license /path/to/font-license.txt
```

字体文件自行准备；仓库仅保留Noto许可证文本，不包含字体二进制。可用环境变量`YINGKE_WORKSPACE`、`YINGKE_FFMPEG`、`YINGKE_FFPROBE`、`YINGKE_FONT`及`YINGKE_FONT_LICENSE`覆盖路径。

安装聊天技能：

```bash
python3 -B tools/configure_runtime.py --install-skill
```

已有同名技能时默认保留；明确加`--replace-skill`才会先备份再替换。之后在同一台电脑的Codex新聊天中输入：

```text
使用 $yingke-autoclip，开启新闻证据素材，
把这个链接制作成75秒中文竖屏视频：[链接]
```

仍未识别名称时，让聊天先读取本机`~/.codex/skills/yingke-autoclip/SKILL.md`。跨设备需先配置本机环境，技能文件不会携带旧聊天、API Key或用户素材。

## 新闻证据模块

```bash
python3 -B -m news_evidence collect \
  --request /path/to/sources.json --store /path/to/task/06_Graphics/evidence

python3 -B -m news_evidence render \
  --store /path/to/evidence --bindings /path/to/bindings.json \
  --input /path/to/basic.mp4 --output /path/to/enhanced.mp4 --enable
```

详细请求格式、视图级授权记录、时间轴挂载、Token、失败日志与回滚方法见 [模块说明](news_evidence/README.txt)。默认采集结果为`reference_only`；有可核查使用依据的视图才进入公开模式。无依据则使用明确标记的原创摘要，未核验事实不伪装成真实报道。

X访问失败时按 [截图提交说明](docs/X_SCREENSHOTS.md)补充。少量图片直接发，长推文/线程按顺序打包；原链接始终保留。截图不能代替需要剪辑的原始视频。

## 配音与Key

当前制作使用用户已开通的豆包2.0服务，不自动购买资源或切换付费供应商。Key仅从实际运行进程的`VOLCENGINE_TTS_API_KEY`读取，可使用已有隐藏输入或受保护的本机表单；不通过聊天、Git或任务配置传递。

缓存命中复用音频。失败/不确定请求不自动重发，避免重复费用。没有Key时可生成无配音画面预览及完整文稿，阅读SRT必须明确标记为未对齐声音。

映刻预设不请求豆包可选的结尾节奏声（`audible_watermark=False`），继续请求隐式元数据标识，并保留画面AI配音说明。客户端默认True及旧缓存保持兼容，两个设置缓存隔离；不裁掉已有源音频中的标识。该优化没有更换模型、音色、语速或鉴权。见[片尾声音记录](docs/AUDIO_TAIL.txt)。

`tts_extension/`保留独立3.0适配代码，未作为当前默认配音路径；不要混用2.0和3.0的音色、请求及鉴权参数。

## 验证记录

最新本机源码通过105项回归、11项分镜页浏览器交互检查；676个旧文件保护检查通过。复用既有科技解说及原配音完成43.83秒、10镜头、1080×1920/30fps单音轨工程验收片，付费API调用0。另有早期84秒无配音新闻截图验收。样片、原始网页截图、声音、浏览器会话和私有基线没有上传。

公开源码可运行：

```bash
python3 -B -m unittest discover -s tests -q
```

公开副本本次运行105项测试，其中80项通过、25项因缺少私有历史任务文件而明确跳过；这与完整本机验收的105项全部通过不同。浏览器夹具另用已有Playwright Python运行：

```bash
python3 -B tests/evidence_browser_check.py
```

`episode_production/`、`episode2_production/`和`news_production/`保留具体案例适配代码，不能直接把旧事实当作新新闻。新任务须重新核验来源并创建独立适配器。

## 发布与许可边界

本次为清理后的源码快照，不包含原工作站Git历史、数据库、登录态、密钥、缓存、用户素材或成片。公开副本的路径改为本机配置，原有生产项目保持不变，见 [源码发布说明](docs/PUBLIC_EXPORT.md)。

原创代码尚未指定统一对外开源许可证；公开可读不代表已授予任意再分发或商用许可。第三方项目保持各自许可，见 [第三方说明](THIRD_PARTY_NOTICES.md)。新闻截图、推文、采访、音色服务、字体及品牌使用条件也分别适用。
