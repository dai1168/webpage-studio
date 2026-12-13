# -*- coding: utf-8 -*-
"""Component registry, theme presets and font stacks for webpage-studio.

Everything the workbench needs to build an inspector form is declared here, so
the renderer and the editor never drift apart: add a field once, it shows up in
both places.
"""

# --------------------------------------------------------------------------
# Font stacks (system fonts only, no network dependency)
# --------------------------------------------------------------------------

FONTS = {
    "grotesk": {
        "label": "Grotesk / 无衬线",
        "stack": '"Helvetica Neue", Helvetica, Arial, "PingFang SC", "Microsoft YaHei", sans-serif',
    },
    "system": {
        "label": "System / 系统默认",
        "stack": '-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif',
    },
    "serif": {
        "label": "Serif / 衬线",
        "stack": 'Georgia, "Times New Roman", "Songti SC", "SimSun", serif',
    },
    "mono": {
        "label": "Mono / 等宽",
        "stack": '"SF Mono", SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace',
    },
    "rounded": {
        "label": "Rounded / 圆润",
        "stack": '"Avenir Next", "Nunito", "Trebuchet MS", "PingFang SC", "Microsoft YaHei", sans-serif',
    },
    "display": {
        "label": "Display / 标题体",
        "stack": '"Helvetica Neue", "Arial Black", Impact, "PingFang SC", sans-serif',
    },
}


def _theme(bg, surface, ink, muted, primary, accent, border, mode="light",
           style="default", fonts=None, radius=14, max_width=1120, density="comfortable"):
    return {
        "mode": mode,
        "style": style,
        "palette": {
            "bg": bg,
            "surface": surface,
            "ink": ink,
            "muted": muted,
            "primary": primary,
            "accent": accent,
            "border": border,
        },
        "fonts": fonts or {"display": "grotesk", "body": "system"},
        "radius": radius,
        "maxWidth": max_width,
        "density": density,
    }


PRESETS = {
    "minimal": {
        "label": "Minimal · 极简杂志",
        "description": "白底、黑字、一点橙。适合产品与个人站。",
        "theme": _theme("#ffffff", "#f7f7f5", "#111111", "#6b6b66", "#111111", "#f05223", "#e7e5df"),
    },
    "editorial": {
        "label": "Editorial · 纸感编辑",
        "description": "暖纸色 + 衬线标题，适合作品集、工作室、长文。",
        "theme": _theme("#f6f2ea", "#fffdf8", "#1e1a15", "#6f6559", "#1e1a15", "#b4462a", "#e1d7c7"),
    },
    "tech": {
        "label": "Tech · 深色科技",
        "description": "深色底 + 冷光蓝绿，适合 SaaS、AI 产品。",
        "theme": _theme("#0b0d12", "#141922", "#f1f4f9", "#9aa4b5", "#7c93ff", "#3ee0c4", "#242c39", "dark"),
    },
    "fresh": {
        "label": "Fresh · 清爽自然",
        "description": "浅绿底 + 荧光点缀，适合健康、教育、生活方式。",
        "theme": _theme("#f2f7f1", "#ffffff", "#11251c", "#5d7668", "#1f7a4d", "#d8f36b", "#d9e6da"),
    },
    "bold": {
        "label": "Bold · 高对比宣言",
        "description": "黑白 + 亮黄，适合活动、潮牌、发布页。",
        "theme": _theme("#fbfbf9", "#ffffff", "#0a0a0a", "#66665f", "#0a0a0a", "#ffd60a", "#e5e5e0"),
    },
    # "Premium" presets: system grey ramp (label / secondary label / tertiary
    # fill) plus one saturated blue accent. Type: system stack, 17px body.
    # Numbers trace back to references/premium-design.md.
    "premium": {
        "label": "Premium · 白场留白",
        "description": "白底 + 系统灰 + 一点蓝，大留白、药丸按钮。",
        "theme": _theme("#ffffff", "#f5f5f7", "#1d1d1f", "#6e6e73", "#0071e3", "#0071e3", "#d2d2d7",
                        fonts={"display": "system", "body": "system"},
                        radius=18, max_width=1040, density="airy", style="premium"),
    },
    "premium-dark": {
        "label": "Premium · 深夜模式",
        "description": "纯黑底 + 系统填充灰 + 亮蓝，适合展示与暗色产品页。",
        "theme": _theme("#000000", "#1c1c1e", "#f5f5f7", "#98989d", "#0a84ff", "#0a84ff", "#38383a",
                        mode="dark", fonts={"display": "system", "body": "system"},
                        radius=18, max_width=1040, density="airy", style="premium"),
    },
}


# Old keys keep working: existing site.json files may still say "apple".
PRESET_ALIASES = {"apple": "premium", "apple-dark": "premium-dark"}


# Visual languages. `default` is the neutral editorial system; `premium`
# switches the renderer to the restrained, high-end rules described in
# references/premium-design.md.
STYLES = [
    {"key": "default", "label": "标准", "hint": "当前的中性排版体系"},
    {"key": "premium", "label": "Premium 排版", "hint": "收窄的字号阶梯、44px 热区、药丸按钮、半透明导航"},
]

STYLE_ALIASES = {"apple": "premium"}


def normalize_style(value):
    """Map legacy style identifiers onto the current ones."""
    key = (value or "default").strip()
    return STYLE_ALIASES.get(key, key)


def normalize_preset(value):
    """Map legacy preset identifiers onto the current ones."""
    key = (value or "minimal").strip()
    return PRESET_ALIASES.get(key, key)


# --------------------------------------------------------------------------
# Field descriptors
# --------------------------------------------------------------------------

def f(key, label, kind="text", **kw):
    d = {"key": key, "label": label, "type": kind}
    d.update(kw)
    return d


ICON_CHOICES = ["◆", "✦", "◈", "▲", "●", "✳", "◇", "✧", "▣", "◐"]

ACTION_FIELDS = [
    f("label", "文字"),
    f("href", "链接", placeholder="#contact"),
    f("kind", "样式", "select", options=["primary", "ghost", "link"]),
]


# --------------------------------------------------------------------------
# Elements — the manual builder's raw materials
# --------------------------------------------------------------------------

SPAN_FIELD = f("span", "宽度", "select", options=["auto", "1", "2", "full"])
TYPE_FIELDS = [
    f("font", "字体", "select", options=["inherit", "system", "serif", "mono"]),
    f("fontSize", "字号 px", "number", min=10, max=96),
]
POSITION_FIELDS = [
    f("x", "水平偏移 px", "number", min=-2000, max=2000),
    f("y", "垂直偏移 px", "number", min=-2000, max=2000),
]


def _el(label, icon, description, fields, defaults):
    return {
        "label": label,
        "icon": icon,
        "description": description,
        "fields": fields + TYPE_FIELDS + POSITION_FIELDS + [SPAN_FIELD],
        "defaults": dict(defaults, span="auto", font="inherit", fontSize=0, x=0, y=0),
    }


ELEMENTS = {
    "heading": _el("标题", "H", "一、二、三级标题", [
        f("text", "文字", "textarea", rows=2),
        f("level", "级别", "select", options=["h2", "h3", "h4"]),
        f("align", "对齐", "select", options=["left", "center", "right"]),
    ], {"kind": "heading", "text": "一个清晰的标题", "level": "h2", "align": "left"}),
    "text": _el("文字", "¶", "段落正文，空行分段", [
        f("text", "内容", "textarea", rows=5),
        f("size", "字号", "select", options=["sm", "md", "lg"]),
        f("align", "对齐", "select", options=["left", "center", "right"]),
    ], {"kind": "text", "text": "在这里写一段说明，把想说的话讲清楚。", "size": "md", "align": "left"}),
    "image": _el("图片", "▨", "上传或填写图片地址", [
        f("src", "图片", "image"),
        f("alt", "替代文字"),
        f("ratio", "比例", "select", options=["auto", "1/1", "4/3", "16/9", "3/2"]),
        f("radius", "圆角", "number", min=0, max=40),
        f("caption", "图注"),
        f("action", "点击行为", "action"),
    ], {"kind": "image", "src": "", "alt": "", "ratio": "4/3", "radius": 12, "caption": "",
        "action": {"type": "none", "value": "", "newTab": False}}),
    "button": _el("按钮", "➜", "可点击的行动按钮", [
        f("label", "文字"),
        f("href", "链接", placeholder="#contact 或 https://"),
        f("style", "样式", "select", options=["primary", "ghost", "link"]),
        f("action", "点击行为", "action"),
        f("size", "大小", "select", options=["sm", "md", "lg"]),
        f("align", "对齐", "select", options=["left", "center", "right"]),
    ], {"kind": "button", "label": "按钮", "href": "#", "style": "primary", "size": "md", "align": "left",
        "action": {"type": "none", "value": "", "newTab": False}}),
    "input": _el("输入框", "▭", "单行输入，可设类型与必填", [
        f("label", "标签"),
        f("placeholder", "占位提示"),
        f("type", "类型", "select", options=["text", "email", "tel", "url", "number"]),
        f("required", "必填", "switch"),
        f("help", "补充说明"),
    ], {"kind": "input", "label": "姓名", "placeholder": "请输入", "type": "text", "required": False, "help": ""}),
    "textarea": _el("多行输入", "▤", "留言、备注等长文本", [
        f("label", "标签"),
        f("placeholder", "占位提示"),
        f("rows", "行数", "number", min=2, max=12),
        f("required", "必填", "switch"),
        f("help", "补充说明"),
    ], {"kind": "textarea", "label": "留言", "placeholder": "写点什么…", "rows": 4, "required": False, "help": ""}),
    "select": _el("下拉框", "▾", "从固定选项中选择", [
        f("label", "标签"),
        f("options", "选项", "lines", placeholder="每行一个选项"),
        f("value", "默认选中"),
        f("help", "补充说明"),
    ], {"kind": "select", "label": "请选择", "options": "选项一\n选项二\n选项三", "value": "", "help": ""}),
    "range": _el("滑块", "⇋", "拖动取值，适合预算、数量", [
        f("label", "标签"),
        f("min", "最小值", "number"),
        f("max", "最大值", "number"),
        f("step", "步长", "number"),
        f("value", "默认值", "number"),
        f("unit", "单位", placeholder="如 元 / 人 / %"),
        f("showValue", "显示当前值", "switch"),
    ], {"kind": "range", "label": "预算", "min": 0, "max": 100, "step": 1, "value": 50, "unit": "", "showValue": True}),
    "checkbox": _el("勾选框", "☑", "同意条款、多选项", [
        f("label", "文字"),
        f("checked", "默认选中", "switch"),
        f("help", "补充说明"),
    ], {"kind": "checkbox", "label": "我已阅读并同意相关条款", "checked": False, "help": ""}),
    "divider": _el("分割线", "—", "分隔内容", [
        f("margin", "上下间距", "number", min=0, max=80),
    ], {"kind": "divider", "margin": 16}),
    "spacer": _el("间距", "↕", "留白，控制节奏", [
        f("height", "高度", "number", min=4, max=240),
    ], {"kind": "spacer", "height": 24}),
}

# --------------------------------------------------------------------------
# Section components
# --------------------------------------------------------------------------

COMPONENTS = {
    "blocks": {
        "label": "自由区块",
        "group": "结构",
        "icon": "▦",
        "description": "用文字、图片、按钮、输入框、滑块、下拉框自由拼装内容。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "区块标题"),
            f("text", "区块说明", "textarea", rows=2),
            f("layout", "布局", "select", options=["stack", "row", "grid-2", "grid-3"]),
            f("gap", "元素间距", "number", min=0, max=64),
            f("items", "元素", "list", max=40, itemLabel="元素", variants=ELEMENTS),
        ],
        "defaults": {
            "eyebrow": "",
            "title": "",
            "text": "",
            "layout": "stack",
            "gap": 16,
            "items": [
                {"kind": "heading", "text": "从这里开始", "level": "h2", "align": "left", "span": "auto",
                 "font": "inherit", "fontSize": 0, "x": 0, "y": 0},
                {"kind": "text", "text": "在右侧「元素」里添加文字、图片、按钮或表单控件，也可以在左侧继续添加区块。",
                 "size": "md", "align": "left", "span": "auto", "font": "inherit", "fontSize": 0, "x": 0, "y": 0},
            ],
        },
    },
    "hero": {
        "label": "首屏 Hero",
        "group": "结构",
        "icon": "▣",
        "description": "标题、说明、按钮和一张主视觉，决定第一印象。",
        "fields": [
            f("eyebrow", "眉标", placeholder="一句话定位"),
            f("title", "主标题", "textarea", rows=3),
            f("text", "说明", "textarea", rows=3),
            f("actions", "按钮", "list", max=3, itemLabel="按钮", fields=ACTION_FIELDS),
            f("note", "按钮下方小字"),
            f("visual", "主视觉", "select", options=["mock", "image", "none"]),
            f("media", "图片", "image"),
            f("mediaAlt", "图片描述"),
            f("layout", "布局", "select", options=["split", "center"]),
        ],
        "defaults": {
            "eyebrow": "Independent studio",
            "title": "把想法做成\n可以直接上线的网页",
            "text": "一句话说清你是谁、为谁解决什么问题。AI 先搭出结构，你再在工作台里逐项微调。",
            "actions": [
                {"label": "开始体验", "href": "#contact", "kind": "primary"},
                {"label": "看看案例", "href": "#work", "kind": "ghost"},
            ],
            "note": "无需信用卡 · 随时导出源码",
            "visual": "mock",
            "media": "",
            "mediaAlt": "",
            "layout": "split",
        },
    },
    "logos": {
        "label": "信任条",
        "group": "结构",
        "icon": "▤",
        "description": "一排客户/媒体名字，快速建立可信度。",
        "fields": [
            f("title", "说明文字", placeholder="这些团队正在使用"),
            f("items", "名称", "lines", placeholder="每行一个名称"),
        ],
        "defaults": {"title": "这些团队正在使用", "items": "Northwind\nAcme Labs\nFramecraft\nMono Studio\nKite&Co"},
    },
    "features": {
        "label": "功能网格",
        "group": "内容",
        "icon": "▦",
        "description": "3–6 个卡片，讲清核心能力。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("text", "说明", "textarea", rows=2),
            f("columns", "列数", "select", options=["2", "3", "4"]),
            f("items", "卡片", "list", max=8, itemLabel="卡片", fields=[
                f("icon", "图标", "select", options=ICON_CHOICES),
                f("title", "标题"),
                f("text", "描述", "textarea", rows=3),
            ]),
        ],
        "defaults": {
            "eyebrow": "Capabilities",
            "title": "三件真正重要的事",
            "text": "不要罗列全部功能，只留用户最在意的部分。",
            "columns": "3",
            "items": [
                {"icon": "◆", "title": "对话即搭建", "text": "描述需求就能得到可运行的页面，不用写 HTML。"},
                {"icon": "✦", "title": "所见即所得", "text": "在画布上点哪改哪，文字、颜色、顺序都能调。"},
                {"icon": "◈", "title": "随时能带走", "text": "导出单文件 HTML，不绑定平台，随处部署。"},
            ],
        },
    },
    "imageText": {
        "label": "图文分栏",
        "group": "内容",
        "icon": "◧",
        "description": "一段主张配一张图，适合讲细节或工作方式。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题", "textarea", rows=2),
            f("text", "正文", "textarea", rows=5),
            f("bullets", "要点", "lines", placeholder="每行一条"),
            f("image", "图片", "image"),
            f("side", "图片位置", "select", options=["right", "left"]),
        ],
        "defaults": {
            "eyebrow": "How it works",
            "title": "从一句话到\n一个能用的页面",
            "text": "把目标、受众和你喜欢的感觉告诉 AI。它会先给出完整结构，再逐段填上真实的文案。",
            "bullets": "自动生成响应式布局\n所有文字可直接在画布上改\n配色与字体在一个面板里统一调整",
            "image": "",
            "side": "right",
        },
    },
    "gallery": {
        "label": "作品 / 图集",
        "group": "内容",
        "icon": "▩",
        "description": "网格展示图片，适合作品集、空间、产品图。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("text", "说明", "textarea", rows=2),
            f("columns", "列数", "select", options=["2", "3", "4"]),
            f("items", "图片", "list", max=12, itemLabel="图片", fields=[
                f("image", "图片", "image"),
                f("caption", "标题"),
                f("meta", "补充说明"),
            ]),
        ],
        "defaults": {
            "eyebrow": "Selected work",
            "title": "最近做的东西",
            "text": "",
            "columns": "3",
            "items": [
                {"image": "", "caption": "项目名称 01", "meta": "品牌 / 网站"},
                {"image": "", "caption": "项目名称 02", "meta": "产品 / 视觉"},
                {"image": "", "caption": "项目名称 03", "meta": "空间 / 导视"},
            ],
        },
    },
    "stats": {
        "label": "数据条",
        "group": "内容",
        "icon": "◫",
        "description": "三四个关键数字，比形容词更有说服力。",
        "fields": [
            f("title", "标题（可选）"),
            f("items", "数据", "list", max=4, itemLabel="数据", fields=[
                f("value", "数值"),
                f("label", "说明"),
            ]),
        ],
        "defaults": {
            "title": "",
            "items": [
                {"value": "12k+", "label": "每周新建页面"},
                {"value": "8 分钟", "label": "从需求到可预览"},
                {"value": "100%", "label": "源码可导出"},
            ],
        },
    },
    "steps": {
        "label": "流程步骤",
        "group": "内容",
        "icon": "⇢",
        "description": "把过程拆成三步，降低理解成本。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("text", "说明", "textarea", rows=2),
            f("items", "步骤", "list", max=5, itemLabel="步骤", fields=[
                f("title", "标题"),
                f("text", "描述", "textarea", rows=3),
            ]),
        ],
        "defaults": {
            "eyebrow": "Process",
            "title": "三步，不用来回沟通",
            "text": "",
            "items": [
                {"title": "说需求", "text": "把目标、受众、参考风格写给 AI，缺的信息它会追问。"},
                {"title": "看初稿", "text": "几十秒后拿到完整页面，结构与文案都可直接改。"},
                {"title": "手动微调", "text": "在工作台里改字、换色、调顺序，满意后导出。"},
            ],
        },
    },
    "pricing": {
        "label": "价格方案",
        "group": "转化",
        "icon": "▥",
        "description": "2–3 个方案，突出推荐项。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("text", "说明", "textarea", rows=2),
            f("items", "方案", "list", max=3, itemLabel="方案", fields=[
                f("name", "名称"),
                f("price", "价格"),
                f("period", "周期"),
                f("text", "一句话"),
                f("features", "包含内容", "lines"),
                f("cta", "按钮文字"),
                f("href", "按钮链接"),
                f("featured", "推荐", "switch"),
            ]),
        ],
        "defaults": {
            "eyebrow": "Pricing",
            "title": "简单、透明的价格",
            "text": "",
            "items": [
                {"name": "个人", "price": "¥0", "period": "/ 月", "text": "先试试看", "features": "1 个站点\n基础组件\n本地导出", "cta": "免费开始", "href": "#contact", "featured": False},
                {"name": "专业", "price": "¥68", "period": "/ 月", "text": "给认真做事的人", "features": "无限站点\n全部组件与主题\n自定义域名", "cta": "选择专业版", "href": "#contact", "featured": True},
                {"name": "团队", "price": "¥198", "period": "/ 月", "text": "多人协作", "features": "5 个成员\n共享素材库\n优先支持", "cta": "联系我们", "href": "#contact", "featured": False},
            ],
        },
    },
    "testimonials": {
        "label": "用户评价",
        "group": "转化",
        "icon": "❝",
        "description": "引用真实评价，比自夸有效。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("items", "评价", "list", max=4, itemLabel="评价", fields=[
                f("quote", "内容", "textarea", rows=4),
                f("name", "姓名"),
                f("role", "身份"),
            ]),
        ],
        "defaults": {
            "eyebrow": "Voices",
            "title": "他们这样说",
            "items": [
                {"quote": "以前改一行文案要走一遍发布流程，现在直接在页面上改，改完就生效。", "name": "林一", "role": "独立设计师"},
                {"quote": "结构给得很稳，我只需要换掉图片和几段话，半小时就能交付客户。", "name": "陈默", "role": "品牌顾问"},
            ],
        },
    },
    "faq": {
        "label": "常见问题",
        "group": "转化",
        "icon": "？",
        "description": "提前回答犹豫点，减少无效咨询。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("items", "问答", "list", max=8, itemLabel="问答", fields=[
                f("q", "问题"),
                f("a", "回答", "textarea", rows=3),
            ]),
        ],
        "defaults": {
            "eyebrow": "FAQ",
            "title": "你可能想问",
            "items": [
                {"q": "需要会写代码吗？", "a": "不需要。需求和调整都用自然语言或鼠标完成，导出的文件是标准 HTML。"},
                {"q": "生成后还能大改吗？", "a": "可以。加删区块、换主题、改布局都在工作台里完成，也可以让 AI 重新组织内容。"},
                {"q": "能部署到自己的服务器吗？", "a": "能。导出后得到一个自包含的 HTML 文件，放到任何静态托管上即可。"},
            ],
        },
    },
    "cta": {
        "label": "行动号召",
        "group": "转化",
        "icon": "➜",
        "description": "页面结尾的最后一个推动。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题", "textarea", rows=2),
            f("text", "说明", "textarea", rows=2),
            f("actions", "按钮", "list", max=2, itemLabel="按钮", fields=ACTION_FIELDS),
            f("note", "小字"),
        ],
        "defaults": {
            "eyebrow": "",
            "title": "现在就把想法变成页面",
            "text": "先做一个首页，剩下的交给工作台。",
            "actions": [{"label": "开始", "href": "#contact", "kind": "primary"}],
            "note": "",
        },
    },
    "contact": {
        "label": "联系 / 表单",
        "group": "转化",
        "icon": "✉",
        "description": "邮箱、电话和一个简单的留言表单。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("text", "说明", "textarea", rows=3),
            f("email", "邮箱"),
            f("phone", "电话"),
            f("address", "地址"),
            f("button", "按钮文字"),
            f("success", "提交后提示"),
            f("action", "表单提交地址", placeholder="https://formspree.io/f/xxx"),
        ],
        "defaults": {
            "eyebrow": "Contact",
            "title": "聊聊你的项目",
            "text": "留下联系方式，或者直接写清楚需求，我们会尽快回复。",
            "email": "hello@example.com",
            "phone": "",
            "address": "",
            "button": "发送",
            "success": "已收到，我们会尽快联系你。",
            "action": "",
        },
    },
    "team": {
        "label": "团队成员",
        "group": "内容",
        "icon": "☺",
        "description": "两到四位成员，建立信任。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("items", "成员", "list", max=6, itemLabel="成员", fields=[
                f("name", "姓名"),
                f("role", "角色"),
                f("bio", "一句话", "textarea", rows=2),
                f("avatar", "头像", "image"),
            ]),
        ],
        "defaults": {
            "eyebrow": "Team",
            "title": "做事的人",
            "items": [
                {"name": "林一", "role": "主理人 / 设计", "bio": "十年品牌与界面设计，关注细节与节奏。", "avatar": ""},
                {"name": "陈默", "role": "开发", "bio": "把设计稿变成可维护的代码。", "avatar": ""},
            ],
        },
    },
    "text": {
        "label": "纯文字",
        "group": "内容",
        "icon": "¶",
        "description": "一段完整叙述，空行分段。",
        "fields": [
            f("eyebrow", "眉标"),
            f("title", "标题"),
            f("body", "正文", "textarea", rows=8, placeholder="空行分段"),
            f("align", "对齐", "select", options=["left", "center"]),
        ],
        "defaults": {
            "eyebrow": "About",
            "title": "一点背景",
            "body": "这里适合写一段完整的介绍：为什么做这件事、相信什么、怎么工作。\n\n不要太长，三段以内足够。",
            "align": "left",
        },
    },
}

SECTION_ORDER = [
    "hero", "blocks", "logos", "features", "imageText", "gallery", "stats",
    "steps", "pricing", "testimonials", "team", "faq", "text", "cta", "contact",
]

NAV_DEFAULTS = {
    "brand": "Studio",
    "links": [
        {"label": "能力", "href": "#features"},
        {"label": "作品", "href": "#work"},
        {"label": "价格", "href": "#pricing"},
    ],
    "cta": {"label": "开始", "href": "#contact"},
}

FOOTER_DEFAULTS = {
    "brand": "Studio",
    "tagline": "用对话把想法做成页面。",
    "links": [
        {"label": "邮箱", "href": "mailto:hello@example.com"},
        {"label": "GitHub", "href": "https://github.com"},
    ],
    "copyright": "© 2026 Studio. All rights reserved.",
}


def new_section(kind):
    """Return a fresh section of `kind` with a unique-ish id."""
    comp = COMPONENTS[kind]
    return {
        "id": "%s-%d" % (kind, int(__import__("time").time() * 1000) % 100000),
        "type": kind,
        "hidden": False,
        "props": _clone(comp["defaults"]),
    }


def _clone(obj):
    if isinstance(obj, dict):
        return {k: _clone(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clone(v) for v in obj]
    return obj


def public_schema(custom_elements=None):
    elements = [
        {"type": k, "label": v["label"], "icon": v["icon"], "description": v["description"],
         "fields": v["fields"], "defaults": v["defaults"]}
        for k, v in ELEMENTS.items()
    ]
    if custom_elements:
        elements += custom_elements
    return {
        "components": [
            {
                "type": kind,
                "label": COMPONENTS[kind]["label"],
                "group": COMPONENTS[kind]["group"],
                "icon": COMPONENTS[kind]["icon"],
                "description": COMPONENTS[kind]["description"],
                "fields": COMPONENTS[kind]["fields"],
                "defaults": COMPONENTS[kind]["defaults"],
            }
            for kind in SECTION_ORDER
        ],
        "presets": [
            {"key": k, "label": v["label"], "description": v["description"], "theme": v["theme"]}
            for k, v in PRESETS.items()
        ],
        "fonts": [{"key": k, "label": v["label"], "stack": v["stack"]} for k, v in FONTS.items()],
        "styles": STYLES,
        "elements": elements,
        "navDefaults": NAV_DEFAULTS,
        "footerDefaults": FOOTER_DEFAULTS,
    }


def new_page(slug, name, sections=None, in_nav=True, is_home=False):
    return {
        "id": slug,
        "name": name,
        "file": "index.html" if is_home else "%s.html" % slug,
        "inNav": in_nav,
        "sections": sections or [],
    }
