# AutoClip V3.1 视觉编排

在现有映刻聊天入口指定“启用 V3.1 视觉”。任务创建器支持 `--editorial-v31`，任务配置对应 `editorial_v31.enabled`。从成功的基础成片进入视觉后处理，全程使用缓存音轨及真实字幕时钟。

## 规范读取

按优先级使用当前任务的 `editorial_v31.visual_library` 或命令的 `--library`，环境变量 `YINGKE_VISUAL_LIBRARY`，最后是本机忽略跟踪的 `config/visual-library.local.json`。配置文件形如 `{"library":"/path/to/AutoClip/Visual-Library"}`。设计库根目录旁是 `AGENT_GUIDE.md`，其 `style/` 子目录放正式文件。

```bash
python3 -B -m editorial_v31 read-guide
python3 -B -m editorial_v31 tokens --output design.json
python3 -B -m editorial_v31 render --original 原片.mp4 --timeline 实际时间轴.json \
  --output 新样片.mp4 --work 工作目录 --limit 30
```

`render` 支持可选的 `--assets`、`--beats` 与 `--font`，去掉 `--limit` 生成全片。节目样片可以指定阶段性分镜，通用任务使用离线规则依据字幕和已审核素材编排。

## 素材接入

正式素材放在 Visual-Library 的 `assets/`。沿用 V3 索引结构，在 `assets/index.json` 的 `assets` 对象里登记稳定 ID、同目录下的相对路径、`kind`、语义标签 `tags`、像素尺寸、透明属性、`source`、`license`、`approved` 和文件 `sha256`。相同 ID 优先读取外部素材。新素材可标注 `temporary` 及允许使用的范围。索引读取直接引用源文件，SVG 转换结果和镜头视频为临时缓存。更换素材时更新来源、许可和哈希。视频还需确保起点至镜头结束有足够可用时长。

## 输出、检查与回滚

质检检查分镜、布局、标注和来源登记，采样动画多个时点。媒体真实出处和授权由既有素材核验流程及人工复核确认。运行目录保留分镜、`visual-qa.json` 和 `render.json`。故障日志位于任务内 `09_Storyboard/editorial-v31/`。单镜头回退截取原片同时间段，缺设计库或整段流程错误走任务已开启的 V3，否则用上游成片。将 `editorial_v31.enabled` 设为 `false` 即可独立关闭。

正式后处理复用 Pillow 和 FFmpeg 的分镜管线。目前支持既有 1080×1920、30 fps 出片规格。可选的 `remotion/index.tsx` 独立验证相同的设计参数。用 Renderer 所在目录的 Remotion CLI 将 `VisualLayoutV31` 导出为 MP4，传入 `--props`，其中包含 `design`（上面导出的完整 JSON）、`heading`（字符串）及 `text`（字符串数组）。该入口以 Remotion 4.0.549 和已有本地 Chrome 验证。
