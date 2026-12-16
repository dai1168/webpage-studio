# Webpage Studio

**说一句话，得到一个网页；或者从空白开始，自己搭一个。**

一个开源的 WorkBuddy 技能：AI 可以把需求写成 `site.json` 并生成网站，也可以完全不用 AI——打开空白工作台，自己拖文字、图片、按钮、输入框、滑块、下拉框搭出来。编辑与预览在同一界面切换，随时按任意宽高检查，导出单文件 HTML。零依赖、离线可用、不锁定平台。

<p>
  <img alt="workbench" src="https://img.shields.io/badge/UI-可视化工作台-5b6cff">
  <img alt="python" src="https://img.shields.io/badge/Python-3.8%2B-1f7a4d">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-111111">
  <img alt="deps" src="https://img.shields.io/badge/dependencies-0-orange">
</p>

---

## 它解决什么问题

大多数 AI 建站工具停在「生成一个大概能看的页面」。想改一行字，得重新描述一遍；想换个颜色，得再生成一版。想完全自己动手的人，又往往被拖拽建站器锁死。

Webpage Studio 把「生成」和「微调」拆开，也允许完全跳过生成：

- **AI 负责结构和初稿**：按需求选择区块、写文案、定主题，几秒内构建出完整页面。
- **用户负责最后一公里**：在浏览器工作台里直接改，改哪看哪，默认自动保存，也可以关掉自动保存手动按 Ctrl+S 保存。
- **交付物是干净的 HTML**：没有运行时、没有平台依赖，导出即可部署。

## 特性

- **多页面**：新建/复制/删除/设为首页/显示在导航；按钮与图片可绑定跳转分页面。
- **自定义元素**：在工作台里定义字段、HTML 模板和 CSS，也可由 AI 直接写 `elements.json`；可跨区块复用。
- **可拖拽布局**：左右控制栏宽度可拖动，自动记忆。
- **15 个内容组件**：首屏、自由区块、信任条、功能网格、图文分栏、图集、数据、流程、价格、评价、团队、问答、行动、联系表单、纯文字。
- **11 种基础元素**：标题、文字、图片、按钮、输入框、多行输入、下拉框、滑块、勾选框、分割线、间距，可在自由区块里任意组合。
- **完全手动模式**：空白模板 + 工作台，不用 AI 写一个字也能从零搭出页面。
- **5 套主题预设**：极简、纸感编辑、深色科技、清爽自然、高对比。配色、字体、圆角、宽度、留白都可单独调，也可以逐个颜色自定义。
- **所见即所得**：编辑模式单击区块或元素，右侧自动跳到对应表单；双击文字就地修改。
- **编辑 / 预览同屏切换**：主界面点「预览」，面板收起、页面可真实交互，不跳新标签页。
- **真实设备外壳**：预览时页面装进 iPhone（灵动岛、状态栏、侧键、Home 条）、iPad（镜头、状态栏）或 MacBook（红绿灯、地址栏、摄像头凹槽、铝底），自动等比缩放贴合画布。
- **Premium 排版**：`theme.style: premium` 套用收窄的字号阶梯、44px 热区、药丸按钮、半透明导航与纯黑深色模式；数值来源与边界见 `references/premium-design.md`。仅在用户自己要求这类风格时启用。
- **自定义画布尺寸**：预览时可直接输入宽高（320–2400 × 320–3000）、选设备预设、点「适应窗口」，右下角还能拖拽。
- **结构编辑**：添加、复制、隐藏、删除、拖拽排序；带操作名称的历史列表，可撤销 / 重做，也可直接点任意一步回到当时的状态。
- **图片**：上传到项目 `assets/images/`，或填任意图片 URL。
- **单文件导出**：本地图片自动转 base64，双击就能打开，也能直接发给别人。
- **零依赖**：只用 Python 标准库，不装 npm、不连 CDN、不联网也能跑。

## 三个版本

| 版本 | 用途 | 安装 |
|---|---|---|
| **桌面应用** | 本地项目中枢：多项目管理、三套风格模板、一键打开工作台、复制 MCP 配置连接已有智能体 | `python install.py --yes` |
| **智能体技能** | 本次目录，AI 生成初稿或手动搭建 | `python install.py --yes` 或解压到 `~/.workbuddy/skills/` |
| **DeepSeek / MCP 插件** | 把 `studio_*` 工具接进 DeepSeek 等支持 MCP 的智能体 | `python install.py --yes [--write-config mcp.json]` |

三个版本共享同一套引擎，安装脚本都支持 `--yes`，智能体可以自己执行。桌面版自带 3 套风格不同的模板（深色科技 / 纸感编辑 / 清爽活动）。

## 安装

把整个 `webpage-studio/` 目录放进 WorkBuddy 的技能目录：

```
~/.workbuddy/skills/webpage-studio/
```

Windows 是 `C:\Users\<你>\.workbuddy\skills\webpage-studio\`。

放好后新开一个会话，直接说「帮我做一个 XX 的网页」即可。技能会自己出现，不需要额外配置。

## 快速开始（不用 AI 也能跑）

```bash
# 1. 建一个项目（也可以用 --blank 从空白开始）
python3 scripts/init_project.py my-site --dir ~/sites --template landing --preset tech --title "我的产品"
python3 scripts/init_project.py my-page --dir ~/sites --blank

# 2. 打开工作台
python3 scripts/workbench.py ~/sites/my-site --open
```

浏览器会打开 `http://127.0.0.1:5173/`。左侧选区块，中间看页面，右侧改内容。

```bash
# 3. 导出可分发单文件
python3 scripts/build.py ~/sites/my-site --standalone ~/sites/my-site/site-standalone.html
```

## 工作台怎么用

| 想做什么 | 怎么做 |
|---|---|
| 改文字 | 双击画布上的文字，或右侧「内容」面板 |
| 加文字/图片/按钮/输入框 | 选中「自由区块」，右侧「添加元素」；或添加区块时直接选基础元素 |
| 换元素类型 | 元素卡片顶部的类型下拉（例如标题改成下拉框） |
| 看真实效果 | 顶栏「预览」——同屏切换，链接、表单、滑块都能操作 |
| 检查不同屏幕 | 预览时输入宽高、点设备预设，或「适应窗口」；右下角可拖拽 |
| 换整体风格 | 右侧「主题」→ 点一个预设（含 `Premium · 白场留白` / `Premium · 深夜模式`） |
| 换排版语言 | 「主题 → 视觉语言」选 Premium，或建项目时 `--preset premium` |
| 改某个颜色 | 主题 → 配色，取色器或直接填 hex |
| 调整顺序 | 左栏拖拽条目，或用 ↑ ↓ |
| 加一个区块 | 左栏「＋ 添加区块」 |
| 换图片 | 内容面板里的「上传图片」 |
| 看手机效果 | 顶栏「手机」 |
| 撤销 / 重做 | Ctrl/Cmd + Z、Ctrl+Shift+Z（或 Ctrl+Y），或顶栏 ↶ ↷ |
| 回到某一步 | 顶栏「历史」打开操作历史列表，点任意一步即可回到当时的状态；它之后的步骤保留为「可重做」 |
| 自动保存开关 | 顶栏「自动保存」开关（默认开启，按用户记住）。关闭后改动只留在工作台，不写盘 |
| 手动保存 | 顶栏「保存」或 Ctrl/Cmd + S；保存按钮上的蓝点表示有未保存的修改 |
| 拿走页面 | 顶栏「导出 HTML」（导出前会先保存一次） |

默认开启「自动保存」：改动约 0.5 秒后写进 `site.json` 并重建 `index.html`。关掉「自动保存」后，改动只存在于工作台的内存预览里（结构变化会在画布上实时重建，但 `site.json` 和页面文件保持原样），直到点「保存」/ 按 Ctrl+S 才写入；关闭或离开前有未保存修改时会提醒。

## 项目结构

```
my-site/
├── site.json           ← 唯一事实来源，可纳入 git
├── index.html          ← 构建产物，不要手改
└── assets/images/      ← 上传的图片
```

`dist/` 由 `build.py --export` 生成，可直接丢到任意静态托管。

## 技能内部结构

```
webpage-studio/
├── SKILL.md                      # 给 AI 的工作流与底线
├── scripts/
│   ├── init_project.py           # 从模板建项目
│   ├── build.py                  # site.json → HTML / 导出
│   ├── check.py                  # 锚点、对比度、图片、文案检查
│   ├── workbench.py              # 本地服务 + 保存/上传/导出 API
│   └── studio/
│       ├── schema.py             # 组件与主题注册表（单一事实来源）
│       └── render.py             # HTML / CSS 渲染器
├── assets/
│   ├── templates/                # apple / blank / landing / portfolio / product / event / form
│   └── workbench/                # 工作台 UI（原生 JS，无框架）
└── references/
    ├── editing-contract.md       # 字段契约
    ├── design.md                 # 版式、文案、配色规则
    └── troubleshooting.md        # 排障
```

想加一个组件：在 `scripts/studio/schema.py` 注册字段与默认值，在 `render.py` 写对应渲染函数，注册到 `RENDERERS` 与 `ANCHORS`。工作台会自动出现表单，无需改前端。

## 设计原则

- **可编辑性优先**：页面由结构化数据渲染，所以每个字段都能被面板编辑；不鼓励塞自定义 HTML。
- **本地优先**：服务只监听 127.0.0.1，不上传任何数据。
- **可带走**：`site.json` 是纯 JSON，`index.html` 是自包含 HTML，没有锁定。
- **克制的默认值**：默认版式、间距、对比度经过校准，先出「不难看」的稿，再谈风格。

## 已知边界

- 单页站点；多页需要建多个项目并手工互链。
- 不做登录、支付、数据库；这些交给真正的应用框架。
- 表单默认不提交到后端，需要填 `action`（Formspree 等）或自行接 API。
- 字体只用系统字体，不加载网络字体。
- 表单元素用于原型与收集信息的前端展示，提交需要自行配置 `action` 或接 API。

## License

MIT. 见 [LICENSE](./LICENSE)。
