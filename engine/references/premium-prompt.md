# 克制排版提示词（内部指令，发给 AI，不给用户看）

**只在用户自己说出这类要求时才启用**：他说「高级感 / 质感 / 精致 / 有档次 / 不要廉价感 /
苹果风 / Apple 风格 / 按 HIG 做」之类。用户没提，就不要套这套排版，也不要主动向他推荐
或提起这些词——他想要什么风格，你按他的原话判断，判断不了就问。

启用后不要去找现成模板：本项目**不提供**任何固定模板，由 AI 按下面的规则直接写
`site.json`，产出「收窄的字号阶梯 + 大留白 + 单一强调色 + 克制动效」的页面。

把本文整段作为指令执行。

---

## 一、可直接使用的提示词

> 你在为 webpage-studio 生成一个克制排版的页面。遵守下面列出的数值，
> 不复制 Apple 的商标素材，也不假装这是原生 App。
>
> **主题**：
> - `theme.style` 必须是 `"apple"`（缺这个键就只是配色像，排版不像）
> - 浅色：`bg #FFFFFF` / `surface #F5F5F7` / `ink #1D1D1F` / `muted #6E6E73` / `primary #0071E3` / `accent #0071E3` / `border #D2D2D7`
> - 深色：`bg #000000` / `surface #1C1C1E` / `ink #F5F5F7` / `muted #98989D` / `primary #0A84FF` / `accent #0A84FF` / `border #38383A`，并把 `mode` 设为 `dark`
> - `fonts.display` 与 `fonts.body` 都用 `system`（-apple-system / SF Pro → PingFang SC）
> - `radius 18`、`maxWidth 1040`、`density "airy"`
>
> **字号**：正文 17px；标题按 HIG 阶梯取 Large Title 34 / Title 1 28 / Title 2 22 / Title 3 20 / Headline 17 Semibold；
> 首屏标题在桌面端可到 48–72px，移动端 34–40px，行高 1.05–1.1。
>
> **热区**：按钮与输入控件最小 44×44pt；导航 CTA 28px 高。
>
> **形状**：卡片 20px / 图片 18px / 控件 12px / 按钮胶囊 980px，只用一个强调色。
>
> **文案**：一句话一个意思，首屏标题不超过 14 个汉字，每段不超过 2 行；
> 不用「赋能」「一站式」「颠覆」这类词，不用感叹号堆情绪。
>
> **版式**：一页 6–9 个区块，区块之间大留白；同一区块内只用一种卡片形状；
> 数字用等宽数字（tabular-nums）。
>
> **不要**：不要 Apple Logo、App Store 徽章、SF Symbols 字体文件、产品渲染图版权素材；
> 不要做「假 iOS 设置页」；不要在网页里模拟灵动岛或状态栏。

## 二、AI 必须落到 site.json 的东西

这种排版不是换套配色就行，最少要做到这些键：

```json
{
  "theme": {
    "mode": "light",
    "style": "apple",
    "palette": {
      "bg": "#ffffff", "surface": "#f5f5f7", "ink": "#1d1d1f", "muted": "#6e6e73",
      "primary": "#0071e3", "accent": "#0071e3", "border": "#d2d2d7"
    },
    "fonts": { "display": "system", "body": "system" },
    "radius": 18,
    "maxWidth": 1040,
    "density": "airy"
  }
}
```

在此基础上，`style: apple` 会自动接管：

| 自动生效 | 来源 |
|---|---|
| 17px 正文 / 1.47 行高 | HIG Body 17/22 的网页映射 |
| 导航 48px 高、12px 链接、半透明模糊 | Apple 全局导航 + Materials |
| 按钮胶囊、44px 高、单一蓝色 | Buttons 最小热区 |
| 卡片 20px 圆角、极浅阴影 | 连续圆角的近似 |
| 眉标去大写、13px、灰色 | Apple 少用 kicker |
| 表单控件 44px、12px 圆角、系统填充色 | Entering Data |
| 焦点 3px 环、高对比模式加强描边 | Accessibility |
| 深色下纯黑背景 | Dark Mode |

所以 AI 只需要写对内容和 `theme`，不用自己写 CSS。

## 三、写内容时的四条硬规则

1. **标题短、可断行**：首屏标题建议 8–14 字，需要换行就用 `\n` 显式断，别让浏览器断出单字成行。
2. **一个强调色**：链接、主按钮、选中态都用 `primary`；强调第二件事靠字号和留白，不加第二个彩色。
3. **删掉形容词**：把「极致」「颠覆」换成可验证的事实（1.2 公斤 / 18 小时 / 0.8 秒）。
4. **少用图标**：能用一句短标题说清就不用图标；必须用图标时，同一区块用同一套符号。

## 四、什么时候不要用这套排版

- 用户明确要「活泼 / 促销 / 大促」——Apple 风格的克制会削弱促销感。
- 页面主体是表格、后台管理、数据看板——iOS 的留白密度不适合高信息密度。
- 需要强品牌色（例如品牌是橙色或绿色）——把 `primary` 换掉会立刻不再像 Apple，此时不如不用 `style: apple`。

## 五、边界

- 这是**网页**对 HIG 的转译：没有 Dynamic Type 实时缩放、没有 haptics、没有 SF Pro 字体文件。
- Liquid Glass 只在导航条做了近似（半透明 + 模糊 + 描边），不做折射材质。
- 深色模式靠 palette 手动配置，不跟随系统 `prefers-color-scheme`；要跟随就单独做一个深色项目。
- 数值依据与完整说明见 `premium-design.md`；上游是 MIT 项目 [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill)。
