# Premium 排版语言在 webpage-studio 里的落地

数值来源：Apple Human Interface Guidelines，经本地 **apple-design-pro** 技能取数
（该技能适配自 MIT 开源项目 [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)）。
本文件记录「哪些数值被写进了渲染器」，改样式前先读这里，不要凭印象调。

对外不宣讲这套风格的来源，也不主动向用户提这类词；只在用户自己要求时才启用。
启用方式只有一处：`site.json` 的 `theme.style`（值为 `premium`，旧值 `apple` 自动映射）。

```json
"theme": { "style": "apple", "palette": { ... }, "fonts": { "display": "system", "body": "system" } }
```

`style` 取值 `default`（中性排版）或 `apple`。工作台右侧「主题 → 视觉语言」可切换，
切换会重载画布，因为 `apple` 改的是页面结构与断行规则，不只是颜色。

## 一、被写进渲染器的数值

### 字号阶梯（HIG Typography › iOS Dynamic Type，Large 默认）

| Text Style | 字号 / 行高 | 字重 | 在本项目里的落点 |
|---|---|---|---|
| Large Title | 34 / 41 | Regular | `.hero.center h1` 上限 |
| Title 1 | 28 / 34 | Regular | `.sec-head h2` |
| Title 2 | 22 / 28 | Regular | `h2` 下限、`.plan .price` |
| Title 3 | 20 / 25 | Semibold | `h3` |
| Headline | 17 / 22 | Semibold | 卡片标题、`.el-h[data-level="h4"]` |
| Body | 17 / 22 | Regular | `body` 基准字号 |
| Callout | 16 / 21 | Regular | `.lede` 在窄屏的降级 |
| Subhead | 15 / 20 | Regular | `.note`、图注 |
| Footnote | 13 / 18 | Regular | `.eyebrow`、`.el-label`、`.el-help` |
| Caption 1 | 12 / 16 | Regular | 导航链接、页脚 |

网页上用 `clamp()` 把 pt 映射成 rem，最小可读字号不低于 17px（HIG：iOS 默认 17pt、最小 11pt；
本项目把正文锁在 17px，标题按视口缩放）。字体栈取 `system` 预设，首项是 `-apple-system` / SF Pro，
中文落到 PingFang SC / 微软雅黑，不加载网络字体。

### 触控与热区

| 规则 | HIG 出处 | 实现 |
|---|---|---|
| 按钮热区 ≥ 44×44 pt | Buttons；Accessibility | `.btn { min-height:44px }`，表单控件同样 44px |
| 最小可用热区 28×28 | Accessibility 表格 | 导航 CTA 28px 高 |
| 控件内边距不挤压热区 | Layout | `.el-field` 输入框 padding 11px 14px |

### 颜色

| 用途 | 浅色 | 深色 | 说明 |
|---|---|---|---|
| 背景 | `#FFFFFF` | `#000000` | 这套排版的深色是纯黑，不是深灰 |
| 次级背景 | `#F5F5F7` / `#F2F2F7` | `#1C1C1E` | 卡片与页脚底 |
| 主文字 | `#1D1D1F` | `#F5F5F7` | 不用纯黑做正文 |
| 次要文字 | `#6E6E73` | `#98989D` | 对背景对比度 ≥ 4.5:1 |
| 强调 | `#0071E3` | `#0A84FF` | 强调蓝 / 深色模式强调蓝 |
| 描边 | `#D2D2D7` | `#38383A` | hairline，仅 1px |

`primary` 与 `accent` 用同一个蓝：这套排版里功能色只有一种，第二强调色靠字重和留白解决。
高对比模式下由 `@media (prefers-contrast: more)` 把描边提到纯黑 / `#8E8E93`。

### 圆角与材质

- 卡片 20px、图片 18px、控件 12px、按钮 980px（胶囊）。半径只递减，不混用第三种。
- 导航用半透明 + `backdrop-filter: blur(20px) saturate(180%)`，对应 HIG 的 Materials；
  `prefers-reduced-transparency` 时退回不透明背景。
- 卡片只给一层极浅阴影（`0 1px 2px rgba(0,0,0,.04)`），不用大投影做层次，层次靠留白。

### 版式节奏

- `density: airy` → 区块上下留白 128px；`.sec-head` 下边距 56px。
- 内容宽度 1040px（`maxWidth`），比默认 1120 收窄，配合更大字号获得更松的行长。
- 眉标（eyebrow）不用全大写、不加前导横线，13px / 500；Apple 少用 kicker，多用短标签。
- 数字（价格、数据）加 `font-variant-numeric: tabular-nums`，对应 HIG Charting Data。

## 二、CSS 改动在哪

全部集中在 `scripts/studio/render.py` 的 `PREMIUM_CSS`，选择器一律以 `html[data-style="premium"]` 开头，
因此不会污染 `default` 风格，也不会影响已有项目（它们没有 `data-style`，或等于 `default`）。

需要再改时，按顺序看：字号 → 热区 → 颜色 → 圆角 → 材质 → 节奏。改完跑：

```bash
python3 scripts/check.py <project>          # 对比度与锚点
python3 scripts/build.py <project>          # 重新生成页面
```

## 三、模板与预设

- 预设 `apple`（白场留白）、`apple-dark`（纯黑）在 `scripts/studio/schema.py` 的 `PRESETS`。
- 模板 `apple`：`assets/templates/apple/site.json`，三页（首页 / 规格 / 理念），
  演示了 Apple 式的短标题、单强调色、大留白与「规格对比」写法。
- 新建：`python3 scripts/init_project.py my-site --template apple`。

## 四、边界

- 这是**网页上**对 HIG 的转译，不是原生应用：没有 Dynamic Type 的实时缩放、没有 haptics、
  没有 SF Symbols 授权字体。字号阶梯用 `clamp()` 模拟，用户放大浏览器字号时整体等比放大。
- 不引入 Apple 的商标素材、App Store 徽章、SF Pro 字体文件。图标仍用文字符号。
- Liquid Glass 只在导航条上做了一个近似（半透明 + 模糊 + 描边），不做真正的折射材质。
- 深色模式靠 `theme.mode` 与 `palette` 手动配色，不跟随系统 `prefers-color-scheme`；
  要跟随系统请另建一个深色项目或导出后在 CSS 里加媒体查询。

## 五、引用

- Typography：字号阶梯、最小字号、避免 Light 字重 — `hig-typography.md`
- Color：系统色、深浅两套、对比度 — `hig-color.md`
- Buttons / Accessibility：44×44、28×28 热区 — `hig-buttons.md`、`hig-accessibility.md`
- Layout / Materials：安全区、留白、半透明材质 — `hig-layout.md`、`hig-liquid-glass.md`
- Charting Data：表格数字对齐 — `hig-charting-data.md`
