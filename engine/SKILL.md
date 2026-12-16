---
name: webpage-studio
description: 用自然语言搭建网页，或在可视化工作台里完全手动搭建；AI 把需求写成 site.json 并生成可本地预览的站点，用户点选区段、双击改字、添加文字/图片/按钮/输入框/滑块/下拉框、绑定跳转分页面、自定义元素模板、换配色、上传图片、增删排序区块，可创建多个分页面，在主界面切换预览模式并按任意宽高检查，预览时页面装进真实的手机/平板/电脑外壳，左右控制栏宽度可拖，所有改动自动保存并导出 HTML / 多页压缩包；另有收窄字号阶梯的克制排版（theme.style=premium），由 AI 按提示词现场生成，不提供现成模板，仅在用户自己要求时启用。适用于落地页、个人主页、作品集、产品发布页、活动页、报名表单、企业官网初稿和站点改版；不适用于需要登录、数据库、支付等真实后端的 Web 应用、微信小程序或纯视觉稿。
agent_created: true
---

# Webpage Studio

把一句需求变成一个有设计感的网页，然后让用户在可视化工作台里自己改，而不是反复描述给 AI。

**原理**：AI 只写 `site.json`（内容 + 主题），`build.py` 用固定组件库渲染成一份自包含的 HTML。工作台读取同一份 `site.json` 与 schema 自动生成属性面板，改完回写并重建。因此页面永远结构正确、可预览、可导出，用户也能改到每一条文案。

**两种用法**：AI 按需求生成初稿再由用户微调；或者完全不写内容，打开空白工作台由用户自己拖元素搭建。两条路共用同一套工作台与导出管线。

**默认交付三样**：可运行的本地站点、能继续编辑的 `site.json`、一份可分发 HTML（多页为 zip）。

**三个发行版**：桌面应用（项目中枢 + MCP）、Agent 技能（本目录）、DeepSeek/MCP 插件。三者共用同一引擎，安装脚本都支持 `--yes` 非交互执行。

**安装前先问用户（必做）**：当用户让你「安装这个项目 / 装一下 webpage-studio」而它还没装时，**先问清楚要桌面版还是 Skill 版**，并把两个版本的特点各用一句话列出来，不要替用户默认选择；用户已经明确指定过版本才跳过这一问。完整步骤与验证方法见仓库根目录的 `INSTALL.md`。

| 选择 | 特点 | 怎么装 |
|---|---|---|
| **桌面版** | 自带运行环境，Windows 双击安装包即用；有独立窗口、模板与项目管理，装完自动写好 MCP 配置，应用内可一键更新和卸载；不需要 Python | 下载 `WebpageStudio-Setup-*.exe`，或解压 `webpage-studio-desktop.zip` 后 `python install.py --yes` |
| **Skill 版** | 一个文件夹就是技能，放进技能目录即用，不占空间、不动系统；需要本机有 Python 3.8+；无独立窗口，通过智能体 + 浏览器工作台使用 | 解压 `webpage-studio-skill.zip` 到 `~/.workbuddy/skills/`，或解压后 `python install.py --yes` |

---

## 适用范围

| 用户想要 | 用这个 Skill？ |
|---|---|
| 落地页、产品页、活动页、个人主页、作品集、企业官网初稿 | ✅ |
| 已经有一版页面，要换配色 / 改文案 / 调结构 | ✅ |
| 用户不想让 AI 写内容，要自己手动搭一个页面 | ✅ 空白模板 + 工作台 |
| 要加输入框、下拉框、滑块、勾选框等表单控件 | ✅ 自由区块的元素库 |
| 要一个能发给别人看的单文件 HTML，或部署到静态托管 | ✅ |
| 需要登录、支付、数据库、后台的 Web 应用 | ❌ 说明边界，推荐应用脚手架方案 |
| 微信小程序、后台管理系统、复杂交互原型 | ❌ |
| 只要视觉稿或 Figma 文件 | ❌ |

**多页是一等公民**：`site.json` 的 `pages[]` 存多个页面，首页固定 `index.html`，其余 `<id>.html`。用户要分页面时直接加页，不要另建项目。

**视觉语言可切换**：`theme.style` 取 `default` 或 `premium`（旧值 `apple` 自动映射，不要写旧值）。

**克制排版没有模板，且不主动提**：只有当用户**自己**说出「高级感 / 质感 / 精致 / 有档次 / 不要廉价感 / 苹果风 / Apple 风格 / 按 HIG 做」这类要求时，才读 `references/premium-prompt.md`，把它当作提示词直接写 `site.json`（`style: premium` + 系统灰 + 大留白）。用户没提，就不要套这套排版，**也不要在对话、页面文案、README 或方案建议里主动出现这些词**——他不提，你就当它不存在。理由：这类风格靠字号阶梯、热区、留白与克制文案，套固定模板只会得到蓝白网页。

**工作台是默认入口**：页面首次构建完成后主动启动工作台并把地址给用户，不要等用户开口要。「做一个网页」不等于「已经验收」，用户在工作台里看过、改过才算。

**做完就在侧边栏打开预览**：每完成一次生成或修改并导出（`build.py --export` / MCP `studio_export`），**立刻在智能体对话的右侧边栏打开预览**：MCP `studio_export` 在支持 MCP Apps 的宿主（WorkBuddy）里会自动把预览面板开到右侧，此时不要再重复调用 `present_files`；其他宿主（Claude Desktop、Cursor 等）则调用 `present_files` 打开 `dist/index.html`（或单文件 HTML），不要只丢一个路径让用户自己去找。桌面应用窗口不负责自动预览。

---

## 工作流

```
0 环境检查（一次）
1 需求确认 ───── 用途、受众、语言、区块、风格、素材 → 缺关键项才追问
2 建项目 ─────── init_project.py 选模板与预设（手动模式用 --blank）
3 写 site.json ─ 只写内容与主题，用已注册组件，写真实文案
4 构建与自查 ─── build.py + check.py，修掉 FAIL 与明显 WARN
5 打开工作台 ─── workbench.py --open，把地址交给用户 🛑 等用户自己看/改
6 迭代 ───────── 先重读 site.json，再做最小改动，不覆盖用户的编辑
7 交付 ───────── 导出单文件 HTML，按需发布
```

工作目录：在用户当前目录下建 `<slug>/`，包含 `site.json`、`index.html`、`assets/images/`；导出时生成 `dist/` 或单独的 `*-standalone.html`。

### 第 0 步：环境

只需要 Python 3.8+，无第三方依赖。Windows 用 `python`，macOS/Linux 通常用 `python3`。

```bash
python3 --version
```

不要安装 npm 包、不要引入 CDN、不要要求 Node。工作台与构建脚本都只用标准库。

### 第 1 步：需求确认

一次问清缺的信息，已经说过的不重复问。必须明确：

| 必填 | 说明 |
|---|---|
| 页面用途 | 卖产品、介绍自己、活动报名、公司官网……决定区块组合 |
| 受众与语言 | 中文 / 英文 / 双语；决定文案语气与断行 |
| 核心内容 | 产品名、真实卖点、价格、时间地点、联系方式等，不能编造 |
| 风格倾向 | 极简 / 编辑感 / 深色科技 / 清爽 / 高对比；未给就按用途选预设 |

素材（Logo、产品图、团队照片）可选。没有图时用内置占位块或 CSS 视觉，不要拿图库假图冒充真实产品。

信息足够就直接做第一版，不要为了流程而停；只有「用途不明」或「核心事实缺失」才停下来问。第一版完成后把「我假设了什么」写清楚，用户在工作台里纠正比填问卷快。

### 分页面

`site.json` 现在是 `pages: [{id, name, file, inNav, sections}]`，首页固定 `index.html`。工作台左上方可新建/复制/删除/设为首页/显示在导航；元素或区块的按钮可绑定「跳到某个分页面」。多页导出为 zip。

### 第 2 步：建项目

**手动模式**：用户明确说「我自己做」「不要 AI 写内容」「给我个空白编辑器」时，直接：

```bash
python3 <skill>/scripts/init_project.py <slug> --blank
python3 <skill>/scripts/workbench.py <slug> --open
```

然后交接工作台地址，不要替用户填文案、不要反复提供建议。用户需要时再帮忙。

**AI 生成初稿**：

```bash
python3 <skill>/scripts/init_project.py <slug> --dir <工作目录> \
  --template landing --preset tech --title "产品名"
```

模板：`blank`（空白，手动搭建）、`landing`（SaaS/产品落地页）、`portfolio`（个人作品集）、`product`（实体产品发布）、`event`（活动/大会）、`form`（报名/收集表）。
预设：`minimal`、`editorial`、`tech`、`fresh`、`bold`、`premium`、`premium-dark`。模板和预设都可换，`--force` 覆盖已有目录。

要这种克制排版时**不要选模板**，改成：

```bash
python3 <skill>/scripts/init_project.py <slug> --template landing --preset premium
```

再把 `theme.style` 设为 `"premium"`（`--preset premium` 已经带上），并按 `references/premium-prompt.md` 改写内容。
漏了 `style` 这个键，就只是颜色像、排版不像。

> 这一条只在该用户**自己**要求这种克制排版时才用；他没提就别用，也别向他解释这套词。

### 第 3 步：写 site.json

这是唯一需要创作的文件。完整字段见 `references/editing-contract.md`，这里只记原则：

- **只用已注册组件**：`hero` `logos` `features` `imageText` `gallery` `stats` `steps` `pricing` `testimonials` `team` `faq` `text` `cta` `contact`。不要塞自定义 HTML，工作台将无法编辑它。
- **首页 7–11 个区块**：首屏 → 信任/能力 → 细节 → 证明 → 价格或行动 → 问答 → 收尾。顺序服从叙事，不必全用；需要精细排版时用一个 `blocks` 区块承载。
- **`blocks` 是通用容器**：`items` 里放元素（标题、文字、图片、按钮、输入框、多行输入、下拉框、滑块、勾选框、分割线、间距），`layout` 选 `stack` / `row` / `grid-2` / `grid-3`。
- **写完整文案**：标题、正文、按钮都写成最终版本，不留 lorem ipsum、不留「这里写介绍」。
- **锚点要对得上**：`#features` `#pricing` `#faq` `#contact` `#work` 等链接必须指向实际存在的区块，`check.py` 会报。
- **主题从预设出发**：先 `deep(PRESETS[preset].theme)` 再改 1–2 个值，不要从零配七个颜色。
- **图片**：用户给了图就拷进 `assets/images/` 并写相对路径；没有就留空，让页面显示占位块，等用户在工作台上传。
- **不要写 index.html**：它是构建产物，下次保存就被覆盖。

### 第 4 步：构建与自查

```bash
python3 <skill>/scripts/build.py <slug>
python3 <skill>/scripts/check.py <slug>
```

`check.py` 的 FAIL 必须清零（缺标题、重复 id、未知组件、非法颜色）。WARN 逐条判断：锚点、缺图、对比度、文案过长通常要修。

再用无头浏览器或直接看渲染结果检查一次：首屏是否在 900px 高度内说完重点、中文标题有没有断在奇怪的位置、卡片是否等高。

### 第 5 步：打开工作台（等用户）

```bash
python3 <skill>/scripts/workbench.py <slug> --open
```

服务只监听 `127.0.0.1`，端口从 5173 起自动避让。常驻运行，不要把进程结束掉；用后台方式启动并保留输出，把打印出的地址原样给用户。

告诉用户怎么用，三句话即可：

1. 左侧点区块，右侧改内容；双击画布上的文字可以直接改。
2. 「主题」标签里换预设、配色、字体、圆角与留白。
3. 右上角「导出 HTML」得到单文件；默认自动保存，关掉「自动保存」后要点「保存」（Ctrl+S）才写盘；「历史」里能看到每一步操作并直接点回任意一步。

### 第 6 步：迭代

用户可能在工作台里改过，也可能在对话里提新要求。规则：

- **先读后写**：任何修改前重新读 `site.json`，以磁盘上的版本为准，不要用记忆里的旧内容覆盖。
- **最小改动**：只动相关区块的 `props`，不重排整个文件、不重置主题。
- **结构性改动**（加页、换叙事顺序、重做首屏）才重写多个区块，并说明改了什么。
- **工作台已在运行**就不要重复启动；用户刷新页面即可看到新版本。若端口变了，给新地址。
- 用户说「不好看」但没方向时，给两个具体选择（例如「换成 editorial 纸感 + 衬线标题」或「bold 高对比 + 更大字号」），不要盲改。

### 第 7 步：交付

```bash
python3 <skill>/scripts/build.py <slug> --standalone <slug>/<name>-standalone.html
```

单文件 HTML 会把本地图片转成 base64，双击即可打开，也可以直接发给别人或上传到任意静态托管。

**交付即预览**：导出完成后立刻在智能体侧边栏打开预览（WorkBuddy 里 MCP `studio_export` 已自动打开面板；其他宿主用 `present_files` 打开 `dist/index.html` 或单文件 HTML），再补上说明：项目路径、`site.json` 可继续编辑、如何重新打开工作台、图片与素材来源。需要公开链接时，加载 `sites` 技能把项目目录发布；不要自己起公网服务。

---

## 工作台能力（向用户解释时用）

| 区域 | 能做什么 |
|---|---|
| 左栏 | 区块列表、拖拽排序、显示/隐藏、复制、删除、添加区块（含 11 种基础元素快捷入口） |
| 画布 · 编辑模式 | 单击选中区块或元素，右侧自动跳到对应信息；双击文字就地编辑；桌面/平板/手机预设 |
| 画布 · 预览模式 | 在主界面点「预览」即可切换，不跳新标签页；两侧面板收起，链接与表单可真实交互 |
| 画布 · 设备外壳 | 预览时页面装进真实外壳：≤480px 是 iPhone（灵动岛、状态栏、侧键、Home 条），≤1120px 是 iPad（镜头、状态栏），更宽是 MacBook（红绿灯、地址栏、摄像头凹槽、铝底）；超出可用区域自动等比缩放并显示缩放比例 |
| 画布 · 尺寸 | 预览时顶部可选 iPhone / iPhone SE / iPad / MacBook / 桌面 / 宽屏，改任意宽高（320–2400 × 320–3000）、点「适应窗口」、右下角拖拽 |
| 元素 | 自由区块内可加：标题、文字、图片、按钮、输入框、多行输入、下拉框、滑块、勾选框、分割线、间距 |
| 右栏 · 内容 | 按组件 schema 生成的表单：文字、段落、列表增删排序、图片上传、开关、下拉 |
| 右栏 · 主题 | 视觉语言（标准 / Apple）、7 套预设、7 个颜色、标题/正文字体、圆角、内容宽度、区块留白 |
| 顶栏 | 撤销/重做、预览新窗口、导出单文件 HTML、保存状态与提示 |

---

## 底线

1. **不编事实**：产品名、价格、时间、人名、数据只能来自用户或可核实来源；占位内容要明确标出来。
2. **不碰构建产物**：只改 `site.json`；`index.html` 由脚本生成。
3. **不破坏可编辑性**：不写自定义 HTML、不用未注册组件、不把整段内容塞进一张图片。
4. **不覆盖用户编辑**：写文件前重读磁盘版本；用户正在工作台里改时，先说明再动。
5. **移动端可用**：390px 宽不横向溢出，标题不超两行半，按钮可点。
6. **可读性**：正文对比度 ≥ 4.5:1，正文不小于 16px，标题断行不出现单字成行。
7. **本地优先**：不引入外部 CDN、字体、统计脚本；离线也能打开。
8. **预览必须可用**：表单控件在预览模式能真实操作，编辑模式只负责选中与改内容，两者不混。
9. **克制排版要用 `style: premium`**：只抄配色会得到「蓝白网页」；按 `references/premium-prompt.md` 执行，字少、留白多、单一强调色。它属于「按需生成」，不提供模板，不在模板列表里展示，也**不在任何用户可见的地方主动提起**。

---

## 工具速查（`S=<skill>/scripts`）

| 目的 | 命令 |
|---|---|
| 建项目 | `python3 $S/init_project.py <slug> --dir <dir> --template landing --preset tech` |
| 空白手动项目 | `python3 $S/init_project.py <slug> --blank` |
| 桌面版（项目中枢） | `python3 desktop/hub.py --open`（需先用发行包安装） |
| MCP 插件 | `python3 mcp_server.py`（stdio） |
| 安装本技能 | `python3 install.py --yes` |
| 构建 | `python3 $S/build.py <slug>` |
| 检查 | `python3 $S/check.py <slug>` |
| 打开工作台 | `python3 $S/workbench.py <slug> --open` |
| 指定端口 / 不自动开浏览器 | `--port 5173` / `--no-open` |
| 导出可分发单文件 | `python3 $S/build.py <slug> --standalone out.html` |
| 导出目录版 | `python3 $S/build.py <slug> --export` → `<slug>/dist/` |

## 参考文件（按需读）

| 文件 | 什么时候读 |
|---|---|
| `references/editing-contract.md` | 第 3 步写 site.json：组件字段、主题结构、路径约定、合法值 |
| `references/premium-prompt.md` | **仅当用户自己要求**克制排版时读：可直接执行的设计提示词、site.json 必填键、内容硬规则、何时不该用 |
| `references/premium-design.md` | 数值依据与实现边界：字号阶梯、44px 热区、颜色、圆角材质 |
| `references/design.md` | 第 1、3 步：按用途选区块、文案写法、排版与配色规则、常见俗套 |
| `references/troubleshooting.md` | 构建失败、端口占用、画布空白、保存无效、图片不显示 |

## 目录

```
webpage-studio/
├── SKILL.md
├── scripts/
│   ├── init_project.py      建项目（--blank 空白页）
│   ├── build.py             渲染 / 导出
│   ├── check.py             静态检查
│   ├── workbench.py         本地服务 + 工作台 API
│   └── studio/
│       ├── schema.py        组件与主题注册表
│       └── render.py        HTML/CSS 渲染器
├── assets/
│   ├── templates/           blank / landing / portfolio / product / event / form
│   └── workbench/           工作台 UI（HTML/CSS/JS）
└── references/
```
