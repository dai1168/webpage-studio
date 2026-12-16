# Webpage Studio

[简体中文](#webpage-studio) · [English](#english)

**不写代码，把网页拖出来。** 也可以对 AI 说一句需求，让它先把页面搭好，你再点一点、拖一拖。导出是一份干净的独立 HTML，不依赖任何平台。

**Drag a website out — no code required.** Or describe what you want to an AI agent, let it draft the page, then tweak it by clicking and dragging. Export is clean standalone HTML with no platform lock-in.

[在线介绍页](https://dai1168.github.io/webpage-studio/) · [下载桌面版](https://github.com/dai1168/webpage-studio/releases/latest)（Windows / macOS / Linux） · [58 秒短片](https://dai1168.github.io/webpage-studio/#sec-film) · [反馈与讨论](https://github.com/dai1168/webpage-studio/discussions)

![拖区块，页面自己长出来](docs/media/demo.gif)

> 项目还在早期测试阶段（2.x）：核心流程已经跑通，功能仍在快速打磨，偶尔会有小毛病。遇到问题或有想要的功能，欢迎到 [Discussions](https://github.com/dai1168/webpage-studio/discussions) 说一声；明确的 bug 或安装失败请直接开 [Issue](https://github.com/dai1168/webpage-studio/issues)。上面的 GIF 是 58 秒概念短片的一段，完整版在[介绍页](https://dai1168.github.io/webpage-studio/#sec-film)。
>
> Early beta (2.x): the core flow works, but rough edges are expected. Please report problems or wishes in [Discussions](https://github.com/dai1168/webpage-studio/discussions), or open an [Issue](https://github.com/dai1168/webpage-studio/issues) for a clear bug or install failure.

## 它是什么

说一句话得到网页，或者完全手搓一个；改到满意后导出成不依赖任何平台的 HTML。

AI 把需求写成一份 `site.json`，渲染器把它变成结构永远合法的页面；同一份 `site.json` 又驱动一个本地可视化工作台，于是「生成」和「微调」被拆成了两件事。零依赖，只用 Python 标准库，离线可用。

```
site.json  ─render──▶  index.html / about.html / …
     ▲                        │
     └──── visual workbench ──┘   （画布、表单、主题、分页、导出）
```

![桌面版：模板、项目与 MCP 配置](docs/assets/images/hub.png)

| 手机外壳 | 笔记本外壳 |
|---|---|
| ![iPhone 预览](docs/assets/images/preview-phone.png) | ![MacBook 预览](docs/assets/images/preview-laptop.png) |

## 三种形态，一套引擎

| 形态 | 适合 | 安装 |
|---|---|---|
| **桌面应用** | 独立应用窗口（Windows 用 `WebpageStudio.exe`，macOS / Linux 用 Chrome 的无地址栏 `--app` 窗口）、多项目管理、一键开工作台、改项目存放位置、导入已有项目、手动打开成品预览 | Windows 双击 `WebpageStudio-Setup-*.exe`；macOS 用 `webpage-studio-desktop-macos.zip`；Linux 用 `webpage-studio-desktop-linux.zip`；或解压 `webpage-studio-desktop.zip` 后运行 `python install.py --yes`（见下方） |
| **Agent 技能** | 让 AI 生成初稿，你再在工作台里改 | 解压 `webpage-studio-skill.zip` 到 `~/.workbuddy/skills/`，或解压后 `python install.py --yes` |
| **MCP 插件** | 把建站能力接进 DeepSeek / Claude / Cursor 等 | 解压 `webpage-studio-deepseek.zip` 后 `python install.py --yes [--write-config mcp.json]` |

三者共用 `engine/`，安装脚本都支持 `--yes`，智能体可以自己执行。各发行包都在 [Release](https://github.com/dai1168/webpage-studio/releases/latest) 附件里。

**让智能体帮你装**：把仓库发给智能体，说「帮我装一下」即可。它会先按 [`INSTALL.md`](INSTALL.md) 问你选桌面版还是 Skill 版、把两者的特点列出来，再按你的选择安装。

## 能力

- **15 个内容组件**：首屏、自由区块、信任条、功能网格、图文分栏、图集、数据、流程、价格、评价、团队、问答、行动、联系表单、纯文字
- **11 种基础元素**：标题、文字、图片、按钮、输入框、多行输入、下拉框、滑块、勾选框、分割线、间距，可自由组合
- **多页面**：新建 / 复制 / 删除 / 设为首页 / 是否进导航；按钮与图片可绑定「跳到某个分页面」
- **自定义元素**：定义字段、HTML 模板与 CSS，存进项目的 `elements.json`，可跨区块复用
- **点击即定位**：编辑模式点画布上的区块或元素，右侧面板自动滚动并高亮对应表单
- **画布内拖动**：编辑模式左键拖动元素即可调整位置，偏移写回 `site.json` 并随导出 HTML 保留
- **真实设备外壳**：预览时页面装进 iPhone（灵动岛、状态栏、侧键、Home 条）、iPad、MacBook（红绿灯、地址栏、摄像头凹槽、铝底），超出可用区域自动等比缩放
- **主题系统**：7 套预设、7 个颜色逐项可改、字体 / 圆角 / 内容宽度 / 留白；`theme.style` 还可切换视觉语言
- **导出**：单文件 HTML（图片内联，双击可看）或多页 zip

## 桌面版能做什么

- **独立桌面窗口**：双击后是 `WebpageStudio.exe` 自己的窗口、图标和任务栏项（基于系统自带的 WebView2，不经过 Edge/Chrome 的标签页与地址栏）；关闭窗口会同时结束本地服务，重复双击只会唤起已有窗口。系统缺少 WebView2 时会自动回退到默认浏览器。
- **项目位置可改**：「我的项目 → 项目位置」里选个文件夹就行；可勾选把现有项目一起移过去（不勾选则只切换位置）。改动会同步到启动脚本、快捷方式和智能体的 MCP 配置，桌面版与智能体始终用同一个项目目录，不会出现「智能体建了项目但桌面里看不到」。
- **导入已有项目**：「导入项目」选择一个含 `site.json` 的项目文件夹，或一个装着多个项目的上级文件夹，会复制进当前项目位置（重名自动加后缀，原文件夹不动）。
- **应用内预览**：项目列表里点「预览」在右侧打开成品页面（按需重新构建）。侧边栏里的自动预览属于智能体窗口：用 MCP 插件的 `studio_export` 导出后，页面会在支持 MCP Apps 的智能体右侧栏里直接打开，桌面版只负责项目列表自动刷新。
- **应用内提示与一键更新**：所有提示（更新、卸载、移除项目、连接 MCP、更改位置、导入）都是应用内对话框；有新版本点「立即更新」自动下载、覆盖并重启应用。
- **MCP 自动配置**：安装时写入 `mcp-config.json` 并合并到 WorkBuddy（一定）以及检测到的 Cursor / Claude Desktop；标题栏 MCP 徽标显示连接状态，未连接时点开可一键写入。

## 快速开始

### 方式一：Windows 双击安装（推荐给不想碰命令行的你）

1. 打开[最新 Release](https://github.com/dai1168/webpage-studio/releases/latest)，下载 `WebpageStudio-Setup-*.exe`（约 10 MB）。
2. 双击运行，进入安装向导：欢迎页 → 点「下一步」到「选择安装位置」页（默认 `D://WorkBuddy//WebpageStudio`，可点「浏览…」换位置，页面会显示所需空间、可用空间和已有旧版本提示）→ 点「安装」→ 完成后点「完成」（默认勾选立即启动）。
3. 主界面是一个独立的桌面窗口（`WebpageStudio.exe`），桌面和开始菜单也会有快捷方式；同时为检测到的智能体自动写入 MCP 配置（WorkBuddy 写入 `~/.workbuddy/mcp.json`，检测到 Cursor / Claude Desktop 时一并写入，已有的其他 MCP 服务会保留）。

安装包自带运行环境，不需要另外装 Python。它没有代码签名，Windows 可能弹出「已保护你的电脑」：点「更多信息」→「仍要运行」即可；哈希可以在 Release 附件 `SHA256SUMS.txt` 里核对。

### 方式一 B：macOS / Linux 桌面版（需要系统 Python 3.8+）

1. 打开[最新 Release](https://github.com/dai1168/webpage-studio/releases/latest)，按系统下载：macOS 用 `webpage-studio-desktop-macos.zip`，Linux 用 `webpage-studio-desktop-linux.zip`。
2. **macOS**：解压后双击 `Install Webpage Studio.command`（首次若被 Gatekeeper 拦住：右键 →「打开」）。安装到 `~/Library/Application Support/WebpageStudio`，并在 `~/Applications` 生成 `Webpage Studio.app`（带图标，可从启动台打开）。
3. **Linux**：解压后在终端运行 `./install.sh`。安装到 `~/.local/share/webpage-studio`，并写入应用菜单入口 `webpage-studio.desktop` 与 `start.sh`。
4. 两个平台都会自动写入 MCP 配置、创建启动入口并打开应用；有 Chrome / Chromium（macOS 也支持 Edge / Brave）时用独立的 `--app` 窗口，没有时用默认浏览器打开。应用内更新、卸载、项目位置、导入项目等能力与 Windows 版一致。

### 方式二：命令行 / 源码（需要 Python 3.8+）

不需要 Node、不需要 npm、不需要联网。

```bash
git clone https://github.com/dai1168/webpage-studio.git
cd webpage-studio

# 1. 装成一个项目
python engine/scripts/init_project.py my-site --dir ~/sites --template landing --preset tech

# 2. 打开工作台
python engine/scripts/workbench.py ~/sites/my-site --open

# 3. 改完后导出
python engine/scripts/build.py ~/sites/my-site --standalone ~/Desktop/my-site.html
```

完全手搓：`init_project.py my-page --blank`，然后在工作台里从空白开始加区块与元素。

模板：`blank` / `landing` / `portfolio` / `product` / `event` / `form`。
预设：`minimal` / `editorial` / `tech` / `fresh` / `bold` / `premium` / `premium-dark`。

### 方式三：做成 Agent 技能或 MCP 插件

下载对应 zip 解压后，在那个目录里运行安装脚本：

```bash
python install.py --yes                          # 桌面中枢 + MCP 插件
python install.py --yes --write-config mcp.json  # 顺手把 MCP 配置写进客户端
```

装上之后，可以让智能体直接调用 `studio_*` 工具建站，也可以对它说「做一个……的落地页」，再打开工作台微调。导出后页面会直接在智能体的右侧边栏预览面板里打开（其他宿主由智能体用 `present_files` 打开），不用自己找文件。MCP 细节见 [`plugin/README.md`](plugin/README.md)。

## 排版语言

`theme.style` 有两个值，都只是排版规则，不含任何品牌素材：

- `default` —— 中性编辑排版，标题与正文对比明显，适合大多数内容。
- `premium` —— 收窄的字号阶梯（17px 正文 / 1.08–1.47 行高）、44px 最小热区、药丸按钮、半透明导航、纯黑深色。对应预设 `premium` / `premium-dark`。

`premium` 何时启用由智能体判断：只有在用户自己描述了这类风格时才用，用户没提就不主动推荐，也不在对话或文案里提这类词。规则本身写在 [`engine/references/premium-prompt.md`](engine/references/premium-prompt.md)，是给 AI 的提示词，不是给用户的模板——本项目不提供这类固定模板。

## 更新

桌面版与插件版都内置了更新检查，走 GitHub Releases：

```bash
# 桌面版 / 插件版安装目录里
python install.py --check-update          # 只看版本
python install.py --upgrade               # 下载最新包并覆盖安装
```

- 桌面版启动时会后台检查一次，标题栏显示版本号与「检查更新」按钮；发现新版本时按钮变成「有新版本 vX」。
- 点开后是应用内对话框：可以先看更新说明，再点「立即更新」——自动下载**当前平台**的桌面更新包（`webpage-studio-desktop.zip` / `-macos.zip` / `-linux.zip`）、校验版本、覆盖安装并重启应用，窗口会自己刷新到新版本，不需要去 GitHub 手动下载；失败时对话框里会给出原因和发布页入口。
- 检测与下载优先读 GitHub Pages 上的静态 `latest.json` 与更新包镜像（带 sha256 校验），失败自动回退 GitHub API / Release。
- 所有提示（更新、卸载、移除项目、连接 MCP、更改位置、导入）都使用应用内对话框，不调用浏览器 `alert` / `confirm` / `prompt`。
- 标题栏的 MCP 徽标显示连接状态：智能体连上后是「MCP 已连接」，未连接时是「MCP 未连接 · 点此连接」，点开可以一键写入配置或查看连接步骤（`mcp_server.py` 用 `--workspace` 与桌面共用同一个工作区）。
- 卸载入口也在标题栏「卸载」：应用内确认框里可选是否保留项目，并会清理写入智能体的 MCP 配置。
- MCP 插件提供 `studio_check_update` 工具，智能体可以直接问「有没有新版本」。
- 检查结果缓存 6 小时，离线或仓库不存在时只返回错误信息，不会阻塞任何功能。

仓库地址默认写在 `engine/scripts/update_check.py` 的 `DEFAULT_REPO`，也可以用环境变量覆盖：

```bash
export WEBPAGE_STUDIO_REPO="your-name/webpage-studio"
```

**Fork 之后记得改 `DEFAULT_REPO`**，否则更新检查会指向上游。

## 发布一个新版本

1. 改 `engine/VERSION` 与 `plugin/manifest.json` 的 `version`。
2. 更新 `CHANGELOG.md`。
3. 打 tag 并推送：

```bash
git tag v2.3.0 && git push origin v2.3.0
```

GitHub Actions（[`.github/workflows/release.yml`](.github/workflows/release.yml)）会跑一遍模板检查、验证更新检查的离线分支、比对 tag 与版本号，然后构建三个通用 zip 以及 macOS / Linux 桌面包（`webpage-studio-desktop-macos.zip`、`webpage-studio-desktop-linux.zip`）并发布 Release，同时回写 `docs/latest.json` 与更新包镜像；Windows job 会再构建自解压安装包和 `SHA256SUMS.txt` 一并上传。版本号不一致会直接失败，避免「发了新 tag 但包里还是旧版本」。

本地构建：`python tools/build.py`（三个通用 zip）与 `python tools/build_platform.py`（macOS / Linux 桌面包）→ `out/*.zip`

## 目录

```
engine/                 引擎（技能 + 渲染器 + 工作台 UI）
├── SKILL.md            AI 使用说明（技能入口）
├── VERSION
├── scripts/
│   ├── init_project.py 建项目
│   ├── build.py        渲染 / 导出
│   ├── check.py        静态检查
│   ├── workbench.py    本地服务 + 工作台 API
│   ├── update_check.py GitHub Release 更新检查
│   └── studio/
│       ├── schema.py   组件与主题注册表
│       └── render.py   HTML/CSS 渲染器
├── assets/templates/   blank / landing / portfolio / product / event / form
└── references/         字段契约、排版规范、风格提示词、排错
desktop/                桌面中枢（项目管理、工作区设置、导入、预览、MCP 配置、应用内更新与卸载；macOS/Linux 安装逻辑在 install.py / uninstall.py）
├── native/             原生启动器与安装向导源码（C，WebView2 + Win32，仅 Windows）
└── native/bin/         编译产物：WebpageStudio.exe / SetupWizard.exe / WebView2Loader.dll
plugin/                 MCP 插件（stdio，12 个 studio_* 工具）
docs/                   在线介绍页（GitHub Pages）与 README 截图
tools/build.py          打包三个通用 zip
tools/build_platform.py 打包 macOS / Linux 桌面包
```

## 边界

单页面的静态站点，不做登录、支付、数据库、后台；字体只用系统字体，不加载网络字体；表单控件是前端展示，提交需自行接 `action` 或 API。桌面版没有代码签名，Windows / macOS 首次运行都可能被系统提示（Windows「仍要运行」、macOS 右键「打开」）。

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。最小闭环：改 `engine/`，跑 `check.py` 与工作台冒烟测试，更新 CHANGELOG，打 tag。测试期特别欢迎：用自己真实的页面需求试一遍，把卡住的地方记到 [Discussions](https://github.com/dai1168/webpage-studio/discussions)。

## 许可

MIT，见 [LICENSE](LICENSE)。

第三方归属：

- `premium` 排版的数值整理自 MIT 项目 [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)，经本地 `apple-design-pro` 技能取数；按 MIT 许可保留来源说明。
- 仓库不含任何第三方商标、品牌字体文件、商店徽章或产品渲染图。

---

## English

**Webpage Studio — drag a website out, no code required.** Describe a page to an AI agent and let it write the first draft, then adjust everything by clicking and dragging in a local visual workbench. The output is clean, standalone HTML with no platform lock-in. Built entirely on the Python standard library: zero dependencies, works offline.

AI writes the content and theme into a single `site.json`; the renderer turns it into always-valid HTML; the same `site.json` drives the visual workbench. "Generate" and "fine-tune" become two separate, composable steps.

```
site.json  ─render──▶  index.html / about.html / …
     ▲                        │
     └──── visual workbench ──┘   (canvas, forms, theme, pages, export)
```

![Desktop hub: templates, projects and MCP config](docs/assets/images/hub.png)

### Three editions, one engine

| Edition | Best for | Install |
|---|---|---|
| **Desktop app** | Its own window (`WebpageStudio.exe` on Windows; a chromeless Chrome `--app` window on macOS / Linux), multi-project management, one-click workbench, changeable project folder, project import, on-demand preview | Double-click `WebpageStudio-Setup-*.exe` on Windows; `webpage-studio-desktop-macos.zip` on macOS; `webpage-studio-desktop-linux.zip` on Linux; or unzip `webpage-studio-desktop.zip` and run `python install.py --yes` (see below) |
| **Agent Skill** | Let AI draft the page, then refine it in the workbench | Unzip `webpage-studio-skill.zip` into `~/.workbuddy/skills/`, or run `python install.py --yes` after unzipping |
| **MCP plugin** | Bringing site-building into DeepSeek / Claude / Cursor and other MCP clients | Unzip `webpage-studio-deepseek.zip` and run `python install.py --yes [--write-config mcp.json]` |

All three share the same `engine/`; every installer supports `--yes`, so an agent can run it for you. Every package is attached to the [latest Release](https://github.com/dai1168/webpage-studio/releases/latest).

**Ask an agent to install it**: send the repository to your agent and say "install this". It will first ask whether you want the Desktop or Skill edition and list the traits of both (see [`INSTALL.md`](INSTALL.md)), then follow your choice.

### Features

- **15 content sections**: hero, freeform block, trust bar, feature grid, image + text, gallery, stats, steps, pricing, testimonials, team, FAQ, CTA, contact form, plain text
- **11 basic elements**: heading, text, image, button, input, textarea, select, slider, checkbox, divider, spacer — freely composable
- **Multi-page**: create / duplicate / delete / set as home / show in nav; buttons and images can link to a page
- **Custom elements**: define fields, HTML template and CSS in the project's `elements.json` and reuse them across sections
- **Click to locate**: click a section or element on the canvas and the right panel scrolls to and highlights its form
- **Drag on canvas**: drag elements with the left mouse button in edit mode; offsets are saved to `site.json` and kept in the exported HTML
- **Real device shells**: preview inside an iPhone (Dynamic Island, status bar, side buttons, home bar), iPad or MacBook (traffic lights, address bar, notch, aluminium base), auto-scaled to fit
- **Theme system**: 7 presets, 7 individually editable colors, font / radius / content width / spacing; `theme.style` switches the typographic language
- **Export**: single-file HTML (images inlined, double-click to open) or a multi-page zip

### What the desktop app adds

- **Standalone desktop window**: double-clicking launches `WebpageStudio.exe` with its own icon and taskbar entry (hosted on the system WebView2 runtime — no browser tabs or address bar). Closing the window stops the local server it started, and launching it again focuses the existing window. If WebView2 is unavailable it falls back to the default browser.
- **Changeable project folder**: "My projects → Project location" lets you pick another folder; optionally move existing projects there. Launchers, shortcuts and the agent's MCP config are updated together so the desktop app and your agent always share the same workspace — no more "the agent created a project but the desktop app can't see it".
- **Import projects**: pick a project folder containing `site.json` (or a parent folder with several projects); it is copied into the current workspace (names are deduplicated, the original folder is untouched).
- **In-app preview**: click "Preview" on a project to open the built site in a right-hand panel (rebuilt on demand). The automatic sidebar preview lives in the agent window: after building through the MCP plugin, `studio_export` opens the finished page in the agent's right-hand preview panel on hosts that support MCP Apps; the desktop app only keeps its project list fresh.
- **In-app dialogs and one-click updates**: every prompt (update, uninstall, remove project, connect MCP, change location, import) is an in-app dialog. When an update exists, "Update now" downloads, installs and restarts the app by itself.
- **Automatic MCP setup**: setup writes `mcp-config.json` and merges the server into WorkBuddy (always) plus Cursor / Claude Desktop when detected; the MCP badge in the header shows connection status and can write the config with one click.

### Quick start

#### Option 1 — Windows installer (recommended if you prefer not to touch a terminal)

1. Open the [latest Release](https://github.com/dai1168/webpage-studio/releases/latest) and download `WebpageStudio-Setup-*.exe` (~10 MB).
2. Double-click it to open the setup wizard: a welcome page → "Next" → the "Choose install location" page (default `D://WorkBuddy//WebpageStudio`, with a Browse button, required/free disk space and an existing-version note) → "Install" → "Finish" (launch-now is checked by default).
3. The app opens in its own desktop window (`WebpageStudio.exe`); desktop and Start Menu shortcuts are created, and the MCP config is written for detected agents (WorkBuddy: `~/.workbuddy/mcp.json`; Cursor / Claude Desktop if present). Other MCP servers are preserved.

The installer bundles its own Python runtime — nothing else to install. It is not code-signed, so Windows SmartScreen may warn you: click "More info" → "Run anyway"; compare the hash with `SHA256SUMS.txt` attached to the Release.

#### Option 1b — macOS / Linux desktop app (needs system Python 3.8+)

1. Open the [latest Release](https://github.com/dai1168/webpage-studio/releases/latest): download `webpage-studio-desktop-macos.zip` on macOS or `webpage-studio-desktop-linux.zip` on Linux.
2. **macOS**: unzip and double-click `Install Webpage Studio.command` (right-click → Open if Gatekeeper blocks it the first time). It installs to `~/Library/Application Support/WebpageStudio` and creates `~/Applications/Webpage Studio.app` with an icon.
3. **Linux**: unzip and run `./install.sh` in a terminal. It installs to `~/.local/share/webpage-studio` and writes an app-menu entry `webpage-studio.desktop` plus `start.sh`.
4. Both write the MCP config, create the launcher and open the app. A Chrome/Chromium (Edge/Brave on macOS too) is used for a chromeless `--app` window when available, otherwise the default browser opens. In-app updates, uninstall, project location and import work the same way as on Windows.

#### Option 2 — CLI / from source (Python 3.8+, no Node, no npm, no network needed)

```bash
git clone https://github.com/dai1168/webpage-studio.git
cd webpage-studio

python engine/scripts/init_project.py my-site --dir ~/sites --template landing --preset tech
python engine/scripts/workbench.py ~/sites/my-site --open
python engine/scripts/build.py ~/sites/my-site --standalone ~/Desktop/my-site.html
```

Start from a blank page: `init_project.py my-page --blank`.
Templates: `blank` / `landing` / `portfolio` / `product` / `event` / `form`.
Presets: `minimal` / `editorial` / `tech` / `fresh` / `bold` / `premium` / `premium-dark`.

#### Option 3 — Agent Skill or MCP plugin

Unzip the matching package and run its installer:

```bash
python install.py --yes                          # desktop hub + MCP plugin
python install.py --yes --write-config mcp.json  # also merge into a client's MCP config
```

After that, your agent can call the `studio_*` tools directly, or you can just say "build me a landing page for …" and then fine-tune it in the workbench. After exporting, the finished page opens right in the agent's side preview panel (other hosts get it via `present_files`) — no hunting for files. See [`plugin/README.md`](plugin/README.md) for MCP details.

### Updates

Both the desktop app and the plugin check GitHub Releases:

```bash
# inside the desktop or plugin install folder
python install.py --check-update          # print versions only
python install.py --upgrade               # download the latest package and reinstall
```

- The desktop app checks once in the background on launch; the header shows the version and a "Check for updates" button that turns into "New version vX" when one exists.
- Clicking it opens an in-app dialog with the release notes and an "Update now" button that downloads the desktop package **for the current platform** (`webpage-studio-desktop.zip` / `-macos.zip` / `-linux.zip`), verifies the version, installs, restarts the app and reloads the window by itself. On failure it explains why and links to the release page.
- Checks and downloads prefer the static `latest.json` and package mirrors on GitHub Pages (sha256-verified) and fall back to the GitHub API / Release automatically.
- The MCP plugin exposes a `studio_check_update` tool so an agent can check on request.
- Results are cached for 6 hours; offline or missing-repo errors never block any feature.

The repository defaults to `DEFAULT_REPO` in `engine/scripts/update_check.py`; override it with `WEBPAGE_STUDIO_REPO` (remember to change `DEFAULT_REPO` in forks).

### Repository layout

```
engine/                 the skill engine (SKILL.md, renderer, workbench UI, update check)
desktop/                desktop hub (projects, workspace setting, import, preview, MCP setup, in-app update/uninstall; macOS/Linux install logic in install.py / uninstall.py)
├── native/             C sources for the native launcher and setup wizard (WebView2 + Win32, Windows only)
└── native/bin/         built binaries: WebpageStudio.exe / SetupWizard.exe / WebView2Loader.dll
plugin/                 MCP plugin (stdio, 12 studio_* tools)
docs/                   landing page (GitHub Pages) and README screenshots
tools/build.py          builds the three universal zip packages
tools/build_platform.py builds the macOS / Linux desktop packages
```

### Boundaries

Static single-page sites only: no login, payments, database or backend. Typography uses system fonts only (no web fonts). Form controls are visual; wire them to your own `action` or API to submit. The desktop builds are unsigned, so Windows/macOS may warn on first run ("Run anyway" on Windows, right-click → Open on macOS).

### Contributing & License

See [CONTRIBUTING.md](CONTRIBUTING.md) and [`INSTALL.md`](INSTALL.md). Minimal loop: change `engine/`, run `check.py` and a workbench smoke test, update the CHANGELOG, tag a release. During the beta we especially welcome real page requests — tell us where you got stuck in [Discussions](https://github.com/dai1168/webpage-studio/discussions).

MIT — see [LICENSE](LICENSE). The numbers behind the `premium` typography were derived from the MIT project [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill); no third-party trademarks, brand fonts, store badges or product renders are included.
