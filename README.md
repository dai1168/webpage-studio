# Webpage Studio

说一句话得到网页，或者完全手搓一个；改到满意后导出成不依赖任何平台的 HTML。

AI 把需求写成一份 `site.json`，渲染器把它变成结构永远合法的页面；同一份 `site.json` 又驱动一个本地可视化工作台，于是「生成」和「微调」被拆成了两件事。零依赖，只用 Python 标准库，离线可用。

```
site.json  ──render──▶  index.html / about.html / …
     ▲                        │
     └──── visual workbench ──┘   （画布、表单、主题、分页、导出）
```

![桌面版：模板、项目与 MCP 配置](docs/hub.png)

| 手机外壳 | 笔记本外壳 |
|---|---|
| ![iPhone 预览](docs/preview-phone.png) | ![MacBook 预览](docs/preview-laptop.png) |

## 三种形态，一套引擎

| 形态 | 适合 | 安装 |
|---|---|---|
| **Agent 技能** | 让 AI 生成初稿，你再在工作台里改 | 解压到 `~/.workbuddy/skills/` 或 `python install.py --yes` |
| **桌面应用** | 多项目管理、一键开工作台、给已有智能体复制 MCP 配置 | `python install.py --yes` |
| **MCP 插件** | 把建站能力接进 DeepSeek / Claude / Cursor 等 | `python install.py --yes [--write-config mcp.json]` |

三者共用 `engine/`，安装脚本都支持 `--yes`，智能体可以自己执行。

## 能力

- **15 个内容组件**：首屏、自由区块、信任条、功能网格、图文分栏、图集、数据、流程、价格、评价、团队、问答、行动、联系表单、纯文字
- **11 种基础元素**：标题、文字、图片、按钮、输入框、多行输入、下拉框、滑块、勾选框、分割线、间距，可自由组合
- **多页面**：新建 / 复制 / 删除 / 设为首页 / 是否进导航；按钮与图片可绑定「跳到某个分页面」
- **自定义元素**：定义字段、HTML 模板与 CSS，存进项目的 `elements.json`，可跨区块复用
- **点击即定位**：编辑模式点画布上的区块或元素，右侧面板自动滚动并高亮对应表单
- **真实设备外壳**：预览时页面装进 iPhone（灵动岛、状态栏、侧键、Home 条）、iPad、MacBook（红绿灯、地址栏、摄像头凹槽、铝底），超出可用区域自动等比缩放
- **主题系统**：7 套预设、7 个颜色逐项可改、字体 / 圆角 / 内容宽度 / 留白；`theme.style` 还可切换视觉语言
- **导出**：单文件 HTML（图片内联，双击可看）或多页 zip

## 快速开始

需要 Python 3.8+，不需要 Node、不需要 npm、不需要联网。

```bash
git clone https://github.com/webpage-studio/webpage-studio.git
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
预设：`minimal` / `editorial` / `tech` / `fresh` / `bold` / `apple` / `apple-dark`。

## 苹果风：是提示词，不是模板

这个项目**不提供** Apple 模板。苹果风靠的是字号阶梯、44pt 热区、留白密度和克制文案，套一个固定模板只会得到「蓝白网页」。

正确做法是让 AI 读 [`engine/references/apple-prompt.md`](engine/references/apple-prompt.md)，把它当提示词现场生成：

```
用户：做一个苹果风的笔记本产品页
AI  ：按 apple-prompt.md 写 site.json，theme.style = "apple"
```

`theme.style: apple` 会接管 HIG 的排版规则（17px 正文、胶囊按钮、半透明导航、纯黑深色模式等），数值依据见 [`engine/references/apple-design.md`](engine/references/apple-design.md)，上游是 MIT 项目 [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)。

## 更新

桌面版与插件版都内置了更新检查，走 GitHub Releases：

```bash
# 桌面版 / 插件版安装目录里
python install.py --check-update          # 只看版本
python install.py --upgrade               # 下载最新包并覆盖安装
```

- 桌面版启动时会后台检查一次，标题栏显示版本号与「检查更新」按钮；有新版本会给出发布页链接。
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

GitHub Actions（[`.github/workflows/release.yml`](.github/workflows/release.yml)）会跑一遍模板检查、验证更新检查的离线分支、比对 tag 与版本号，然后构建三个 zip 并发布 Release。版本号不一致会直接失败，避免「发了新 tag 但包里还是旧版本」。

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
└── references/         字段契约、设计规范、苹果风提示词、排错
desktop/                桌面中枢（项目管理 + MCP 配置 + 更新提示）
plugin/                 MCP 插件（stdio，11 个 studio_* 工具）
tools/build.py          打包三个 zip
```

## 边界

单页面的静态站点，不做登录、支付、数据库、后台；字体只用系统字体，不加载网络字体；表单控件是前端展示，提交需自行接 `action` 或 API。桌面版没有代码签名，首次运行可能被系统提示。

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。最小闭环：改 `engine/`，跑 `check.py` 与工作台冒烟测试，更新 CHANGELOG，打 tag。

## 许可

MIT，见 [LICENSE](LICENSE)。

第三方归属：

- Apple 设计规范数值整理自 MIT 项目 [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)，经 `apple-design-pro` 技能取数。
- 不含 Apple 商标、SF Pro 字体文件、App Store 徽章或产品渲染图。
