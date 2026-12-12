# 映刻 AutoClip 工作区

开始视频视觉生成、视觉组件开发、分镜编排或排版优化前，运行 `python3 -B -m editorial_v31 read-guide`，从本机配置的 Obsidian Visual-Library 读取当期规范。命令输出指南指定的正文及版本。路径优先使用 YINGKE_VISUAL_LIBRARY，或仓库下 config/visual-library.local.json 的 library 字段。外置盘离线时记录读取异常，并使用既有视觉流程。

新视觉版本使用独立输出，复用已对齐的音轨和字幕。合成前执行 Visual QA，合成后检查关键帧、声画时间轴和解码。素材保留来源与使用许可。


## 2026-12-12 · V3.2

新任务先执行 python3 -B -m editorial_v31 read-guide。按 STORYBOARD_RULES 编排，继承原图层并记录换场理由，检查 Visual Preservation QA 和 Narrative Continuity QA。
