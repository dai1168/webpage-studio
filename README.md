# Webpage Studio

**不写代码，把网页拖出来。** 也可以对 AI 说一句需求，让它先把页面搭好，你再点一点、拖一拖。导出是一份干净的独立 HTML，不依赖任何平台。

[在线介绍页](https://dai1168.github.io/webpage-studio/) · [下载 Windows 版](https://github.com/dai1168/webpage-studio/releases/latest) · [58 秒短片](https://dai1168.github.io/webpage-studio/#sec-film) · [反馈与讨论](https://github.com/dai1168/webpage-studio/discussions)

![拖区块，页面自己长出来](docs/media/demo.gif)

> 项目还在早期测试阶段（2.2.x）：核心流程已经跑通，功能仍在快速打磨，偶尔会有小毛病。遇到问题或有想要的功能，欢迎到 [Discussions](https://github.com/dai1168/webpage-studio/discussions) 说一声；明确的 bug 或安装失败请直接开 [Issue](https://github.com/dai1168/webpage-studio/issues)。上面的 GIF 是 58 秒概念短片的一段，完整版在[介绍页](https://dai1168.github.io/webpage-studio/#sec-film)。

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
| **桌面应用** | 多项目管理、一键开工作台、给已有智能体复制 MCP 配置 | Windows 双击 `WebpageStudio-Setup-*.exe`（见下方），或解压 `webpage-studio-desktop.zip` 后运行 `python install.py --yes` |
| **Agent 技能** | 让 AI 生成初稿，你再在工作台里改 | 解压 `webpage-studio-skill.zip` 到 `~/.workbuddy/skills/`，或解压后 `python install.py --yes` |
| **MCP 插件** | 把建站能力接进 DeepSeek / Claude / Cursor 等 | 解压 `webpage-studio-deepseek.zip` 后 `python install.py --yes [--write-config mcp.json]` |

三者共用 `engine/`，安装脚本都支持 `--yes`，智能体可以自己执行。三个 zip 都在 [Release](https://github.com/dai1168/webpage-studio/releases/latest) 附件里。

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

## 快速开始

### 方式一：Windows 双击安装（推荐给不想碰命令行的你）

1. 打开[最新 Release](https://github.com/dai1168/webpage-studio/releases/latest)，下载 `WebpageStudio-Setup-*.exe`（约 9 MB）。
2. 双击运行，选择安装目录；直接取消则使用默认位置。
3. 装完会自动打开工作台主界面，桌面和开始菜单也会有快捷方式；同时为检测到的智能体自动写入 MCP 配置（WorkBuddy 写入 `~/.workbuddy/mcp.json`，检测到 Cursor / Claude Desktop 时一并写入，已有的其他 MCP 服务会保留）。

安装包自带运行环境，不需要另外装 Python。它没有代码签名，Windows 可能弹出「已保护你的电脑」：点「更多信息」→「仍要运行」即可；哈希可以在 Release 附件 `SHA256SUMS.txt` 里核对。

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

装上之后，可以让智能体直接调用 `studio_*` 工具建站，也可以对它说「做一个……的落地页」，再打开工作台微调。MCP 细节见 [`plugin/README.md`](plugin/README.md)。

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
- 点开后是应用内对话框：可以先看更新说明，再点「立即更新」——自动下载桌面更新包、校验版本、覆盖安装并重启应用，窗口会自己刷新到新版本，不需要去 GitHub 手动下载；失败时对话框里会给出原因和发布页入口。
- 所有提示（更新、卸载、移除项目、连接 MCP）都使用应用内对话框，不调用浏览器 `alert` / `confirm` / `prompt`。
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
git tag v2.2.0 && git push origin v2.2.0
```

GitHub Actions（[`.github/workflows/release.yml`](.github/workflows/release.yml)）会跑一遍模板检查、验证更新检查的离线分支、比对 tag 与版本号，然后构建三个 zip 并发布 Release；Windows job 会再构建自解压安装包和 `SHA256SUMS.txt` 一并上传。版本号不一致会直接失败，避免「发了新 tag 但包里还是旧版本」。

本地构建：`python tools/build.py` → `out/*.zip`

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
desktop/                桌面中枢（项目管理、MCP 自动配置与状态、应用内更新与卸载）
plugin/                 MCP 插件（stdio，12 个 studio_* 工具）
docs/                   在线介绍页（GitHub Pages）与 README 截图
tools/build.py          打包三个 zip
```

## 边界

单页面的静态站点，不做登录、支付、数据库、后台；字体只用系统字体，不加载网络字体；表单控件是前端展示，提交需自行接 `action` 或 API。桌面版没有代码签名，首次运行可能被系统提示。

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。最小闭环：改 `engine/`，跑 `check.py` 与工作台冒烟测试，更新 CHANGELOG，打 tag。测试期特别欢迎：用自己真实的页面需求试一遍，把卡住的地方记到 [Discussions](https://github.com/dai1168/webpage-studio/discussions)。

## 许可

MIT，见 [LICENSE](LICENSE)。

第三方归属：

- `premium` 排版的数值整理自 MIT 项目 [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)，经本地 `apple-design-pro` 技能取数；按 MIT 许可保留来源说明。
- 仓库不含任何第三方商标、品牌字体文件、商店徽章或产品渲染图。
