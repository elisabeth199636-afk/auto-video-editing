# AI Storyboard Director — 本机增量 MVP

与旧AutoClip并存的可选模块，消费实际配音字幕，不改TTS模型/API/音色。Phase0接入方案见根目录IMPLEMENTATION_PLAN.md。常规入口继续是“用映刻工作流制作”；以下命令用于开发/恢复。

```bash
python3 -B -m storyboard_director plan --timeline /绝对路径/timeline.json --audio /绝对路径/audio.wav --output /新的项目目录 --title 科技选题
python3 -B -m storyboard_director serve /新的项目目录
python3 -B -m storyboard_director render /新的项目目录
python3 -B -m storyboard_director render /新的项目目录 --shot S001
python3 -B -m storyboard_director import-plan /新的项目目录 /绝对路径/聊天模型分镜.json
```

普通运行复用现有Python/Pillow/FFmpeg/授权字体，不安装新Python依赖。浏览器测试用AutoClip捆绑Python3.13与已安装Playwright/系统Chrome。独立HyperFrames测试隔离安装0.10.4及78项npm依赖（ignore-scripts），不作为旧流程必需依赖，不启用云账号或付费API。仓库main标0.10.5但npm查询返回404，实测以0.10.4为准。

时间轴JSON包含duration/fps/cues/audio与timingSource。拒绝reading预览、重叠字幕、缺失或重复字幕归属、镜头时钟空白/重叠、口播无对齐修改。规则语义匹配为可解释基础，当前聊天可以导入完整视觉规划，但导入不能改变原始音频和字幕，不能改动已锁定镜头。暂不允许拖动镜头顺序或复制口播；边界只在未切断字幕时调整。

素材登记字段：asset_id、asset_type、local_path、description、keywords、source_url、source_in、source_crop、sha256、license_status、permission_verified、context_verified、license_basis。视频和截图必须通过许可、内容语义和哈希检查；无可靠对应素材时使用明确标记的原创画面。news_evidence通过assets.from_evidence复用，保留其逐视图审核。手动素材替换只使用已导入、获准的目录，不是开放文件服务器。

## 已实现模板

T01标题揭示、T02真实截图/原创摘要回退、T03社交截图/摘要回退、T04口播数字计数、T05显式核验数据柱状图、T06双栏对比、T07事件节点、T08产品/资料展示、T09有权视频切片与PIP、T10流程节点、T11观点整理、T12要点列表。全部是参数化的基础实现；折线图、逐字引用专项审核、复杂遮罩、设计工具导入、精细美术模板仍待后续阶段。

输出包含storyboard.json/md、shots/、motion_sources/、subtitles/、source_manifest.json及render_log.json。每次完整导出写renders/run-...，包含final.mp4、独立有字幕镜头、独立无字幕无声动效、实际源视频切片及合法原素材、测试区间WAV和SRT。工程预览保留AI标识；不作最终转码水印鉴定声明。

失败处理：单镜头素材/绘制错误回退原创模板；全模块错误通过integration.after_render返回旧视频。缓存按内容哈希校验，审核/锁定及UI临时URL不触发重渲染。重复导出复用镜头；中断保留成功片段及日志。仅支持同一进程的编辑版本锁；多进程并发编辑锁、跨重启redo堆栈尚未实现，历史版本文件始终保留。

回滚：关闭task.json中的storyboard_director.enabled；停止本机服务；需要移除代码时回退本次开发提交。更新技能前的备份在独立验收输出目录。原AutoClip基础配置、API Key、缓存、原视频没有迁移，不必恢复数据库。
