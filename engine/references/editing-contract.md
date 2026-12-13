# site.json 契约

`site.json` 是唯一事实来源。工作台的属性面板、预览和导出都由它生成。字段结构固定，`props` 里不要出现组件未声明的键——它们不会显示在工作台里。

## 顶层结构

```json
{
  "meta":    { "title": "", "description": "", "lang": "zh-CN" },
  "theme":   { "mode": "light", "palette": {...}, "fonts": {...}, "radius": 14, "maxWidth": 1120, "density": "comfortable" },
  "nav":     { "brand": "", "links": [{ "label": "", "href": "#features" }], "cta": { "label": "", "href": "#pricing" } },
  "pages": [
    { "id": "home", "name": "首页", "file": "index.html", "inNav": false,
      "sections": [ { "id": "hero-1", "type": "hero", "hidden": false, "props": { ... } } ] },
    { "id": "about", "name": "关于", "file": "about.html", "inNav": true, "sections": [ ... ] }
  ],
  "footer":  { "brand": "", "tagline": "", "links": [{ "label": "", "href": "" }], "copyright": "" }
}
```

约束：`pages[0]` 始终输出 `index.html`，其余按 `file` 输出；`sections[].id` 全站唯一；`type` 必须是注册组件或自定义元素；`hidden: true` 只在预览与导出中隐藏。

分页链接：导航/页脚链接可写 `{ "label": "关于", "page": "about", "href": "#top" }`，`page` 指定目标页，`href` 以 `#` 开头时表示该页的锚点；`pages[].inNav` 为 true 的页面会自动追加到导航（未被显式链接时）。

元素动作：按钮与图片支持 `action: { "type": "none|page|anchor|url|email|tel", "value": "...", "newTab": false }`，`type=page` 时 `value` 是页面 id。

自定义元素：项目根目录 `elements.json`（数组），每项 `{type:"custom-x", label, icon, description, fields:[{key,label,type,options?}], defaults, html, css}`。`html` 用 `{{key}}` 插入转义后的字段值；`css` 只在该元素被使用时注入。工作台「自定义元素」面板可可视化编辑，AI 也可直接写文件。

## 主题

| 键 | 类型 | 说明 |
|---|---|---|
| `palette.bg` | hex | 页面背景 |
| `palette.surface` | hex | 卡片/面板背景 |
| `palette.ink` | hex | 主文字 |
| `palette.muted` | hex | 次要文字（对比度需 ≥ 3:1） |
| `palette.primary` | hex | 主按钮/强调背景，正文颜色自动取反 |
| `palette.accent` | hex | 点缀：眉标线、图标底、引用符号 |
| `palette.border` | hex | 描边与分隔线 |
| `fonts.display` | enum | `grotesk` `system` `serif` `mono` `rounded` `display` |
| `fonts.body` | enum | 同上 |
| `radius` | 0–28 | 基础圆角（卡片按倍数放大） |
| `maxWidth` | 880–1320 | 内容最大宽度 |
| `density` | enum | `compact` / `comfortable` / `airy`，控制区块上下留白 |
| `mode` | enum | `light` / `dark`，仅用于 `theme-color` 元信息，颜色以 palette 为准 |
| `style` | enum | `default` 中性排版 / `premium` 收窄的字号阶梯与更大热区（药丸按钮、半透明导航）。切到 `premium` 会改变页面结构与断行，需重新构建；旧值 `apple` 自动映射为 `premium` |

七套预设（取用后改 1–2 个值）：`minimal`、`editorial`、`tech`、`fresh`、`bold`、`apple`（白场留白 + 系统蓝，已带 `style: apple`）、`apple-dark`（纯黑 + 亮蓝，同样带 `style: apple`）。

克制排版不要只改颜色：`theme.style` 必须为 `premium`，字号、热区、圆角才会跟着变。详见 `premium-design.md`。

## 组件

### `hero` · 首屏 Hero

标题、说明、按钮和一张主视觉，决定第一印象。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 多行文本（保留换行） |  |
| `text` | 多行文本（保留换行） |  |
| `actions` | 对象数组 | 对象数组，每项：label(单行文本)；href(单行文本)；kind(枚举)；上限 3 |
| `note` | 单行文本 |  |
| `visual` | 枚举 | 可选：mock · image · none |
| `media` | 图片路径或 URL | 相对路径 `assets/images/...` 或 https URL；留空显示占位 |
| `mediaAlt` | 单行文本 |  |
| `layout` | 枚举 | 可选：split · center |

### `blocks` · 自由区块

用文字、图片、按钮、输入框、滑块、下拉框自由拼装内容。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `text` | 多行文本（保留换行） |  |
| `layout` | 枚举 | 可选：stack · row · grid-2 · grid-3 |
| `gap` | 数字 | 数字（0–64） |
| `items` | 对象数组 | 变体数组，每项必须有 `kind`：heading · text · image · button · input · textarea · select · range · checkbox · divider · spacer |

### `logos` · 信任条

一排客户/媒体名字，快速建立可信度。

| 字段 | 类型 | 说明 |
|---|---|---|
| `title` | 单行文本 |  |
| `items` | 每行一条（字符串） | 多行文本，一行一条 |

### `features` · 功能网格

3–6 个卡片，讲清核心能力。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `text` | 多行文本（保留换行） |  |
| `columns` | 枚举 | 可选：2 · 3 · 4 |
| `items` | 对象数组 | 对象数组，每项：icon(枚举)；title(单行文本)；text(多行文本（保留换行）)；上限 8 |

### `imageText` · 图文分栏

一段主张配一张图，适合讲细节或工作方式。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 多行文本（保留换行） |  |
| `text` | 多行文本（保留换行） |  |
| `bullets` | 每行一条（字符串） | 多行文本，一行一条 |
| `image` | 图片路径或 URL | 相对路径 `assets/images/...` 或 https URL；留空显示占位 |
| `side` | 枚举 | 可选：right · left |

### `gallery` · 作品 / 图集

网格展示图片，适合作品集、空间、产品图。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `text` | 多行文本（保留换行） |  |
| `columns` | 枚举 | 可选：2 · 3 · 4 |
| `items` | 对象数组 | 对象数组，每项：image(图片路径或 URL)；caption(单行文本)；meta(单行文本)；上限 12 |

### `stats` · 数据条

三四个关键数字，比形容词更有说服力。

| 字段 | 类型 | 说明 |
|---|---|---|
| `title` | 单行文本 |  |
| `items` | 对象数组 | 对象数组，每项：value(单行文本)；label(单行文本)；上限 4 |

### `steps` · 流程步骤

把过程拆成三步，降低理解成本。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `text` | 多行文本（保留换行） |  |
| `items` | 对象数组 | 对象数组，每项：title(单行文本)；text(多行文本（保留换行）)；上限 5 |

### `pricing` · 价格方案

2–3 个方案，突出推荐项。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `text` | 多行文本（保留换行） |  |
| `items` | 对象数组 | 对象数组，每项：name(单行文本)；price(单行文本)；period(单行文本)；text(单行文本)；features(每行一条（字符串）)；cta(单行文本)；href(单行文本)；featured(布尔)；上限 3 |

### `testimonials` · 用户评价

引用真实评价，比自夸有效。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `items` | 对象数组 | 对象数组，每项：quote(多行文本（保留换行）)；name(单行文本)；role(单行文本)；上限 4 |

### `team` · 团队成员

两到四位成员，建立信任。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `items` | 对象数组 | 对象数组，每项：name(单行文本)；role(单行文本)；bio(多行文本（保留换行）)；avatar(图片路径或 URL)；上限 6 |

### `faq` · 常见问题

提前回答犹豫点，减少无效咨询。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `items` | 对象数组 | 对象数组，每项：q(单行文本)；a(多行文本（保留换行）)；上限 8 |

### `cta` · 行动号召

页面结尾的最后一个推动。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 多行文本（保留换行） |  |
| `text` | 多行文本（保留换行） |  |
| `actions` | 对象数组 | 对象数组，每项：label(单行文本)；href(单行文本)；kind(枚举)；上限 2 |
| `note` | 单行文本 |  |

### `contact` · 联系 / 表单

邮箱、电话和一个简单的留言表单。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `text` | 多行文本（保留换行） |  |
| `email` | 单行文本 |  |
| `phone` | 单行文本 |  |
| `address` | 单行文本 |  |
| `button` | 单行文本 |  |
| `success` | 单行文本 |  |
| `action` | 单行文本 |  |

### `text` · 纯文字

一段完整叙述，空行分段。

| 字段 | 类型 | 说明 |
|---|---|---|
| `eyebrow` | 单行文本 |  |
| `title` | 单行文本 |  |
| `body` | 多行文本（保留换行） |  |
| `align` | 枚举 | 可选：left · center |

## 自由区块的元素

`blocks` 的 `items` 是元素数组，每项由 `kind` 决定类型与可用字段。工作台在元素卡片顶部提供类型下拉，切换时保留同名键（如 `text`、`label`、`span`）。

### `heading` · 标题

一、二、三级标题

| 字段 | 类型 | 说明 |
|---|---|---|
| `text` | 多行文本（保留换行） |  |
| `level` | 枚举 | 可选：h2 · h3 · h4 |
| `align` | 枚举 | 可选：left · center · right |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `text` · 文字

段落正文，空行分段

| 字段 | 类型 | 说明 |
|---|---|---|
| `text` | 多行文本（保留换行） |  |
| `size` | 枚举 | 可选：sm · md · lg |
| `align` | 枚举 | 可选：left · center · right |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `image` · 图片

上传或填写图片地址

| 字段 | 类型 | 说明 |
|---|---|---|
| `src` | 图片路径或 URL | 相对路径或 https URL；留空显示占位 |
| `alt` | 单行文本 |  |
| `ratio` | 枚举 | 可选：auto · 1/1 · 4/3 · 16/9 · 3/2 |
| `radius` | 数字 | 数字 |
| `caption` | 单行文本 |  |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `button` · 按钮

可点击的行动按钮

| 字段 | 类型 | 说明 |
|---|---|---|
| `label` | 单行文本 |  |
| `href` | 单行文本 |  |
| `style` | 枚举 | 可选：primary · ghost · link |
| `size` | 枚举 | 可选：sm · md · lg |
| `align` | 枚举 | 可选：left · center · right |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `input` · 输入框

单行输入，可设类型与必填

| 字段 | 类型 | 说明 |
|---|---|---|
| `label` | 单行文本 |  |
| `placeholder` | 单行文本 |  |
| `type` | 枚举 | 可选：text · email · tel · url · number |
| `required` | 布尔 |  |
| `help` | 单行文本 |  |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `textarea` · 多行输入

留言、备注等长文本

| 字段 | 类型 | 说明 |
|---|---|---|
| `label` | 单行文本 |  |
| `placeholder` | 单行文本 |  |
| `rows` | 数字 | 数字 |
| `required` | 布尔 |  |
| `help` | 单行文本 |  |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `select` · 下拉框

从固定选项中选择

| 字段 | 类型 | 说明 |
|---|---|---|
| `label` | 单行文本 |  |
| `options` | 每行一条（字符串） | 多行文本，一行一条 |
| `value` | 单行文本 |  |
| `help` | 单行文本 |  |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `range` · 滑块

拖动取值，适合预算、数量

| 字段 | 类型 | 说明 |
|---|---|---|
| `label` | 单行文本 |  |
| `min` | 数字 | 数字 |
| `max` | 数字 | 数字 |
| `step` | 数字 | 数字 |
| `value` | 数字 | 数字 |
| `unit` | 单行文本 |  |
| `showValue` | 布尔 |  |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `checkbox` · 勾选框

同意条款、多选项

| 字段 | 类型 | 说明 |
|---|---|---|
| `label` | 单行文本 |  |
| `checked` | 布尔 |  |
| `help` | 单行文本 |  |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `divider` · 分割线

分隔内容

| 字段 | 类型 | 说明 |
|---|---|---|
| `margin` | 数字 | 数字 |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

### `spacer` · 间距

留白，控制节奏

| 字段 | 类型 | 说明 |
|---|---|---|
| `height` | 数字 | 数字 |
| `span` | 枚举 | 可选：auto · 1 · 2 · full |

**元素的通用字段**：`span` 控制它在网格里的宽度（`auto` / `1` / `2` / `full`），`kind` 决定类型。`font`（`inherit` / `system` / `serif` / `mono`）与 `fontSize`（10–96，`0` 表示沿用组件样式）控制单个元素的字体与字号。`x` / `y` 是相对布局位置的水平、垂直偏移（px，−2000–2000），工作台预览里左键拖动元素会写入这两个字段；右侧属性面板也能直接输入。编辑预览中单击元素会选中它并定位到右侧对应属性卡片。`layout` 为 `stack`（纵向）、`row`（横向换行）、`grid-2` / `grid-3`（等宽网格）。

## 列表字段的写法

```json
"items": [
  { "icon": "◆", "title": "标题", "text": "正文" }
]
```

`lines` 类型直接用换行分隔的字符串：
```json
"features": "无限项目\n完整历史版本\n优先支持"
```

## 锚点

组件自动获得默认锚点：`hero`→`#top`、`blocks`→`#content`、`features`→`#features`、`gallery`→`#work`、`pricing`→`#pricing`、`faq`→`#faq`、`contact`→`#contact`、`team`→`#team`、`steps`→`#process`、`testimonials`→`#voices`、`imageText`→`#about`、`text`→`#notes`、`cta`→`#start`、`logos`→`#trust`、`stats`→`#numbers`。同类型第二次出现时改为 `#sec-<id>`；导航品牌链接指向页面上第一个区块。
