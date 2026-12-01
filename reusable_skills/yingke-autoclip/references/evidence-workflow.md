# News Evidence Engine：画面流程 v1.1

新增位置：**来源核验 → 分镜 → 证据采集与权利审核 → 旁白对应与截图动效 → 原有字幕/TTS/合成导出**。

当前完成新闻/X截图管线、素材库、3组件与时间轴/后处理接口。视频切片、ASR及完整AI排序不在已完成范围。先确认本机`news_evidence/`存在，必要时读项目的`news_evidence/README.txt`与`TECH_SELECTION.json`。

## 新任务操作

1. 从用户提供的链接识别新闻或X来源。只采集与本片事实有关的URL，不为填画面搜索无关报道；YouTube视频获取留待独立授权与第三阶段。
2. 用现有旁白/分镜提供原文关键词及已核验的原创中文摘要，调用 `python3 -B -m news_evidence collect --request <sources.json> --store <task>/06_Graphics/evidence`。命令会复用AutoClip的Playwright Python，不安装环境、不调用模型。
3. 看实际截图、元数据、DOM坐标与日志。原始截图、裁切、来源、原始日期、获取时间均保留。验证来源原文与本段叙述是否一致，不把转发日期当发布日期。
   若失败发生在`browser_launch`，先检查沙盒/浏览器执行权限，按工具权限流程取得本次所需权限再采集，不把环境错误说成网站付费墙，也不为此重复安装浏览器。采集命令可部分成功，必须看逐来源状态。
4. 默认截图只供研究。只对具有实际使用依据、范围清楚的视图记录rights receipt；用`approve`记录审核结果。不得因网页可看、标注来源、软件MIT许可或NASA域名就批准整页。源素材与第三方图片、人物、标志分别看。完整截图不要混入公开交付包。
5. 没有许可就用原创摘要。`summary_verified=true`仅用于已通过其他可靠来源核对的事实；无法核验则保持false并显示“新闻来源待核验”，不制造新闻/推文内容。X失败时作者和时间留空；可用用户提供的合法会话或导入真实截图，不碰主Chrome资料和cookie。
6. 创建显式分镜绑定，包含用户所需字段及`context_verified`、`view_id`、`match_method`。`evidence_text`必须在实际来源中；`relevance_score`是编辑选择信号而非ML概率。上下文未核对、文本不匹配或低分时保留原画面。
7. 在原renderer.encode之前调用 `news_evidence.integration.attach(renderer, store, bindings, enabled=job['news_evidence']['enabled'], release=True, tokens=optional_path)`，字幕和声音仍由原流程产生。若内部结构不合适，由聊天调度器自动调用`news_evidence render ... --enable`处理原MP4，用户不用额外操作。
8. 画面检查后返回新MP4，保留原Basic。后处理直接复制原音频包并校验hash；仅覆盖配置的主体区域。字幕位置不同需改Token安全区，不能盲用默认。角色/数据不能被挡；单场景失败返回原图，全模块失败返回原片。

## 视觉选择

- 新闻事件：NewsHighlight标题截图；关键事实用真正对应的正文视图。
- 人物观点：TweetCard展示真实原生截图；没有原始推文时使用明确的摘要，不能用重建作者/时间/互动数据的假卡。
- 多方或同源资料对照：NewsCollage，逐条日期与来源；同源材料不能称为独立交叉证实。
- 关键数字、原理：优先既有原创图表/流程示意，无依据的连续行情禁造。

三个组件使用统一tokens.json。高亮坐标源自DOM Range，按截图像素存储；缩放/透视先在原图坐标合成，保持高亮与字词一致。中文要点是编辑整理，标记为中文整理，不修改截图中的新闻文字。

有配音时`start_time/end_time/highlight_at`从官方字词时间轴取得。没有声音只能生成标明阅读时间的预览。封面偏移在所有字幕与场景时钟同步处理。

## 开关与已知限制

本命名流程Motion新任务默认启用该能力，但没有可靠证据时自动沿用原画面；Basic默认不启用。用户可说“关闭新闻证据素材”，或内部使用`new_task.py --disable-evidence`。

本次真实NASA新闻页面采集成功，真实X公开访问失败；4种X结构仅本地夹具通过。不能说X登录问题已解决。84秒新闻画面样片无配音，TTS未调用；其阅读SRT不是真实口播对齐。更多自动语义/视频视觉复核仍需第三、四阶段。
