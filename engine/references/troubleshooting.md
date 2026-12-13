# 排障

## 命令找不到 Python

Windows 用 `python`；macOS / Linux 用 `python3`。若都不可用，说明没有安装 Python 3.8+，让用户安装后重试，不要试图用 Node 重写脚本。

## `site.json not found`

在项目目录外运行了脚本。所有命令的第一个参数都是项目目录，例如：

```bash
python3 <skill>/scripts/workbench.py ~/sites/my-page
```

`init_project.py` 的 `--dir` 是父目录，`<slug>` 是子目录名。

## 端口被占用

工作台会从 5173 开始自动往后找空闲端口，最多 30 个。若仍失败，手动指定：

```bash
python3 <skill>/scripts/workbench.py <slug> --port 5300
```

同一项目重复启动会占用多个端口，但只有最新一个在服务新代码。已经有一个在跑时不要重复启动。

## 打开工作台后画布空白

1. 确认服务仍在运行（终端没有退出）。
2. 直接访问 `http://127.0.0.1:<port>/preview/index.html`，看是否 404。404 说明项目里没有 `index.html`，先跑 `build.py`。
3. 页面是空白但状态正常，多半是浏览器缓存了旧的编辑脚本：强制刷新（Ctrl+Shift+R）。

## 保存无效 / 状态一直「保存中」

- 打开浏览器控制台看 `/api/save` 的响应。返回 500 时 `error` 字段有原因，常见是 `site.json` 里出现了非法 JSON 结构（例如把对象写成了字符串）。
- 工作台保存前会先渲染一遍；渲染失败就不会写盘，`site.json` 保持原样。修好数据后重新保存即可。
- 磁盘只读或被安全软件拦截时，换一个项目目录。

## 修改后刷新页面没变化

工作台保存时会重建 `index.html`。若你手动改了 `site.json`，需要重新 `build.py`，或在工作台里随便改一下触发保存。直接改 `index.html` 会在下一次保存时被覆盖。

## 图片不显示

- `site.json` 里写相对路径 `assets/images/xxx.png`，文件必须真实存在。
- 上传的图片落在 `<project>/assets/images/`，文件名会加时间戳。
- 外部 URL 必须带 `https://`；本地文件不要写绝对路径。
- 导出的单文件 HTML 会把本地图片转 base64，SVG 与超过 12MB 的图可能不转，建议压缩后再用。

## 字体和截图不一致

页面只用系统字体，不同机器会有差异（macOS 的 PingFang 与 Windows 的微软雅黑）。这是有意为之：不依赖网络字体，离线也能打开。当前版本不支持自定义字体，跨机器要求完全一致时，改用系统字体里最接近的预设，或导出后自行替换字体。

## 中文标题断行难看

`h1/h2` 已启用 `text-wrap: balance`。仍有孤字时，缩短标题，或在 `title` 里手动用 `\n` 指定断行（工作台里显示为两行）。

## 列表新增项是空的

新增列表项会复制第一项的结构。若第一项本身为空，新增项也会是空的——先填好第一项，再添加。

## 工作台里的撤销不够用

撤销栈保留 60 步，只覆盖工作台内的操作。AI 在对话里改 `site.json` 不会进入撤销栈。重要改版前先复制一份项目目录。

## 想换模板但保留内容

复制 `site.json` 的 `meta`、`nav`、`footer` 和需要的 `sections` 到新模板项目里，再 `build.py`。不要直接覆盖整个文件。

## Windows 控制台中文乱码

脚本输出以 ASCII 为主；出现乱码不影响功能。可在命令前加 `set PYTHONIOENCODING=utf-8`（cmd）或 `$env:PYTHONIOENCODING="utf-8"`（PowerShell）。
