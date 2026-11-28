# 知乎热榜海报 Skill

通过知乎官方 `zhihu` CLI 获取当日热榜前 10 条，按内置模板生成 HTML，并导出卡片范围的透明圆角 PNG。

## 功能

- 仅通过官方知乎 CLI 获取热榜，不自行调用未授权 API 或抓取网页。
- 保留热榜排序，最多显示 10 条，只呈现 CLI 返回的字段。
- 使用 `Asia/Shanghai` 记录抓取时间。
- 安全地将 JSON 数据写入自包含 HTML 模板，标题和摘要按纯文本呈现。
- 将 PNG 裁切到海报卡片本身，圆角以外为透明像素，不带外围白底。
- 重名时追加时间后缀，不覆盖已有输出文件。

## 文件结构

```text
zhihu-daily/
├── SKILL.md
├── README.md
├── assets/
│   └── zhihu-hot-poster.html
└── scripts/
    ├── generate_html.py
    └── export_png.py
```

## 环境要求

- Python 3.9 或更新版本。
- 已按官方 `zhihu` Skill 指引安装并配置的 `zhihu-cli`，且具备查看热榜的权限。
- `browser-use` CLI 及其浏览器运行环境，用于渲染海报。
- Python Pillow（`PIL`）库，用于 PNG 卡片裁切和圆角透明遮罩。

本 Skill 不会自动安装依赖、升级 CLI、修改 `PATH` 或处理 Access Secret。请遵循知乎官方 Skill 的授权和凭证设置流程。不要将 Access Secret、Token 或其他密钥提交到仓库。

## 使用

将本仓库目录作为 `zhihu-daily` Skill 安装/放入 Agent 的 Skill 搜索目录，然后按需显式调用该 Skill。完整工作流、安全边界、CLI 检查和错误处理规则见 [SKILL.md](SKILL.md)。

也可以手动逐步执行脚本。以下 `<skill-dir>` 为本仓库本地路径，`<binary_path>` 为官方知乎 CLI 状态检查返回的绝对路径：

### 1. 生成热榜 HTML

```bash
python <skill-dir>/scripts/generate_html.py \
  --cli <binary_path> \
  --output-dir ./output/zhihu-daily
```

脚本会运行一次 `hot --limit 10` 并生成 HTML。也支持把官方 CLI JSON 写入文件后使用 `--input response.json`，或通过 `--stdin` 从标准输入读取。可用 `--captured-at "YYYY-MM-DD HH:mm"` 显式指定 Asia/Shanghai 抓取时间。

### 2. 导出透明圆角 PNG

```bash
python <skill-dir>/scripts/export_png.py \
  --input ./output/zhihu-daily/zhihu-hot-YYYY-MM-DD.html
```

脚本默认将 PNG 写在 HTML 同目录。浏览器渲染通过只监听 `127.0.0.1` 的临时 HTTP 服务完成；导出后会停止服务并关闭其浏览器会话。

## 输出

默认生成：

```text
output/zhihu-daily/zhihu-hot-YYYY-MM-DD.html
output/zhihu-daily/zhihu-hot-YYYY-MM-DD.png
```

已有同名文件时会追加时分秒后缀。PNG 的圆角外像素为透明。

## 许可

本仓库暂未指定开源许可证。除非仓库维护者另行添加许可证，使用和再分发请先取得相应授权。
