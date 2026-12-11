# V3 混合媒介视觉

V3 是映刻 AutoClip 的可选后处理。它读取已经成功导出的 1080×1920、30 fps、单音轨 MP4 和对应的实际字幕时钟，输出一份新视频。六类画面包括编辑拼贴、文档证据、实拍、概念隐喻、混合数据和动态排版。

在现有聊天入口说“启用 V3 视觉”。新任务可用 `new_task.py --editorial-v3`，任务配置中的 `editorial_v3.enabled` 控制开关。钩子会在现有渲染成功后尝试生成新版。专用导出器可在完成原片后使用下列命令。带片头的 MP4 需匹配包含片头偏移的字幕时钟。

```bash
python3 -B -m editorial_v3 \
  --original /path/to/original.mp4 \
  --timeline /path/to/aligned-timeline.json \
  --output /path/to/editorial-preview.mp4 \
  --work /path/to/editorial-work --limit 30
```

以新文件名去掉 `--limit` 可生成全长。沿用相同工作目录可复用镜头缓存。渲染完成后检查关键帧、时间轴及片尾，再使用成片。

可以传入 `--beats` 绑定经核实的文稿镜头和素材，也可省略该参数使用离线规则。默认素材索引在 `visual-assets/index.json`。片例的发布日期和证据已标为 `scope: "sample"`，仅供明确引用这些 ID 的分镜使用。

## 自定义素材

复制素材目录到任务内，保留要替换的 ID，修改该条目的路径、尺寸、透明属性、标签、来源、许可和 SHA-256。使用 `--assets` 指向新的索引。图片支持 PNG、JPG、SVG，其中 SVG 通过 macOS 的 `sips` 转为缓存位图。MP4 登记为 `kind: "video"`，在实拍镜头上通过 `source_in` 设置裁切起点。原视频的单条旁白会直接复制到输出。

可通过 `evidence_adapter.import_views` 复制现有 News Evidence Engine 已审核的具体视图。数值图表仍由原 T05 模板处理，仅显示有来源的数据。临时照片及抠图的 CC0 来源和作者列在索引中。演示文档使用少量真实原文短引，网页原截图不随库分发。

## 失败回退

渲染失败时先重试，再复用原片对应时间区间。整段失败后钩子返回上一个成功的 MP4。关掉 `editorial_v3.enabled` 即使用原工作流。渲染日志记录耗时、缓存、回退、错误和 Python 进程峰值内存。

当前按现有 Python、Pillow 和本机 FFmpeg 渲染。设计规则参考 [Paper Collage 的迁移文档](https://github.com/Cliff007007/paper-collage-video/blob/main/references/vox-style-migration.md)、[Daena Paper Studio](https://daenadigital.com/resources/skills/paper-studio) 和 [Remotion Skills](https://github.com/remotion-dev/skills)。Daena 技能标记 MIT，Paper Collage 和 Remotion Skills 未核实仓库顶层许可证，未复制来源代码。Remotion 有单独的[许可证](https://www.remotion.dev/docs/license)。
