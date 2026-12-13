# -*- coding: utf-8 -*-
"""Render a site.json model into a single, self-contained HTML page.

The output has no build step, no runtime framework and no external requests.
Every text block carries a `data-field` path so the workbench can edit it in
place; every section carries a `data-section` id so the canvas can select it.
"""

import json
import os
import re
from html import escape

from .schema import COMPONENTS, FONTS, PRESETS, _clone, normalize_style

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _rgb(color):
    m = _HEX.match((color or "").strip())
    if not m:
        return (17, 17, 17)
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def on_color(bg):
    r, g, b = _rgb(bg)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    return "#0b0d12" if lum > 0.58 else "#ffffff"


def _esc(value):
    return escape(str(value if value is not None else ""), quote=True)


def _attr(value):
    return escape(str(value if value is not None else ""), quote=True)


def _lines(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [ln.strip() for ln in str(value or "").splitlines() if ln.strip()]


def _br(value):
    return "<br>".join(_esc(x) for x in str(value or "").split("\n"))


def _field(path, value, tag="p", cls="", extra=""):
    return '<%s class="%s" data-field="%s"%s>%s</%s>' % (
        tag, cls, path, extra, _br(value), tag
    )


def _img(src, alt="", cls="", extra=""):
    if not src:
        return ""
    return '<img class="%s" src="%s" alt="%s" loading="lazy"%s>' % (
        cls, _attr(src), _attr(alt), extra
    )


def _placeholder(label, cls=""):
    return '<div class="ph %s"><span>%s</span></div>' % (cls, _esc(label or "Image"))


def _actions(actions, base, limit=3):
    out = []
    for i, act in enumerate((actions or [])[:limit]):
        kind = act.get("kind") or "primary"
        out.append(
            '<a class="btn %s" href="%s" data-field="%s.%d.label">%s</a>'
            % (kind, _attr(act.get("href") or "#"), base, i, _esc(act.get("label") or "按钮"))
        )
    return '<div class="actions">%s</div>' % "".join(out)




# ---------------------------------------------------------------------------
# Pages, actions, custom elements
# ---------------------------------------------------------------------------

def _page_href(page):
    return page.get("file") or "index.html"


def resolve_action(action, site):
    if not isinstance(action, dict):
        return ""
    kind = action.get("type") or "none"
    val = str(action.get("value") or "").strip()
    if kind == "page":
        pid = val or str(action.get("page") or "")
        for page in site.get("pages") or []:
            if page.get("id") == pid:
                return _page_href(page)
        return ""
    if kind == "anchor":
        return "#" + val.lstrip("#") if val else ""
    if kind == "url":
        if not val:
            return ""
        if not re.match(r"^(https?://|mailto:|tel:|/)", val):
            val = "https://" + val
        return val
    if kind == "email":
        return "mailto:" + val if val else ""
    if kind == "tel":
        return "tel:" + re.sub(r"[^0-9+]", "", val) if val else ""
    return ""


def _link_attr(action, site):
    if not isinstance(action, dict) or (action.get("type") or "none") == "none":
        return ""
    href = resolve_action(action, site)
    if not href:
        return ""
    target = ' target="_blank" rel="noopener"' if action.get("newTab") else ""
    return ' href="%s"%s' % (_attr(href), target)


def _custom_map(elements):
    return {str(e.get("type")): e for e in (elements or []) if e.get("type")}


def render_custom(it, path, meta, ctx):
    html = str(meta.get("html") or "")
    if not html.strip():
        return ""
    for fld in meta.get("fields") or []:
        key = fld.get("key")
        if not key:
            continue
        val = it.get(key, fld.get("default", ""))
        if isinstance(val, list):
            val = "\n".join(str(x) for x in val)
        html = html.replace("{{%s}}" % key, _esc(val))
    html = re.sub(r"\{\{[a-zA-Z0-9_\-]+\}\}", "", html)
    css = str(meta.get("css") or "")
    if css and ctx is not None:
        ctx.setdefault("custom_css", []).append(css)
    return html

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

def normalize(site):
    """Fill missing theme/global fields and migrate legacy single-page sites."""
    site = _clone(site or {})
    site.setdefault("meta", {})
    defs = PRESETS["minimal"]["theme"]
    theme = site.get("theme") or {}
    palette = dict(defs["palette"])
    palette.update(theme.get("palette") or {})
    fonts = {"display": "grotesk", "body": "system"}
    fonts.update(theme.get("fonts") or {})
    site["theme"] = {
        "mode": theme.get("mode") or "light",
        "style": normalize_style(theme.get("style")),
        "palette": palette,
        "fonts": fonts,
        "radius": theme.get("radius", defs["radius"]),
        "maxWidth": theme.get("maxWidth", defs["maxWidth"]),
        "density": theme.get("density", defs["density"]),
    }
    if not site.get("nav"):
        site["nav"] = {"brand": site["meta"].get("title", "Site"), "links": [], "cta": None}
    if not site.get("footer"):
        site["footer"] = {}

    pages = site.get("pages")
    if not isinstance(pages, list) or not pages:
        pages = [{"id": "home", "name": "首页", "file": "index.html", "inNav": False,
                  "sections": site.get("sections") or []}]
    used_files = set()
    for i, page in enumerate(pages):
        page.setdefault("id", "page-%d" % (i + 1))
        page.setdefault("name", "页面 %d" % (i + 1))
        page.setdefault("inNav", False)
        page.setdefault("sections", [])
        if i == 0:
            page["file"] = "index.html"
        else:
            fname = str(page.get("file") or ("%s.html" % page["id"]))
            if not fname.endswith(".html"):
                fname += ".html"
            if fname in used_files or fname == "index.html":
                fname = "%s-%d.html" % (page["id"], i + 1)
            page["file"] = fname
        used_files.add(page["file"])
        for idx, sec in enumerate(page["sections"]):
            sec.setdefault("id", "sec-%s-%d" % (page["id"], idx))
            sec.setdefault("hidden", False)
            if sec.get("type") in COMPONENTS:
                base = _clone(COMPONENTS[sec["type"]]["defaults"])
                base.update(sec.get("props") or {})
                sec["props"] = base
            elif not isinstance(sec.get("props"), dict):
                sec["props"] = {}
    site["pages"] = pages
    site.pop("sections", None)
    return site


def _page_by_id(site, page_id):
    for page in site["pages"]:
        if page["id"] == page_id:
            return page
    return site["pages"][0]


def _href_for_link(link, site, current=None):
    if isinstance(link, dict) and link.get("page"):
        for page in site["pages"]:
            if page["id"] == link["page"]:
                href = link.get("href") or ""
                if href.startswith("#"):
                    if current and current["id"] == page["id"]:
                        return href
                    return _page_href(page) + href
                return _page_href(page)
        return "#"
    return link.get("href") or "#"


def _font(key, fallback):
    return FONTS.get(key or fallback, FONTS[fallback])["stack"]


def theme_css(theme):
    p = theme["palette"]
    radius = int(theme.get("radius") or 14)
    maxw = int(theme.get("maxWidth") or 1120)
    density = theme.get("density") or "comfortable"
    space = {"compact": 64, "comfortable": 96, "airy": 128}.get(density, 96)
    return {
        "--bg": p["bg"],
        "--surface": p["surface"],
        "--ink": p["ink"],
        "--muted": p["muted"],
        "--primary": p["primary"],
        "--primary-ink": on_color(p["primary"]),
        "--accent": p["accent"],
        "--border": p["border"],
        "--r": "%dpx" % radius,
        "--maxw": "%dpx" % maxw,
        "--space": "%dpx" % space,
        "--font-display": _font(theme["fonts"].get("display"), "grotesk"),
        "--font-body": _font(theme["fonts"].get("body"), "system"),
    }


BASE_CSS = """
*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font-body);
  font-size:16.5px;line-height:1.65;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;
  overflow-x:clip}
img{max-width:100%;display:block}
a{color:inherit;text-decoration:none}
button,input,textarea{font:inherit;color:inherit}
::selection{background:var(--accent);color:var(--bg)}
.wrap{width:min(var(--maxw),100% - 44px);margin-inline:auto}
.sec{padding-block:var(--space);position:relative}
.sec+.sec{border-top:0}
.eyebrow{display:flex;align-items:center;gap:10px;margin:0 0 18px;
  font-family:var(--font-body);font-size:12px;font-weight:600;letter-spacing:.18em;
  text-transform:uppercase;color:var(--muted)}
.eyebrow::before{content:"";width:22px;height:1px;background:var(--accent)}
h1,h2,h3,h4{font-family:var(--font-display);font-weight:600;letter-spacing:-.022em;margin:0;text-wrap:balance}
h2{font-size:clamp(1.8rem,3.4vw,2.7rem);line-height:1.12}
h3{font-size:1.12rem;line-height:1.35;letter-spacing:-.01em}
p{margin:0}
.lede{color:var(--muted);font-size:1.06rem;max-width:60ch;margin-top:18px}
.sec-head{max-width:64ch;margin-bottom:44px}
.sec-head h2{max-width:28ch}
.sec-head .lede{margin-top:14px}
.actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:32px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;
  padding:11px 20px;border-radius:calc(var(--r) * .75);font-size:.94rem;font-weight:500;
  border:1px solid transparent;transition:transform .18s ease,opacity .18s ease,background .18s ease;white-space:nowrap}
.btn:hover{transform:translateY(-1px)}
.btn.primary{background:var(--primary);color:var(--primary-ink);border-color:var(--primary)}
.btn.ghost{border-color:var(--border);color:var(--ink);background:transparent}
.btn.ghost:hover{border-color:var(--muted)}
.btn.link{padding-inline:0;color:var(--ink);border-bottom:1px solid var(--border);border-radius:0}
.note{color:var(--muted);font-size:.82rem;margin-top:14px}

/* nav */
.nav{position:sticky;top:0;z-index:40;background:color-mix(in srgb,var(--bg) 88%,transparent);
  backdrop-filter:blur(14px);border-bottom:1px solid var(--border)}
.nav-in{display:flex;align-items:center;justify-content:space-between;gap:24px;height:68px}
.brand{display:flex;align-items:center;gap:9px;font-family:var(--font-display);font-weight:600;
  font-size:1.02rem;letter-spacing:-.02em}
.brand i{width:9px;height:9px;border-radius:50%;background:var(--accent);display:inline-block}
.nav-links{display:flex;gap:28px;font-size:.9rem;color:var(--muted)}
.nav-links a:hover{color:var(--ink)}
.nav-cta{display:inline-flex;padding:8px 16px;border-radius:calc(var(--r) * .7);
  background:var(--ink);color:var(--bg);font-size:.86rem;font-weight:500}

/* hero */
.hero{padding-top:calc(var(--space) * .85);padding-bottom:calc(var(--space) * .95)}
.hero-grid{display:grid;grid-template-columns:1.06fr .94fr;gap:56px;align-items:center}
.hero.center .hero-grid{grid-template-columns:1fr;text-align:center;max-width:880px}
.hero.center .eyebrow{justify-content:center}
.hero.center .actions{justify-content:center}
.hero.center .lede{margin-inline:auto}
.hero h1{font-size:clamp(2.5rem,5.1vw,4.35rem);line-height:1.03;letter-spacing:-.038em}
.hero.center h1{font-size:clamp(2.6rem,5.6vw,4.8rem)}
.hero.center .hero-copy{text-align:center;margin-inline:auto}
.hero.center .eyebrow{justify-content:center}
.hero.center .lede{margin-inline:auto}
.hero.center .actions{justify-content:center}
.hero.center .note{text-align:center}
.hero .lede{font-size:1.12rem}
.hero-visual{position:relative}
.hero-visual::before{content:"";position:absolute;inset:8% -6% -8% 6%;border-radius:calc(var(--r) * 2);
  background:radial-gradient(60% 60% at 70% 30%,color-mix(in srgb,var(--accent) 34%,transparent),transparent 70%);
  filter:blur(6px);z-index:0}
.shot{position:relative;z-index:1;width:100%;border-radius:calc(var(--r) * 1.2);
  border:1px solid var(--border);object-fit:cover;aspect-ratio:4/3;background:var(--surface)}
.mock{position:relative;z-index:1;border-radius:calc(var(--r) * 1.2);background:var(--surface);
  border:1px solid var(--border);box-shadow:0 30px 60px -30px rgba(10,10,20,.35);overflow:hidden}
.mock-bar{display:flex;align-items:center;gap:6px;padding:11px 14px;border-bottom:1px solid var(--border);
  background:color-mix(in srgb,var(--surface) 88%,var(--bg))}
.mock-bar span{width:7px;height:7px;border-radius:50%;background:var(--border)}
.mock-bar em{margin-left:8px;font-style:normal;font-size:10px;letter-spacing:.06em;
  color:var(--muted);font-family:var(--font-body)}
.mock-body{padding:26px 24px 24px;display:grid;gap:14px}
.mock-body b{display:block;height:14px;width:62%;border-radius:3px;background:var(--ink);opacity:.9}
.mock-body i{display:block;height:7px;border-radius:3px;background:var(--muted);opacity:.35}
.mock-body i:nth-child(2){width:78%}
.mock-body i:nth-child(3){width:52%}
.mock-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:6px}
.mock-grid u{display:block;aspect-ratio:1.5;border-radius:6px;text-decoration:none;
  background:linear-gradient(135deg,color-mix(in srgb,var(--accent) 26%,var(--surface)),var(--surface));
  border:1px solid var(--border)}

/* logos */
.logos{padding-block:calc(var(--space) * .55)}
.logos p{font-size:.76rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:18px}
.logo-row{display:flex;flex-wrap:wrap;gap:18px 42px;align-items:center;
  font-family:var(--font-display);font-size:1.05rem;color:var(--muted);opacity:.9}
.logo-row span{letter-spacing:-.01em}

/* features */
.features-grid{display:grid;grid-template-columns:repeat(var(--cols,3),1fr);gap:16px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:calc(var(--r) * 1.15);
  padding:26px 24px}
.card .ico{display:inline-flex;align-items:center;justify-content:center;width:38px;height:38px;
  border-radius:calc(var(--r) * .7);background:color-mix(in srgb,var(--accent) 22%,var(--surface));
  color:var(--ink);font-size:15px;margin-bottom:18px}
.card h3{margin-bottom:8px}
.card p{color:var(--muted);font-size:.92rem}

/* image text */
.split{display:grid;grid-template-columns:1fr 1fr;gap:64px;align-items:center}
.split.rev .split-media{order:-1}
.split-media .shot,.split-media .ph{aspect-ratio:5/4;width:100%;border-radius:calc(var(--r) * 1.2)}
.split-body h2{margin-bottom:18px}
.split-body .lede{margin-top:0}
.bullets{list-style:none;padding:0;margin:24px 0 0;display:grid;gap:10px}
.bullets li{position:relative;padding-left:24px;font-size:.95rem}
.bullets li::before{content:"";position:absolute;left:0;top:.62em;width:12px;height:1px;background:var(--accent)}
.ph{display:flex;align-items:center;justify-content:center;border:1px solid var(--border);
  border-radius:calc(var(--r) * 1.1);
  background:
    radial-gradient(120% 120% at 18% 8%,color-mix(in srgb,var(--accent) 22%,var(--surface)),var(--surface) 62%),
    var(--surface);
  color:var(--muted);font-size:.78rem;letter-spacing:.08em;text-transform:uppercase}
.ph span{padding:6px 10px;background:var(--surface);border-radius:4px;border:1px solid var(--border)}

/* gallery */
.gal{display:grid;grid-template-columns:repeat(var(--cols,3),1fr);gap:14px}
.gal a{display:block}
.gal .shot{aspect-ratio:4/3;border-radius:calc(var(--r) * .9);transition:transform .25s ease}
.gal a:hover .shot{transform:translateY(-2px)}
.gal .ph{aspect-ratio:4/3}
.gal-cap{display:flex;justify-content:space-between;gap:12px;margin-top:10px;font-size:.86rem}
.gal-cap b{font-weight:500}
.gal-cap span{color:var(--muted);font-size:.8rem}

/* stats */
.stats{display:grid;grid-template-columns:repeat(var(--cols,3),1fr);gap:24px}
.stat b{display:block;font-family:var(--font-display);font-size:clamp(2.2rem,4vw,3.2rem);
  line-height:1;letter-spacing:-.04em}
.stat span{display:block;margin-top:10px;color:var(--muted);font-size:.88rem}
.stat{border-top:1px solid var(--border);padding-top:22px}

/* steps */
.steps{display:grid;grid-template-columns:repeat(var(--cols,3),1fr);gap:18px;counter-reset:s}
.step{counter-increment:s;padding:26px 24px;border:1px solid var(--border);
  border-radius:calc(var(--r) * 1.15);background:var(--surface)}
.step::before{content:"0" counter(s);font-family:var(--font-display);font-size:.78rem;
  letter-spacing:.1em;color:var(--accent)}
.step h3{margin:14px 0 8px}
.step p{color:var(--muted);font-size:.9rem}

/* pricing */
.plans{display:grid;grid-template-columns:repeat(var(--cols,3),1fr);gap:16px;align-items:stretch}
.plan{display:flex;flex-direction:column;background:var(--surface);border:1px solid var(--border);
  border-radius:calc(var(--r) * 1.2);padding:28px 24px;position:relative}
.plan.hot{border-color:var(--primary);box-shadow:0 18px 40px -30px rgba(0,0,0,.5)}
.plan.hot .tag{position:absolute;top:-11px;right:20px;background:var(--accent);color:var(--bg);
  font-size:.68rem;letter-spacing:.08em;padding:4px 9px;border-radius:99px}
.plan h3{font-size:1rem}
.plan .price{font-family:var(--font-display);font-size:2.3rem;line-height:1;margin:16px 0 4px;
  letter-spacing:-.04em}
.plan .price em{font-style:normal;font-size:.78rem;color:var(--muted);margin-left:4px}
.plan .sub{color:var(--muted);font-size:.86rem;min-height:1.4em}
.plan ul{list-style:none;margin:20px 0 26px;padding:0;display:grid;gap:9px;font-size:.9rem;flex:1}
.plan li{position:relative;padding-left:20px;color:var(--ink)}
.plan li::before{content:"✓";position:absolute;left:0;color:var(--accent);font-size:.8rem}
.plan .btn{width:100%}

/* testimonials */
.quotes{display:grid;grid-template-columns:repeat(var(--cols,2),1fr);gap:16px}
.quote{background:var(--surface);border:1px solid var(--border);border-radius:calc(var(--r) * 1.15);
  padding:28px 26px;display:flex;flex-direction:column;gap:18px}
.quote blockquote{margin:0;font-size:1.02rem;line-height:1.6}
.quote blockquote::before{content:"“";display:block;font-family:var(--font-display);
  font-size:2.4rem;line-height:.4;color:var(--accent);margin-bottom:10px}
.who{display:flex;align-items:center;gap:10px;font-size:.85rem}
.who i{width:30px;height:30px;border-radius:50%;background:color-mix(in srgb,var(--accent) 24%,var(--surface));
  display:inline-flex;align-items:center;justify-content:center;font-style:normal;font-size:.7rem;color:var(--ink)}
.who span{color:var(--muted)}

/* team */
.team-grid{display:grid;grid-template-columns:repeat(var(--cols,2),1fr);gap:18px}
.member{display:flex;gap:16px;align-items:flex-start;padding:24px;border:1px solid var(--border);
  border-radius:calc(var(--r) * 1.1);background:var(--surface)}
.member img{width:56px;height:56px;border-radius:50%;object-fit:cover;flex:none}
.member .ava{width:56px;height:56px;border-radius:50%;flex:none;display:flex;align-items:center;
  justify-content:center;background:color-mix(in srgb,var(--accent) 24%,var(--surface));
  font-family:var(--font-display)}
.member h3{font-size:1rem}
.member .role{color:var(--muted);font-size:.8rem;margin:2px 0 8px}
.member p{font-size:.88rem;color:var(--muted)}

/* faq */
.faqs{max-width:820px}
.faqs details{border-bottom:1px solid var(--border);padding:20px 0}
.faqs summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;gap:18px;
  font-family:var(--font-display);font-size:1.02rem;letter-spacing:-.01em}
.faqs summary::-webkit-details-marker{display:none}
.faqs summary::after{content:"+";color:var(--muted);font-family:var(--font-body);font-size:1.1rem}
.faqs details[open] summary::after{content:"–"}
.faqs details p{margin-top:12px;color:var(--muted);font-size:.94rem;max-width:70ch}

/* cta */
.cta-panel{border-radius:calc(var(--r) * 2);padding:clamp(40px,7vw,84px) 32px;text-align:center;
  border:1px solid var(--border);
  background:
    radial-gradient(80% 120% at 15% 0%,color-mix(in srgb,var(--accent) 26%,transparent),transparent 60%),
    radial-gradient(70% 120% at 90% 100%,color-mix(in srgb,var(--primary) 16%,transparent),transparent 60%),
    var(--surface)}
.cta-panel h2{font-size:clamp(2rem,4.2vw,3.2rem);line-height:1.05;margin-inline:auto;max-width:22ch}
.cta-panel .lede{margin:16px auto 0}
.cta-panel .actions{justify-content:center}

/* contact */
.contact-grid{display:grid;grid-template-columns:.9fr 1.1fr;gap:64px}
.info{display:grid;gap:14px;margin-top:28px;font-size:.92rem}
.info div{display:grid;gap:2px;padding-top:12px;border-top:1px solid var(--border)}
.info b{font-weight:500;font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.form{display:grid;gap:12px;background:var(--surface);border:1px solid var(--border);
  border-radius:calc(var(--r) * 1.3);padding:28px}
.field{display:grid;gap:6px}
.field label{font-size:.74rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.field input,.field textarea{background:var(--bg);border:1px solid var(--border);border-radius:calc(var(--r) * .6);
  padding:11px 13px;font-size:.94rem;outline:none;width:100%;transition:border-color .15s}
.field input:focus,.field textarea:focus{border-color:var(--primary)}
.field textarea{min-height:110px;resize:vertical}
.form .btn{margin-top:6px;justify-self:start;cursor:pointer}
.form .ok{font-size:.85rem;color:var(--accent);display:none}
.form.sent .ok{display:block}

/* text */
.prose{max-width:68ch}
.prose.center{margin-inline:auto;text-align:center}
.prose p+p{margin-top:18px}

/* footer */
footer{border-top:1px solid var(--border);padding-block:52px 40px;font-size:.86rem;color:var(--muted)}
.foot-top{display:flex;justify-content:space-between;gap:40px;flex-wrap:wrap;margin-bottom:36px}
.foot-brand{max-width:34ch}
.foot-brand b{display:flex;align-items:center;gap:8px;font-family:var(--font-display);
  color:var(--ink);font-size:1rem;margin-bottom:8px}
.foot-brand b i{width:8px;height:8px;border-radius:50%;background:var(--accent)}
.foot-links{display:flex;gap:26px;flex-wrap:wrap}
.foot-links a:hover{color:var(--ink)}
.foot-bot{display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;
  padding-top:22px;border-top:1px solid var(--border);font-size:.78rem}


/* blocks — manual builder elements */
.blocks{display:flex;flex-direction:column;gap:var(--gap,16px)}
.blocks[data-layout="row"]{flex-direction:row;flex-wrap:wrap;align-items:flex-end}
.blocks[data-layout="row"]>.el{flex:1 1 220px}
.blocks[data-layout="grid-2"],.blocks[data-layout="grid-3"]{display:grid}
.blocks[data-layout="grid-2"]{grid-template-columns:repeat(2,minmax(0,1fr))}
.blocks[data-layout="grid-3"]{grid-template-columns:repeat(3,minmax(0,1fr))}
.el{min-width:0;text-align:left;position:relative}
.el[style*="font-family"] *{font-family:inherit}
.el[style*="font-size"] *{font-size:inherit!important}
.el[data-align="center"]{text-align:center}
.el[data-align="right"]{text-align:right}
.el[data-span="full"]{grid-column:1/-1}
.el[data-span="2"]{grid-column:span 2}
.el-h{font-size:clamp(1.55rem,2.7vw,2.15rem);line-height:1.14;letter-spacing:-.025em;
  font-family:var(--font-display);font-weight:600;margin:0}
h2.el-h[data-level="h3"]{font-size:clamp(1.3rem,2.1vw,1.65rem)}
h2.el-h[data-level="h4"]{font-size:1.12rem;letter-spacing:-.01em}
.el-p{margin:0;color:var(--muted);font-size:.98rem;line-height:1.7;max-width:70ch}
.el[data-align="center"] .el-p{margin-inline:auto}
.el[data-size="lg"] .el-p{font-size:1.08rem;color:var(--ink)}
.el[data-size="sm"] .el-p{font-size:.88rem}
.el-fig{margin:0}
.el-img{width:100%;object-fit:cover;border:1px solid var(--border);
  border-radius:var(--img-r,var(--r));display:block;background:var(--surface)}
.el[data-ratio="1/1"] .el-img{aspect-ratio:1/1}
.el[data-ratio="4/3"] .el-img{aspect-ratio:4/3}
.el[data-ratio="16/9"] .el-img{aspect-ratio:16/9}
.el[data-ratio="3/2"] .el-img{aspect-ratio:3/2}
.el-fig .ph{aspect-ratio:4/3}
.el[data-ratio="1/1"] .ph{aspect-ratio:1/1}
.el[data-ratio="16/9"] .ph{aspect-ratio:16/9}
.el[data-ratio="3/2"] .ph{aspect-ratio:3/2}
.el[data-ratio="4/3"] .ph{aspect-ratio:4/3}
.el[data-ratio="auto"] .ph{aspect-ratio:auto;min-height:200px}
.el-fig figcaption{margin-top:8px;font-size:.78rem;color:var(--muted)}
.el-actions{display:flex;flex-wrap:wrap;gap:10px}
.el[data-align="center"] .el-actions{justify-content:center}
.el[data-align="right"] .el-actions{justify-content:flex-end}
.el-actions .btn[data-size="sm"]{padding:8px 14px;font-size:.84rem}
.el-actions .btn[data-size="lg"]{padding:13px 24px;font-size:1rem}
.el-field{display:grid;gap:6px;max-width:520px}
.el[data-align="center"] .el-field{margin-inline:auto}
.el-label{font-size:.72rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.el-field input,.el-field textarea,.el-field select{width:100%;background:var(--bg);
  border:1px solid var(--border);border-radius:calc(var(--r) * .6);padding:10px 12px;
  font-size:.94rem;outline:none;color:var(--ink);transition:border-color .15s}
.el-field input:focus,.el-field textarea:focus,.el-field select:focus{border-color:var(--primary)}
.el-field textarea{resize:vertical;min-height:96px}
.el-help{font-size:.75rem;color:var(--muted);line-height:1.5}
.el-range-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.el-range output{font-family:var(--font-display);font-size:1rem;color:var(--ink)}
.el-range input[type="range"]{width:100%;accent-color:var(--primary);background:transparent;
  border:0;padding:0;height:22px}
.el-check{display:flex;align-items:flex-start;gap:10px;font-size:.92rem;line-height:1.5}
.el-check input{width:16px;height:16px;margin-top:3px;accent-color:var(--primary);flex:none}
.el-hr{border:0;border-top:1px solid var(--border);width:100%;margin:0}
.el-spacer{width:100%}

@media (max-width:960px){
  .hero-grid,.split,.contact-grid{grid-template-columns:1fr;gap:36px}
  .split.rev .split-media{order:0}
  .hero-visual{max-width:560px}
  .features-grid,.gal{--cols:2!important}
  .plans{--cols:1!important}
  .quotes,.team-grid{--cols:1!important}
  .steps,.stats{--cols:2!important}
  .blocks[data-layout="grid-2"],.blocks[data-layout="grid-3"]{grid-template-columns:1fr}
  .el[data-span="2"]{grid-column:auto}
  .nav-links{display:none}
}
@media (max-width:620px){
  .wrap{width:calc(100% - 36px)}
  .hero h1,.hero.center h1{font-size:clamp(1.95rem,8.3vw,2.45rem)}
  .sec-head h2,.cta-panel h2{font-size:clamp(1.5rem,6.6vw,1.9rem)}
  .features-grid,.gal,.steps,.stats{--cols:1!important}
  .sec-head{margin-bottom:30px}
  .hero{padding-top:calc(var(--space) * .55)}
  .foot-top{flex-direction:column;gap:24px}
}
@media (prefers-reduced-motion:reduce){
  html{scroll-behavior:auto}
  *{transition:none!important;animation:none!important}
}
"""

# ---------------------------------------------------------------------------
# "Premium" visual language (restrained, high-end). Numbers and rationale live
# in references/premium-design.md. Only applied when theme.style == "premium".
# ---------------------------------------------------------------------------

PREMIUM_CSS = """
/* Type: 17pt body / 22pt leading (HIG Large), SF Pro first in the stack */
html[data-style="premium"] body{font-size:17px;line-height:1.47;letter-spacing:-.006em}
html[data-style="premium"] .wrap{width:min(var(--maxw),100% - 48px);padding-inline:max(0px,env(safe-area-inset-left))}
html[data-style="premium"] h1,html[data-style="premium"] h2,
html[data-style="premium"] h3,html[data-style="premium"] h4{
  font-weight:600;letter-spacing:-.017em;font-variant-ligatures:common-ligatures}
html[data-style="premium"] h2{font-size:clamp(1.95rem,3.2vw,2.65rem);line-height:1.08}
html[data-style="premium"] h3{font-size:1.18rem;line-height:1.3;letter-spacing:-.01em}
html[data-style="premium"] .hero h1{font-size:clamp(2.6rem,5.6vw,4.55rem);line-height:1.05;letter-spacing:-.028em}
html[data-style="premium"] .hero.center h1{font-size:clamp(2.7rem,6vw,5rem)}
html[data-style="premium"] .lede{font-size:1.18rem;line-height:1.42;color:var(--muted);letter-spacing:-.01em}
html[data-style="premium"] .sec-head{margin-bottom:56px;max-width:58ch}

/* Eyebrow: sentence case, no uppercase tracking (short labels, not kickers) */
html[data-style="premium"] .eyebrow{text-transform:none;letter-spacing:-.005em;font-size:13px;
  font-weight:500;color:var(--muted);margin-bottom:16px}
html[data-style="premium"] .eyebrow::before{display:none}
html[data-style="premium"] .logos{text-align:center}
html[data-style="premium"] .logo-row{justify-content:center;gap:40px}
html[data-style="premium"] .stats{text-align:center}
html[data-style="premium"] .foot-top{gap:40px}

/* Buttons: 44x44pt minimum hit region, fully rounded capsule */
html[data-style="premium"] .btn{min-height:44px;padding:0 22px;border-radius:980px;
  font-size:17px;font-weight:400;letter-spacing:-.01em;transition:background .18s ease,opacity .18s ease}
html[data-style="premium"] .btn:hover{transform:none}
html[data-style="premium"] .btn.primary{background:var(--primary);border-color:var(--primary)}
html[data-style="premium"] .btn.primary:hover{background:color-mix(in srgb,var(--primary) 86%,#000)}
html[data-style="premium"] .btn.ghost{border-color:var(--border);background:transparent}
html[data-style="premium"] .btn.ghost:hover{border-color:var(--muted);background:color-mix(in srgb,var(--surface) 60%,transparent)}
html[data-style="premium"] .btn.link{border-bottom:0;color:var(--primary);padding-inline:0;min-height:auto}
html[data-style="premium"] .actions{gap:12px;margin-top:36px}

/* Navigation: translucent bar, 48px tall, 12px links */
html[data-style="premium"] .nav{background:color-mix(in srgb,var(--bg) 82%,transparent);
  backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);
  border-bottom:1px solid color-mix(in srgb,var(--border) 55%,transparent)}
html[data-style="premium"] .nav-in{height:48px;gap:20px}
html[data-style="premium"] .brand{font-size:15px;font-weight:500;letter-spacing:-.01em}
html[data-style="premium"] .brand i{width:8px;height:8px}
html[data-style="premium"] .nav-links{gap:24px;font-size:12px;color:var(--ink);opacity:.82}
html[data-style="premium"] .nav-links a:hover{opacity:1;color:var(--primary)}
html[data-style="premium"] .nav-cta{min-height:28px;padding:0 14px;border-radius:980px;
  background:var(--primary);color:var(--primary-ink);font-size:12px;font-weight:500}

/* Surfaces: 20px continuous-feel corners, hairline separators, no heavy outlines */
html[data-style="premium"] .card,html[data-style="premium"] .plan,
html[data-style="premium"] .quote,html[data-style="premium"] .member,
html[data-style="premium"] .stat,html[data-style="premium"] .mock,
html[data-style="premium"] .cta-panel,html[data-style="premium"] .faq{
  border-radius:20px;border-color:color-mix(in srgb,var(--border) 70%,transparent);
  box-shadow:0 1px 2px rgba(0,0,0,.04)}
html[data-style="premium"] .plan.hot{box-shadow:0 12px 32px -18px rgba(0,0,0,.28)}
html[data-style="premium"] .shot,html[data-style="premium"] .el-img,
html[data-style="premium"] .split-media{border-radius:18px;border-color:transparent}
html[data-style="premium"] .ph{border-radius:18px;border-style:solid;
  background:linear-gradient(180deg,color-mix(in srgb,var(--surface) 92%,var(--bg)),var(--surface))}

/* Numerals align (HIG charts): tabular figures for prices and stats */
html[data-style="premium"] .price,html[data-style="premium"] .stat b,
html[data-style="premium"] .stats b{font-variant-numeric:tabular-nums;letter-spacing:-.02em;font-weight:600}

/* Controls: 44px targets, 12px radius, system fill background */
html[data-style="premium"] .el-field input,html[data-style="premium"] .el-field textarea,
html[data-style="premium"] .el-field select{min-height:44px;border-radius:12px;
  background:var(--surface);border-color:color-mix(in srgb,var(--border) 60%,transparent);
  padding:11px 14px;font-size:17px}
html[data-style="premium"] .el-field textarea{min-height:110px}
html[data-style="premium"] .el-label{text-transform:none;letter-spacing:-.005em;font-size:13px;
  color:var(--muted);font-weight:400}
html[data-style="premium"] .el-range input[type="range"]{height:44px;accent-color:var(--primary)}
html[data-style="premium"] .el-check input{width:22px;height:22px;border-radius:6px}
html[data-style="premium"] .el-check{font-size:17px;line-height:1.4}
html[data-style="premium"] .el-help{font-size:13px;line-height:1.4}
html[data-style="premium"] .form input,html[data-style="premium"] .form textarea,
html[data-style="premium"] .form select,html[data-style="premium"] .form button{
  min-height:44px;border-radius:12px;font-size:17px}

/* Footer: small grey type on the secondary background, hairline rules */
html[data-style="premium"] footer{background:var(--surface);
  border-top:1px solid color-mix(in srgb,var(--border) 60%,transparent)}
html[data-style="premium"] .foot-brand b{font-size:14px;font-weight:500}
html[data-style="premium"] .foot-brand p,html[data-style="premium"] .foot-links,
html[data-style="premium"] .foot-bot{font-size:12px;line-height:1.5}
html[data-style="premium"] .foot-bot{border-top:1px solid color-mix(in srgb,var(--border) 55%,transparent)}

/* Focus: visible 3px ring, never removed (HIG accessibility) */
html[data-style="premium"] a:focus-visible,html[data-style="premium"] button:focus-visible,
html[data-style="premium"] input:focus-visible,html[data-style="premium"] select:focus-visible,
html[data-style="premium"] textarea:focus-visible{
  outline:3px solid color-mix(in srgb,var(--primary) 55%,transparent);outline-offset:2px;border-radius:6px}
html[data-style="premium"] ::selection{background:color-mix(in srgb,var(--primary) 24%,transparent);color:var(--ink)}

/* HIG settings we can honour on the web */
@media (prefers-reduced-transparency:reduce){
  html[data-style="premium"] .nav{background:var(--bg);backdrop-filter:none;-webkit-backdrop-filter:none}
}
@media (prefers-contrast:more){
  html[data-style="premium"]{--border:#000000}
  html[data-style="premium"][data-mode="dark"]{--border:#8e8e93}
  html[data-style="premium"] .nav{border-bottom-width:2px}
}
@media (max-width:620px){
  html[data-style="premium"] body{font-size:17px}
  html[data-style="premium"] .hero h1,html[data-style="premium"] .hero.center h1{font-size:clamp(2.1rem,8.6vw,2.7rem)}
  html[data-style="premium"] .lede{font-size:1.06rem}
  html[data-style="premium"] .wrap{width:calc(100% - 40px)}
}
"""


# ---------------------------------------------------------------------------
# Section renderers
# ---------------------------------------------------------------------------

def _section_head(p, path="props"):
    parts = []
    if p.get("eyebrow"):
        parts.append(_field(path + ".eyebrow", p["eyebrow"], "p", "eyebrow"))
    if p.get("title"):
        parts.append(_field(path + ".title", p["title"], "h2"))
    if p.get("text"):
        parts.append(_field(path + ".text", p["text"], "p", "lede"))
    return '<div class="sec-head">%s</div>' % "".join(parts)


def r_hero(p, path, ctx=None):
    visual = p.get("visual") or "none"
    media = ""
    if visual == "image":
        media = _img(p["media"], p.get("mediaAlt") or "", "shot") if p.get("media") else _placeholder("上传主视觉")
    elif visual == "mock":
        media = (
            '<div class="mock"><div class="mock-bar"><span></span><span></span><span></span>'
            '<em>%s</em></div><div class="mock-body"><b></b><i></i><i></i>'
            '<div class="mock-grid"><u></u><u></u><u></u></div></div></div>'
            % _esc(_domain(p.get("note")) or "your-site.com")
        )
    cls = "sec hero" + (" center" if p.get("layout") == "center" else "")
    body = (
        '<div class="hero-copy">'
        + (_field(path + ".eyebrow", p.get("eyebrow"), "p", "eyebrow") if p.get("eyebrow") else "")
        + _field(path + ".title", p.get("title"), "h1")
        + (_field(path + ".text", p.get("text"), "p", "lede") if p.get("text") else "")
        + _actions(p.get("actions"), path + ".actions")
        + (_field(path + ".note", p.get("note"), "p", "note") if p.get("note") else "")
        + "</div>"
    )
    if visual == "none":
        return '<section class="%s"><div class="wrap"><div class="hero-copy" style="max-width:900px">%s</div></div></section>' % (
            cls + " center", body.replace('class="hero-copy"', 'class="hero-copy" style="margin-inline:auto"')
        )
    return '<section class="%s"><div class="wrap hero-grid">%s<div class="hero-visual">%s</div></div></section>' % (
        cls, body, media
    )



def _el_span(item):
    span = str(item.get("span") or "auto")
    return span if span in ("1", "2", "full") else "auto"


def _render_element(it, path, ctx=None):
    kind = it.get("kind") or "text"
    field = path + "."
    if kind == "heading":
        level = it.get("level") or "h2"
        if level not in ("h2", "h3", "h4"):
            level = "h2"
        return '<%s class="el-h" data-level="%s" data-field="%stext">%s</%s>' % (
            level, level, field, _br(it.get("text")), level)
    if kind == "text":
        return '<p class="el-p" data-field="%stext">%s</p>' % (field, _br(it.get("text")))
    if kind == "image":
        src = it.get("src")
        media = _img(src, it.get("alt") or "", "el-img") if src else _placeholder(it.get("alt") or "Image")
        link = _link_attr(it.get("action"), (ctx or {}).get("site") or {})
        if link:
            media = "<a%s>%s</a>" % (link, media)
        cap = ('<figcaption data-field="%scaption">%s</figcaption>' % (field, _esc(it.get("caption")))) if it.get("caption") else ""
        return '<figure class="el-fig">%s%s</figure>' % (media, cap)
    if kind == "button":
        style = it.get("style") if it.get("style") in ("primary", "ghost", "link") else "primary"
        size = it.get("size") if it.get("size") in ("sm", "md", "lg") else "md"
        link = _link_attr(it.get("action"), (ctx or {}).get("site") or {})
        if not link:
            link = ' href="%s"' % _attr(it.get("href") or "#")
        return '<div class="el-actions"><a class="btn %s" data-size="%s"%s data-field="%slabel">%s</a></div>' % (
            style, size, link, field, _esc(it.get("label") or "按钮"))
    if kind == "input":
        typ = it.get("type") if it.get("type") in ("text", "email", "tel", "url", "number") else "text"
        req = " required" if it.get("required") else ""
        help = ('<small class="el-help" data-field="%shelp">%s</small>' % (field, _esc(it.get("help")))) if it.get("help") else ""
        return ('<label class="el-field"><span class="el-label" data-field="%slabel">%s</span>'
                '<input type="%s" placeholder="%s"%s>%s</label>') % (
            field, _esc(it.get("label")), typ, _attr(it.get("placeholder")), req, help)
    if kind == "textarea":
        rows = max(2, min(12, int(it.get("rows") or 4)))
        req = " required" if it.get("required") else ""
        help = ('<small class="el-help" data-field="%shelp">%s</small>' % (field, _esc(it.get("help")))) if it.get("help") else ""
        return ('<label class="el-field"><span class="el-label" data-field="%slabel">%s</span>'
                '<textarea rows="%d" placeholder="%s"%s></textarea>%s</label>') % (
            field, _esc(it.get("label")), rows, _attr(it.get("placeholder")), req, help)
    if kind == "select":
        opts = _lines(it.get("options"))
        chosen = it.get("value") or ""
        body = '<option value="">请选择</option>' if chosen not in opts else ""
        body += "".join('<option%s>%s</option>' % (" selected" if o == chosen else "", _esc(o)) for o in opts)
        help = ('<small class="el-help" data-field="%shelp">%s</small>' % (field, _esc(it.get("help")))) if it.get("help") else ""
        return ('<label class="el-field"><span class="el-label" data-field="%slabel">%s</span>'
                '<select>%s</select>%s</label>') % (field, _esc(it.get("label")), body, help)
    if kind == "range":
        try:
            lo = float(it.get("min") or 0)
            hi = float(it.get("max") or 100)
            step = float(it.get("step") or 1)
            val = float(it.get("value") or lo)
        except (TypeError, ValueError):
            lo, hi, step, val = 0.0, 100.0, 1.0, 50.0
        if hi <= lo:
            hi = lo + 1
        if step <= 0:
            step = 1
        val = min(max(val, lo), hi)
        fmt = lambda n: str(int(n)) if float(n).is_integer() else str(n)
        out = ('<output>%s%s</output>' % (fmt(val), _esc(it.get("unit")))) if it.get("showValue", True) else ""
        return ('<label class="el-field el-range" data-unit="%s"><span class="el-range-head">'
                '<span class="el-label" data-field="%slabel">%s</span>%s</span>'
                '<input type="range" min="%s" max="%s" step="%s" value="%s" data-unit="%s"></label>') % (
            _attr(it.get("unit")), field, _esc(it.get("label")), out,
            fmt(lo), fmt(hi), fmt(step), fmt(val), _attr(it.get("unit")))
    if kind == "checkbox":
        checked = " checked" if it.get("checked") else ""
        help = ('<small class="el-help" data-field="%shelp">%s</small>' % (field, _esc(it.get("help")))) if it.get("help") else ""
        return ('<label class="el-check"><input type="checkbox"%s>'
                '<span><span class="el-label" style="text-transform:none;letter-spacing:0;font-size:.92rem;color:var(--ink)" data-field="%slabel">%s</span>%s</span></label>') % (
            checked, field, _esc(it.get("label")), help)
    if kind == "divider":
        margin = max(0, min(80, int(it.get("margin") or 16)))
        return '<hr class="el-hr" style="margin:%dpx 0">' % margin
    if kind == "spacer":
        height = max(4, min(240, int(it.get("height") or 24)))
        return '<div class="el-spacer" style="height:%dpx"></div>' % height
    custom = _custom_map((ctx or {}).get("elements"))
    if kind in custom:
        return render_custom(it, path, custom[kind], ctx)
    return ""


EL_FONTS = {
    "system": '-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif',
    "serif": 'Georgia,"Songti SC","Noto Serif SC",serif',
    "mono": 'ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace',
}


def _el_px(value):
    try:
        return int(round(float(value or 0)))
    except (TypeError, ValueError):
        return 0


def _el_position(it):
    return (
        max(-2000, min(2000, _el_px(it.get("x")))),
        max(-2000, min(2000, _el_px(it.get("y")))),
    )


def _el_style(it):
    css = []
    font = it.get("font")
    if font in EL_FONTS:
        css.append("font-family:" + EL_FONTS[font])
    try:
        fs = int(it.get("fontSize") or 0)
    except (TypeError, ValueError):
        fs = 0
    if 10 <= fs <= 96:
        css.append("font-size:%dpx" % fs)
    x, y = _el_position(it)
    if x or y:
        css.append("transform:translate(%dpx,%dpx)" % (x, y))
    return ";".join(css)


def r_blocks(p, path, ctx=None):
    layout = p.get("layout") or "stack"
    gap = max(0, min(64, int(p.get("gap") if p.get("gap") is not None else 16)))
    items = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        inner = _render_element(it, ip, ctx)
        if not inner:
            continue
        style = _el_style(it)
        x, y = _el_position(it)
        items.append('<div class="el" data-kind="%s" data-el="%s" data-span="%s" data-align="%s" data-size="%s" data-x="%d" data-y="%d"%s%s>%s</div>' % (
            _attr(it.get("kind") or "text"), _attr(ip), _el_span(it),
            _attr(it.get("align") or "left"), _attr(it.get("size") or "md"), x, y,
            (' data-ratio="%s"' % _attr(it.get("ratio") or "4/3")) if (it.get("kind") == "image") else "",
            (' style="%s"' % _attr(style)) if style else "",
            inner))
    if not items:
        return ""
    head = _section_head(p, path)
    if p.get("title") or p.get("eyebrow") or p.get("text"):
        head = _section_head(p, path)
    else:
        head = ""
    return ('<section class="sec"><div class="wrap">%s<div class="blocks" data-layout="%s" style="--gap:%dpx">%s</div></div></section>') % (
        head, _attr(layout), gap, "".join(items))


def _domain(note):
    m = re.search(r"([\w-]+\.(?:com|cn|dev|io|app|co|net|org|me))", str(note or ""))
    return m.group(1) if m else ""


def r_logos(p, path, ctx=None):
    items = [x for x in _lines(p.get("items"))]
    if not items:
        return ""
    return '<section class="sec logos"><div class="wrap">%s<div class="logo-row">%s</div></div></section>' % (
        _field(path + ".title", p.get("title"), "p") if p.get("title") else "",
        "".join("<span>%s</span>" % _esc(x) for x in items),
    )


def r_features(p, path, ctx=None):
    cols = p.get("columns") or "3"
    cards = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        cards.append(
            '<div class="card">%s<h3 data-field="%s.title">%s</h3>'
            '<p data-field="%s.text">%s</p></div>'
            % (
                '<span class="ico">%s</span>' % _esc(it.get("icon") or "◆"),
                ip, _esc(it.get("title")),
                ip, _br(it.get("text")),
            )
        )
    return '<section class="sec"><div class="wrap">%s<div class="features-grid" style="--cols:%s">%s</div></div></section>' % (
        _section_head(p, path), _esc(cols), "".join(cards)
    )


def r_imageText(p, path, ctx=None):
    media = _img(p.get("image"), p.get("title") or "", "shot") if p.get("image") else _placeholder("Image")
    bullets = p.get("bullets")
    bl = ""
    if bullets:
        bl = '<ul class="bullets">%s</ul>' % "".join("<li>%s</li>" % _esc(x) for x in _lines(bullets))
    return (
        '<section class="sec"><div class="wrap split%s"><div class="split-body">%s'
        '<h2 data-field="%s.title">%s</h2><p class="lede" data-field="%s.text">%s</p>%s</div>'
        '<div class="split-media">%s</div></div></section>'
        % (
            " rev" if p.get("side") == "left" else "",
            _field(path + ".eyebrow", p.get("eyebrow"), "p", "eyebrow") if p.get("eyebrow") else "",
            path, _br(p.get("title")), path, _br(p.get("text")),
            bl, media,
        )
    )


def r_gallery(p, path, ctx=None):
    cols = p.get("columns") or "3"
    items = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        media = _img(it.get("image"), it.get("caption") or "", "shot") if it.get("image") else _placeholder(it.get("caption") or "Image")
        items.append(
            '<a href="#"><div>%s</div><p class="gal-cap"><b data-field="%s.caption">%s</b>'
            '<span data-field="%s.meta">%s</span></p></a>'
            % (media, ip, _esc(it.get("caption")), ip, _esc(it.get("meta")))
        )
    return '<section class="sec"><div class="wrap">%s<div class="gal" style="--cols:%s">%s</div></div></section>' % (
        _section_head(p, path), _esc(cols), "".join(items)
    )


def r_stats(p, path, ctx=None):
    items = p.get("items") or []
    cells = "".join(
        '<div class="stat"><b data-field="%s.items.%d.value">%s</b>'
        '<span data-field="%s.items.%d.label">%s</span></div>'
        % (path, i, _esc(it.get("value")), path, i, _esc(it.get("label")))
        for i, it in enumerate(items)
    )
    head = _field(path + ".title", p.get("title"), "h2") if p.get("title") else ""
    return '<section class="sec"><div class="wrap">%s<div class="stats" style="--cols:%d">%s</div></div></section>' % (
        ('<div class="sec-head">%s</div>' % head) if head else "", max(len(items), 1), cells
    )


def r_steps(p, path, ctx=None):
    items = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        items.append(
            '<div class="step"><h3 data-field="%s.title">%s</h3><p data-field="%s.text">%s</p></div>'
            % (ip, _esc(it.get("title")), ip, _br(it.get("text")))
        )
    return '<section class="sec"><div class="wrap">%s<div class="steps" style="--cols:%d">%s</div></div></section>' % (
        _section_head(p, path), min(max(len(items), 2), 4), "".join(items)
    )


def r_pricing(p, path, ctx=None):
    plans = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        feats = "".join("<li>%s</li>" % _esc(x) for x in _lines(it.get("features")))
        plans.append(
            '<div class="plan%s">%s<h3 data-field="%s.name">%s</h3>'
            '<p class="price"><span data-field="%s.price">%s</span><em data-field="%s.period">%s</em></p>'
            '<p class="sub" data-field="%s.text">%s</p><ul>%s</ul>'
            '<a class="btn %s" href="%s" data-field="%s.cta">%s</a></div>'
            % (
                " hot" if it.get("featured") else "",
                '<span class="tag">推荐</span>' if it.get("featured") else "",
                ip, _esc(it.get("name")), ip, _esc(it.get("price")), ip, _esc(it.get("period")),
                ip, _esc(it.get("text")), feats,
                "primary" if it.get("featured") else "ghost",
                _attr(it.get("href") or "#"), ip, _esc(it.get("cta") or "选择"),
            )
        )
    return '<section class="sec"><div class="wrap">%s<div class="plans" style="--cols:%d">%s</div></div></section>' % (
        _section_head(p, path), min(max(len(plans), 1), 3), "".join(plans)
    )


def r_testimonials(p, path, ctx=None):
    items = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        initial = _esc((it.get("name") or "?")[:1])
        items.append(
            '<div class="quote"><blockquote data-field="%s.quote">%s</blockquote>'
            '<div class="who"><i>%s</i><div><b data-field="%s.name">%s</b> '
            '<span data-field="%s.role">%s</span></div></div></div>'
            % (ip, _esc(it.get("quote")), initial, ip, _esc(it.get("name")), ip, _esc(it.get("role")))
        )
    return '<section class="sec"><div class="wrap">%s<div class="quotes" style="--cols:%d">%s</div></div></section>' % (
        _section_head(p, path), min(max(len(items), 1), 3), "".join(items)
    )


def r_team(p, path, ctx=None):
    items = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        ava = _img(it.get("avatar"), it.get("name") or "", "") if it.get("avatar") else (
            '<div class="ava">%s</div>' % _esc((it.get("name") or "?")[:1])
        )
        items.append(
            '<div class="member">%s<div><h3 data-field="%s.name">%s</h3>'
            '<p class="role" data-field="%s.role">%s</p>'
            '<p data-field="%s.bio">%s</p></div></div>'
            % (ava, ip, _esc(it.get("name")), ip, _esc(it.get("role")), ip, _br(it.get("bio")))
        )
    return '<section class="sec"><div class="wrap">%s<div class="team-grid" style="--cols:%d">%s</div></div></section>' % (
        _section_head(p, path), min(max(len(items), 1), 3), "".join(items)
    )


def r_faq(p, path, ctx=None):
    items = []
    for i, it in enumerate(p.get("items") or []):
        ip = "%s.items.%d" % (path, i)
        items.append(
            '<details><summary data-field="%s.q">%s</summary><p data-field="%s.a">%s</p></details>'
            % (ip, _esc(it.get("q")), ip, _br(it.get("a")))
        )
    return '<section class="sec"><div class="wrap">%s<div class="faqs">%s</div></div></section>' % (
        _section_head(p, path), "".join(items)
    )


def r_cta(p, path, ctx=None):
    return (
        '<section class="sec"><div class="wrap"><div class="cta-panel">%s'
        '<h2 data-field="%s.title">%s</h2>'
        '<p class="lede" data-field="%s.text">%s</p>%s%s</div></div></section>'
        % (
            _field(path + ".eyebrow", p.get("eyebrow"), "p", "eyebrow") if p.get("eyebrow") else "",
            path, _br(p.get("title")), path, _br(p.get("text")),
            _actions(p.get("actions"), path + ".actions", 2),
            _field(path + ".note", p.get("note"), "p", "note") if p.get("note") else "",
        )
    )


def r_contact(p, path, ctx=None):
    action = p.get("action") or ""
    info = []
    for key, label in (("email", "Email"), ("phone", "Phone"), ("address", "Address")):
        if p.get(key):
            val = p[key]
            if key == "email":
                val = '<a href="mailto:%s">%s</a>' % (_attr(val), _esc(val))
            elif key == "phone":
                val = '<a href="tel:%s">%s</a>' % (_attr(val), _esc(val))
            else:
                val = _esc(val)
            info.append('<div><b>%s</b><span data-field="%s.%s">%s</span></div>' % (label, path, key, val))
    return (
        '<section class="sec"><div class="wrap contact-grid">'
        '<div>%s<h2 data-field="%s.title">%s</h2>'
        '<p class="lede" data-field="%s.text">%s</p><div class="info">%s</div></div>'
        '<form class="form" method="post" action="%s" data-success="%s">'
        '<div class="field"><label>Name</label><input name="name" placeholder="你的名字" required></div>'
        '<div class="field"><label>Email</label><input type="email" name="email" placeholder="you@example.com" required></div>'
        '<div class="field"><label>Message</label><textarea name="message" placeholder="想做什么、什么时候要" required></textarea></div>'
        '<button class="btn primary" type="submit">%s</button>'
        '<p class="ok">%s</p></form></div></section>'
        % (
            _field(path + ".eyebrow", p.get("eyebrow"), "p", "eyebrow") if p.get("eyebrow") else "",
            path, _esc(p.get("title")), path, _br(p.get("text")), "".join(info),
            _attr(action), _attr(p.get("success")), _esc(p.get("button") or "发送"),
            _esc(p.get("success") or "已收到。"),
        )
    )


def r_text(p, path, ctx=None):
    body = str(p.get("body") or "")
    paras = "".join("<p>%s</p>" % _br(x) for x in re.split(r"\n\s*\n", body) if x.strip())
    return (
        '<section class="sec"><div class="wrap"><div class="prose%s">%s'
        '<h2 data-field="%s.title">%s</h2><div data-field="%s.body">%s</div></div></div></section>'
        % (
            " center" if p.get("align") == "center" else "",
            _field(path + ".eyebrow", p.get("eyebrow"), "p", "eyebrow") if p.get("eyebrow") else "",
            path, _esc(p.get("title")), path, paras,
        )
    )


RENDERERS = {
    "hero": r_hero,
    "blocks": r_blocks,
    "logos": r_logos,
    "features": r_features,
    "imageText": r_imageText,
    "gallery": r_gallery,
    "stats": r_stats,
    "steps": r_steps,
    "pricing": r_pricing,
    "testimonials": r_testimonials,
    "team": r_team,
    "faq": r_faq,
    "cta": r_cta,
    "contact": r_contact,
    "text": r_text,
}

ANCHORS = {
    "hero": "top", "blocks": "content", "logos": "trust", "features": "features", "imageText": "about",
    "gallery": "work", "stats": "numbers", "steps": "process", "pricing": "pricing",
    "testimonials": "voices", "team": "team", "faq": "faq", "cta": "start",
    "contact": "contact", "text": "notes",
}


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

PAGE_JS = r"""
(function(){
  document.querySelectorAll('.el-range').forEach(function(w){
    var i = w.querySelector('input[type="range"]'), o = w.querySelector('output');
    if(!i || !o) return;
    function sync(){ o.textContent = i.value + (i.getAttribute('data-unit') || ''); }
    i.addEventListener('input', sync); sync();
  });
})();
"""

BRIDGE = r"""
(function(){
  var EDIT = /[?&]edit=1/.test(location.search);
  if(!EDIT) return;
  var style = document.createElement('style');
  style.textContent = '.ws-hover{outline:1px dashed rgba(120,140,255,.75)!important;outline-offset:4px}'
    + '.ws-selected{outline:2px solid #7c93ff!important;outline-offset:4px}'
    + '.ws-editing{outline:2px solid #3ee0c4!important;background:rgba(62,224,196,.08)!important}'
    + '[data-field]{cursor:text}[data-field]:hover{background:rgba(124,147,255,.07)}'
    + '[data-el] input,[data-el] select,[data-el] textarea{pointer-events:none;cursor:default}'
    + '.ws-el-hover{outline:1px dashed rgba(62,224,196,.9)!important;outline-offset:3px;cursor:grab!important}'
    + '.ws-el-selected{outline:2px solid #3ee0c4!important;outline-offset:3px}'
    + '.ws-el-dragging{outline:2px solid #ff9f0a!important;outline-offset:3px;opacity:.82;z-index:30;user-select:none;cursor:grabbing!important}'
    + '[data-el]{touch-action:none}'
    + '[data-el] a,[data-el] img{-webkit-user-drag:none;user-drag:none}';
  document.head.appendChild(style);

  function send(msg){ try{ parent.postMessage(Object.assign({source:'ws-preview'},msg),'*'); }catch(e){} }
  function sectionOf(el){ return el && el.closest ? el.closest('[data-section]') : null; }

  var hovered = null;
  var editing = null, before = '';
  var drag = null;

  document.addEventListener('mouseover', function(e){
    var elb = e.target.closest ? e.target.closest('[data-el]') : null;
    var s = elb || sectionOf(e.target);
    if(hovered === s) return;
    if(hovered) hovered.classList.remove('ws-hover','ws-el-hover');
    hovered = s;
    if(s) s.classList.add(elb ? 'ws-el-hover' : 'ws-hover');
  });

  function elPos(el){
    return {
      x: parseInt(el.getAttribute('data-x') || '0', 10) || 0,
      y: parseInt(el.getAttribute('data-y') || '0', 10) || 0
    };
  }

  function applyElPos(el, x, y){
    el.setAttribute('data-x', String(x));
    el.setAttribute('data-y', String(y));
    el.style.transform = (x || y) ? ('translate(' + x + 'px,' + y + 'px)') : '';
  }

  document.addEventListener('pointerdown', function(e){
    if(e.button !== 0 || editing) return;
    var elb = e.target.closest ? e.target.closest('[data-el]') : null;
    if(!elb || e.target.closest('[contenteditable="true"]')) return;
    var sec = sectionOf(elb);
    if(!sec) return;
    var p = elPos(elb);
    drag = {
      el: elb,
      id: sec.getAttribute('data-section'),
      path: elb.getAttribute('data-el'),
      x: e.clientX, y: e.clientY,
      ox: p.x, oy: p.y,
      moved: false,
      pointerId: e.pointerId
    };
    try { elb.setPointerCapture(e.pointerId); } catch(err) {}
  });

  document.addEventListener('pointermove', function(e){
    if(!drag) return;
    var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if(!drag.moved && Math.sqrt(dx * dx + dy * dy) < 4) return;
    if(!drag.moved){
      drag.moved = true;
      drag.el.classList.add('ws-el-dragging');
      send({type:'moveStart'});
      send({type:'selectEl', id:drag.id, path:drag.path});
    }
    e.preventDefault();
    var nx = Math.round(drag.ox + dx), ny = Math.round(drag.oy + dy);
    applyElPos(drag.el, nx, ny);
    send({type:'moveEl', id:drag.id, path:drag.path, x:nx, y:ny});
  });

  function endDrag(e){
    if(!drag) return;
    var d = drag;
    drag = null;
    try { d.el.releasePointerCapture(d.pointerId); } catch(err) {}
    d.el.classList.remove('ws-el-dragging');
    if(d.moved){
      if(e && e.preventDefault) e.preventDefault();
      send({type:'moveEnd', id:d.id, path:d.path});
    }
  }
  document.addEventListener('pointerup', endDrag);
  document.addEventListener('pointercancel', endDrag);

  document.addEventListener('click', function(e){
    var a = e.target.closest('a,button');
    if(a) e.preventDefault();
    if(e.target.closest('[contenteditable="true"]')) return;
    var s = sectionOf(e.target);
    var elb = e.target.closest('[data-el]');
    if(s && elb) send({type:'selectEl', id:s.getAttribute('data-section'), path:elb.getAttribute('data-el')});
    else if(s) send({type:'select', id:s.getAttribute('data-section')});
  }, true);

  document.addEventListener('dblclick', function(e){
    var el = e.target.closest('[data-field]');
    if(!el || /^(IMG|A|BUTTON|INPUT|TEXTAREA|svg)$/i.test(el.tagName)) return;
    if(el.querySelector('p,div,li,img,a,button')) return;
    var sec = sectionOf(el);
    if(!sec) return;
    e.preventDefault();
    editing = el;
    before = el.innerText;
    el.setAttribute('contenteditable','true');
    el.classList.add('ws-editing');
    el.focus();
    var r = document.createRange(); r.selectNodeContents(el);
    var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
    send({type:'select', id:sec.getAttribute('data-section'), field:el.getAttribute('data-field')});
  });

  document.addEventListener('blur', function(e){
    if(!editing || e.target !== editing) return;
    var el = editing; editing = null;
    el.removeAttribute('contenteditable');
    el.classList.remove('ws-editing');
    var value = el.innerText.replace(/\u00a0/g,' ').trim();
    if(!value){ el.innerText = before; return; }
    var sec = sectionOf(el);
    if(value !== before && sec) send({type:'field', id:sec.getAttribute('data-section'), path:el.getAttribute('data-field'), value:value});
  }, true);

  document.addEventListener('keydown', function(e){
    if(editing && (e.key === 'Escape' || (e.key === 'Enter' && !e.shiftKey))){ e.preventDefault(); editing.blur(); }
  });

  window.addEventListener('message', function(e){
    var d = e.data || {};
    if(d.source !== 'ws-editor') return;
    if(d.type === 'select'){
      document.querySelectorAll('.ws-selected').forEach(function(n){ n.classList.remove('ws-selected'); });
      var s = document.querySelector('[data-section="'+d.id+'"]');
      if(s) s.classList.add('ws-selected');
    }
    if(d.type === 'scroll'){
      var s2 = document.querySelector('[data-section="'+d.id+'"]');
      if(s2) s2.scrollIntoView({behavior:'smooth', block:'start'});
    }
    if(d.type === 'scrollEl'){
      var e2 = document.querySelector('[data-el="'+d.path+'"]');
      if(e2) e2.scrollIntoView({behavior:'smooth', block:'center'});
    }
    if(d.type === 'selectEl'){
      document.querySelectorAll('.ws-el-selected').forEach(function(n){ n.classList.remove('ws-el-selected'); });
      var e3 = document.querySelector('[data-el="'+d.path+'"]');
      if(e3) e3.classList.add('ws-el-selected');
    }
    if(d.type === 'theme'){
      Object.keys(d.vars||{}).forEach(function(k){ document.documentElement.style.setProperty(k, d.vars[k]); });
    }
  });

  var observer = new IntersectionObserver(function(entries){
    entries.forEach(function(en){ if(en.isIntersecting){ en.target.classList.add('in'); observer.unobserve(en.target); } });
  }, {threshold:.12});
  document.querySelectorAll('.sec').forEach(function(s){ observer.observe(s); });

  if(location.hash){
    var t = document.querySelector(location.hash);
    if(t) setTimeout(function(){ t.scrollIntoView(); }, 60);
  }
  send({type:'ready'});
})();
"""


def render_page(site, page_id=None, elements=None):
    site = normalize(site)
    page = _page_by_id(site, page_id)
    pages = site["pages"]
    is_home = pages[0]["id"] == page["id"]
    ctx = {"site": site, "page": page, "elements": elements or [], "custom_css": []}

    theme = site["theme"]
    p = theme["palette"]
    meta = site.get("meta") or {}
    nav = site.get("nav") or {}
    footer = site.get("footer") or {}

    used_ids = set()
    first_anchor = ""
    body = []
    for sec in page["sections"]:
        if sec.get("hidden"):
            continue
        renderer = RENDERERS.get(sec.get("type"))
        if not renderer:
            continue
        html = renderer(sec.get("props") or {}, "props", ctx)
        if not html:
            continue
        anchor = ANCHORS.get(sec["type"], sec["type"])
        if anchor in used_ids:
            anchor = "sec-" + str(sec["id"])
        used_ids.add(anchor)
        if not first_anchor:
            first_anchor = anchor
        html = html.replace("<section ", '<section id="%s" data-section="%s" ' % (anchor, _attr(sec["id"])), 1)
        body.append(html)

    nav_links = []
    linked_pages = set()
    for l in (nav.get("links") or []):
        href = _href_for_link(l, site, page)
        nav_links.append('<a href="%s">%s</a>' % (_attr(href), _esc(l.get("label"))))
        if l.get("page"):
            linked_pages.add(l["page"])
    nav_labels = set(str(l.get("label") or "").strip() for l in (nav.get("links") or []))
    for pge in pages[1:]:
        if not pge.get("inNav") or pge["id"] in linked_pages:
            continue
        if str(pge.get("name") or "").strip() in nav_labels:
            continue
        nav_links.append('<a href="%s">%s</a>' % (_attr(_page_href(pge)), _esc(pge.get("name"))))
    nav_cta = nav.get("cta") or {}
    nav_html = (
        '<header class="nav"><div class="wrap nav-in">'
        '<a class="brand" href="%s"><i></i><span data-field="nav.brand">%s</span></a>'
        '<nav class="nav-links">%s</nav>'
        '%s</div></header>'
        % (
            _attr("#" + first_anchor if first_anchor else _page_href(page)),
            _esc(nav.get("brand") or meta.get("title") or "Site"),
            "".join(nav_links),
            ('<a class="nav-cta" href="%s" data-field="nav.cta.label">%s</a>'
             % (_attr(_href_for_link(nav_cta, site, page)), _esc(nav_cta.get("label")))) if nav_cta.get("label") else "",
        )
    )

    foot_links = "".join(
        '<a href="%s">%s</a>' % (_attr(_href_for_link(l, site, page)), _esc(l.get("label")))
        for l in (footer.get("links") or [])
    )
    footer_html = (
        '<footer><div class="wrap"><div class="foot-top">'
        '<div class="foot-brand"><b><i></i><span data-field="footer.brand">%s</span></b>'
        '<p data-field="footer.tagline">%s</p></div>'
        '<div class="foot-links">%s</div></div>'
        '<div class="foot-bot"><span data-field="footer.copyright">%s</span>'
        '<span>Built with webpage-studio</span></div></div></footer>'
        % (
            _esc(footer.get("brand") or nav.get("brand") or meta.get("title") or "Site"),
            _esc(footer.get("tagline") or ""),
            foot_links,
            _esc(footer.get("copyright") or ""),
        )
    )

    css_vars = ";".join("%s:%s" % (k, v) for k, v in theme_css(theme).items())
    lang = meta.get("lang") or "zh-CN"
    site_title = meta.get("title") or "Untitled site"
    title = site_title if is_home else "%s · %s" % (page.get("name"), site_title)
    desc = meta.get("description") or ""
    bg = p["bg"]
    extra_css = "\n".join(ctx.get("custom_css") or [])
    style = normalize_style(theme.get("style"))
    if style == "premium":
        extra_css = PREMIUM_CSS + "\n" + extra_css

    return (
        "<!DOCTYPE html>\n<html lang=\"%s\" data-mode=\"%s\" data-style=\"%s\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>%s</title>\n"
        "<meta name=\"description\" content=\"%s\">\n"
        "<meta name=\"theme-color\" content=\"%s\">\n"
        "<link rel=\"icon\" href=\"data:,\">\n"
        "<style>:root{%s}\n%s\n%s</style>\n</head>\n<body>\n%s\n<main>\n%s\n</main>\n%s\n"
        "<script>%s</script>\n<script>%s</script>\n</body>\n</html>\n"
        % (
            _attr(lang), _attr(theme.get("mode") or "light"), _attr(style), _esc(title), _attr(desc), _attr(bg),
            css_vars, BASE_CSS, extra_css, nav_html, "\n".join(body), footer_html, PAGE_JS, BRIDGE,
        )
    )


def load_site(project_dir):
    with open(os.path.join(project_dir, "site.json"), "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_elements(project_dir):
    path = os.path.join(project_dir, "elements.json")
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []
    except (ValueError, OSError):
        return []


def render_to_file(project_dir, out_name=None, elements=None):
    """Render every page of the project. Returns (index path, site)."""
    site = normalize(load_site(project_dir))
    elements = elements if elements is not None else load_elements(project_dir)
    index_path = None
    for page in site["pages"]:
        html = render_page(site, page["id"], elements)
        out = os.path.join(project_dir, page["file"])
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(html)
        if page is site["pages"][0]:
            index_path = out
    return index_path, site
