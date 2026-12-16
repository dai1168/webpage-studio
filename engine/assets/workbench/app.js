/* Webpage Studio — visual workbench
 * Vanilla JS. Talks to the local Python server in scripts/workbench.py.
 */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

const app = $('#app');
const frame = $('#frame');
const device = $('#device');
const deviceShell = $('#deviceShell');
const deviceFit = $('#deviceFit');
const devScreen = $('#devScreen');
const stageInner = $('#stageInner');
const stage = $('#stage');
const viewportBar = $('#viewportBar');
const emptyStage = $('#emptyStage');
const sectionList = $('#sectionList');
const contentPane = $('#contentPane');
const themePane = $('#themePane');
const statusEl = $('#status');
const undoBtn = $('#undoBtn');
const redoBtn = $('#redoBtn');
const toastEl = $('#toast');
const saveBtn = $('#saveBtn');
const autosaveChk = $('#autosaveChk');
const histBtn = $('#histBtn');
const histPanel = $('#histPanel');
const histBody = $('#histBody');

const state = {
  site: null,
  schema: null,
  selectedId: null,
  pageId: null,
  hist: [],            // [{label, snap, time}] 线性操作历史（第 0 条是初始状态）
  hpos: 0,             // 当前所处的历史步
  pendingLabel: null,  // 已登记、尚未落定的操作名称
  dirty: false,        // 内存里是否有尚未写入 site.json 的修改
  autosave: true,      // 自动保存开关（服务端按用户持久化）
  snapped: false,      // 本次聚焦后是否已登记过历史
  needReload: false,
  saveTimer: null,
  liveTimer: null,
  live: null,          // {token, files} 未保存状态的内存预览（/live/）
  restoreScroll: 0,
  device: 'desktop',
  tab: 'content',
  mode: 'edit',
  vp: { w: 1512, h: 982 },
  scale: 1,
  frameKind: 'laptop',
};

const MAX_HISTORY = 100;      // 最多保留 100 步（另加初始状态）
const MERGE_WINDOW_MS = 900;  // 同名连续操作（滑块/输入）合并成一步的窗口

/* 字段/属性键 → 中文名，用于给历史步骤起可读的名字 */
const FIELD_NAMES = {
  title: '标题', eyebrow: '引导语', subtitle: '副标题', text: '文字', body: '正文',
  name: '名称', role: '职位', quote: '引言', question: '问题', answer: '答案',
  price: '价格', label: '标签', url: '链接', media: '图片', image: '图片',
  avatar: '头像', caption: '说明', desc: '描述', html: '内容', items: '条目',
  note: '备注', badge: '徽章', stat: '数据', value: '数值', step: '步骤',
  cta: '按钮', placeholder: '占位符', options: '选项',
};

/* --------------------------------------------------------------- helpers */

const deep = (o) => JSON.parse(JSON.stringify(o));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]
));

function getPath(obj, path) {
  return path.split('.').reduce((o, k) => (o == null ? undefined : o[k]), obj);
}

function setPath(obj, path, value) {
  const keys = path.split('.');
  let cur = obj;
  keys.slice(0, -1).forEach((k) => {
    if (cur[k] == null) cur[k] = /^\d+$/.test(k) ? [] : {};
    cur = cur[k];
  });
  cur[keys[keys.length - 1]] = value;
}

function compOf(type) {
  return (state.schema.components || []).find((c) => c.type === type) || {};
}

/* Human readable name of the field a control belongs to (for history labels) */
function paletteLabel(node) {
  const row = node && node.closest ? node.closest('.palette-row') : null;
  const lbl = row ? row.querySelector('.lbl') : null;
  return lbl ? lbl.textContent.trim() : '';
}

function fieldLabel(el) {
  if (el) {
    const box = el.closest ? el.closest('.field') : null;
    const lab = box && box.querySelector('label');
    const txt = lab ? (lab.textContent || '').trim() : '';
    if (txt) return txt.slice(0, 20);
    const p = el.dataset ? (el.dataset.path || el.dataset.clearImg || el.dataset.upload || '') : '';
    if (p) {
      const key = p.split('.').pop();
      if (/^\d+$/.test(key)) {
        const prev = p.split('.').slice(-2)[0];
        return FIELD_NAMES[prev] || prev || '内容';
      }
      return FIELD_NAMES[key] || key;
    }
  }
  return '内容';
}

function itemLabelOf(item) {
  const b = item && item.querySelector('.list-item-head b');
  return b ? b.textContent.trim() : '列表项';
}

function sectionLabel(sec) {
  if (!sec) return '区块';
  const meta = compOf(sec.type);
  return meta.label || sec.type || '区块';
}

function page() {
  const pages = state.site.pages || [];
  return pages.find((p) => p.id === state.pageId) || pages[0] || null;
}

function pageIndex() {
  return (state.site.pages || []).indexOf(page());
}

function pageSections() {
  const pg = page();
  return (pg && pg.sections) || [];
}

function pageFile(id) {
  const pages = state.site.pages || [];
  const pg = pages.find((p) => p.id === id);
  return pg ? pg.file : 'index.html';
}

function normalizeFiles() {
  (state.site.pages || []).forEach((pg, i) => {
    if (i === 0) pg.file = 'index.html';
    else if (!pg.file || pg.file === 'index.html') pg.file = pg.id + '.html';
  });
}

function post(msg) {
  try { frame.contentWindow.postMessage(Object.assign({ source: 'ws-editor' }, msg), '*'); } catch (e) {}
}

function setStatus(text, kind) {
  statusEl.textContent = text;
  statusEl.className = 'status' + (kind ? ' ' + kind : '');
}

let toastTimer;
function toast(text) {
  toastEl.textContent = text;
  toastEl.classList.add('on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove('on'), 2600);
}

/* ------------------------------------------------------------------- init */

window.addEventListener('beforeunload', (e) => {
  if (!state.site) return;
  if (state.autosave) {
    // 自动保存开着：把还在防抖里的修改用 beacon 送出去
    if (!state.dirty && !state.saveTimer) return;
    clearTimeout(state.saveTimer);
    state.saveTimer = null;
    flushPending();
    try {
      const blob = new Blob([JSON.stringify({ site: state.site })], { type: 'application/json' });
      navigator.sendBeacon('/api/save', blob);
    } catch (err) {}
    return;
  }
  // 自动保存关着：绝不偷偷写盘，只提醒用户还有未保存的修改
  if (state.dirty) {
    e.preventDefault();
    e.returnValue = '';
  }
});

async function init() {
  try {
    const [site, schema, elems, prefs] = await Promise.all([
      fetch('/api/site').then((r) => r.json()),
      fetch('/api/schema').then((r) => r.json()),
      fetch('/api/elements').then((r) => r.json()).catch(() => ({ elements: [] })),
      fetch('/api/prefs').then((r) => r.json()).catch(() => ({ autosave: true })),
    ]);
    state.site = site;
    state.schema = schema;
    state.customEls = elems.elements || [];
    state.autosave = !(prefs && prefs.autosave === false);
    state.hist = [{ label: '初始状态', snap: JSON.stringify(site), time: Date.now() }];
    state.hpos = 0;
    state.dirty = false;
    state.pendingLabel = null;
    state.pageId = (site.pages[0] || {}).id || null;
    try {
      const saved = JSON.parse(localStorage.getItem('ws.vp') || 'null');
      if (saved && saved.w && saved.h) state.vp = saved;
    } catch (e) {}
    document.title = (site.meta && site.meta.title ? site.meta.title : 'Site') + ' · Webpage Studio';
    $('#projectName').textContent = (site.meta && site.meta.title) || '未命名站点';
    state.selectedId = (pageSections()[0] || {}).id || null;
    renderPageBar();
    renderAll();
    bind();
    updateSaveUI();
    updateHist();
    const qp = new URLSearchParams(location.search);
    if (qp.get('mode') === 'preview') {
      state.vpKind = qp.get('device') || null;
      if (qp.get('w')) state.vp = {
        w: clamp(Number(qp.get('w')) || state.vp.w, 320, 2400),
        h: clamp(Number(qp.get('h')) || state.vp.h, 320, 3000),
      };
      await setMode('preview');
    }
    setStatus('已连接');
    notifyHost({ type: 'webpage-studio-ready', project: (site.meta && site.meta.title) || '' });
  } catch (e) {
    const reason = (e && e.message) ? e.message : 'site.json 载入失败';
    setStatus('无法载入项目', 'err');
    toast('无法载入项目：' + reason);
    notifyHost({ type: 'webpage-studio-error', message: reason });
  }
}

/* When embedded in the desktop app, tell the hub that the editor really
   loaded (or why it did not), so it can show a recovery dialog instead of a
   silent empty shell. */
function notifyHost(payload) {
  if (window.parent === window) return;
  try { window.parent.postMessage(payload, '*'); } catch (e) {}
}

/* ---------------------------------------------------------------- render */

function renderAll() {
  renderList();
  renderInspector();
  renderTheme();
}

function flash(el) {
  if (!el) return;
  el.classList.remove('flash');
  void el.offsetWidth;
  el.classList.add('flash');
}

function renderList() {
  sectionList.innerHTML = '';
  const sections = pageSections();
  emptyStage.hidden = !(state.mode === 'edit' && sections.length === 0);
  sections.forEach((sec, idx) => {
    const meta = compOf(sec.type);
    const li = document.createElement('li');
    li.className = 'sec-item' + (sec.id === state.selectedId ? ' on' : '') + (sec.hidden ? ' hidden' : '');
    li.dataset.id = sec.id;
    li.draggable = true;
    li.innerHTML =
      '<span class="drag" title="拖拽排序">⋮⋮</span>' +
      '<span class="ic">' + esc(meta.icon || '▢') + '</span>' +
      '<span class="nm"><b>' + esc(meta.label || sec.type) + '</b><small>' + esc(sec.type) + '</small></span>' +
      '<span class="row-actions">' +
      '<button data-act="up" title="上移">↑</button>' +
      '<button data-act="down" title="下移">↓</button>' +
      '<button data-act="hide" title="' + (sec.hidden ? '显示' : '隐藏') + '">' + (sec.hidden ? '◌' : '◉') + '</button>' +
      '<button data-act="dup" title="复制">⧉</button>' +
      '<button data-act="del" title="删除">✕</button>' +
      '</span>';
    sectionList.appendChild(li);
  });
}

function selected() {
  return pageSections().find((s) => s.id === state.selectedId) || null;
}

function renderInspector() {
  contentPane.innerHTML = '';
  const sec = selected();
  if (!sec) {
    contentPane.innerHTML = '<div class="empty"><span>◧</span>左侧还没有区块<br>点击「＋ 添加区块」开始</div>';
    return;
  }
  const meta = compOf(sec.type);
  const head = document.createElement('div');
  head.className = 'pane-head';
  head.innerHTML = '<h3>' + esc(meta.label || sec.type) + '</h3>' +
    '<p>' + esc(meta.description || '') + '</p>';
  contentPane.appendChild(head);

  if (sec.type === 'blocks') contentPane.appendChild(elementPalette());

  const fields = document.createElement('div');
  fields.className = 'fields';
  const base = 'pages.' + pageIndex() + '.sections.' + pageSections().indexOf(sec) + '.props.';
  (meta.fields || []).forEach((f) => {
    fields.appendChild(fieldNode(f, base + f.key, (sec.props || {})[f.key]));
  });
  contentPane.appendChild(fields);

  const foot = document.createElement('div');
  foot.className = 'pane-foot';
  foot.innerHTML = '<button class="danger-btn" data-sec-act="del">删除此区块</button>' +
    '<button class="ghost-btn" data-sec-act="dup">复制一份</button>';
  contentPane.appendChild(foot);
}

function elementPalette() {
  const box = document.createElement('div');
  box.className = 'el-palette';
  const els = state.schema.elements || [];
  box.innerHTML = '<h4 style="display:flex;justify-content:space-between;align-items:center">添加元素' +
    '<button type="button" class="mini" data-manage-el style="text-transform:none;letter-spacing:0">自定义元素</button></h4>' +
    '<div class="pal-grid">' + els.map((e) =>
    '<button type="button" class="pal-btn" data-add-el="' + e.type + '" title="' + esc(e.description) + '">' +
    '<i>' + esc(e.icon) + '</i>' + esc(e.label) + '</button>').join('') + '</div>';
  return box;
}

function addElement(kind) {
  const sec = selected();
  const meta = (state.schema.elements || []).find((e) => e.type === kind);
  if (!sec || !meta) return;
  pushHistory('添加元素「' + (meta.label || kind) + '」');
  sec.props.items = sec.props.items || [];
  sec.props.items.push(deep(meta.defaults));
  renderInspector();
  scheduleSave(true);
  const items = contentPane.querySelectorAll('.list-item');
  const last = items[items.length - 1];
  if (last) {
    last.scrollIntoView({ block: 'center', behavior: 'smooth' });
    flash(last);
  }
}

function actionNode(f, path, value) {
  const box = document.createElement('div');
  box.className = 'field';
  const v = value && typeof value === 'object' ? value : { type: 'none', value: '', newTab: false };
  const label = document.createElement('label');
  label.textContent = f.label || '点击行为';
  box.appendChild(label);

  const sel = document.createElement('select');
  sel.dataset.actionType = path;
  [['none', '不跳转'], ['page', '跳到本项目的页面'], ['anchor', '跳到本页锚点'],
    ['url', '打开网址'], ['email', '发邮件'], ['tel', '打电话']].forEach(([k, t]) => {
    const o = document.createElement('option');
    o.value = k;
    o.textContent = t;
    sel.appendChild(o);
  });
  sel.value = v.type || 'none';
  box.appendChild(sel);

  if (v.type && v.type !== 'none') {
    if (v.type === 'page') {
      const ps = document.createElement('select');
      ps.dataset.path = path + '.value';
      (state.site.pages || []).forEach((pg) => {
        const o = document.createElement('option');
        o.value = pg.id;
        o.textContent = pg.name + (pg.id === state.pageId ? '（当前）' : '');
        ps.appendChild(o);
      });
      ps.value = v.value || (state.site.pages[0] || {}).id || '';
      box.appendChild(ps);
    } else {
      const inp = document.createElement('input');
      inp.type = 'text';
      inp.dataset.path = path + '.value';
      inp.placeholder = v.type === 'anchor' ? '#section' : v.type === 'url' ? 'https://…' : v.type === 'email' ? 'you@example.com' : '电话号码';
      inp.value = v.value || '';
      box.appendChild(inp);
    }
    const chk = document.createElement('label');
    chk.className = 'check';
    chk.innerHTML = '<input type="checkbox" data-path="' + path + '.newTab"' + (v.newTab ? ' checked' : '') + '><span>新标签页打开</span>';
    box.appendChild(chk);
  }
  return box;
}

function fieldNode(f, path, value) {
  if (f.type === 'list') return listNode(f, path, value || []);
  if (f.type === 'action') return actionNode(f, path, value);
  const wrap = document.createElement('div');
  wrap.className = 'field';
  const id = 'f_' + Math.random().toString(36).slice(2, 8);

  if (f.type === 'image') {
    wrap.appendChild(imageControl(f, path, value, id));
    return wrap;
  }
  if (f.type === 'switch') {
    const lab = document.createElement('label');
    lab.className = 'check';
    lab.innerHTML = '<input type="checkbox" id="' + id + '" data-path="' + path + '"' +
      (value ? ' checked' : '') + '><span>' + esc(f.label) + '</span>';
    wrap.appendChild(lab);
    return wrap;
  }

  const label = document.createElement('label');
  label.setAttribute('for', id);
  label.textContent = f.label;
  wrap.appendChild(label);

  let ctrl;
  if (f.type === 'textarea' || f.type === 'lines') {
    ctrl = document.createElement('textarea');
    ctrl.rows = f.rows || (f.type === 'lines' ? 4 : 3);
    ctrl.value = Array.isArray(value) ? value.join('\n') : (value == null ? '' : value);
    if (f.placeholder) ctrl.placeholder = f.placeholder;
  } else if (f.type === 'select') {
    ctrl = document.createElement('select');
    (f.options || []).forEach((o) => {
      const op = document.createElement('option');
      op.value = o;
      op.textContent = o;
      ctrl.appendChild(op);
    });
    ctrl.value = value == null ? (f.options || [])[0] : value;
  } else {
    ctrl = document.createElement('input');
    ctrl.type = 'text';
    ctrl.value = value == null ? '' : value;
    if (f.placeholder) ctrl.placeholder = f.placeholder;
  }
  ctrl.id = id;
  ctrl.dataset.path = path;
  wrap.appendChild(ctrl);
  return wrap;
}

function imageControl(f, path, value, id) {
  const box = document.createElement('div');
  box.className = 'img-field';
  const thumb = document.createElement('div');
  thumb.className = 'thumb' + (value ? ' has' : '');
  if (value) thumb.style.backgroundImage = 'url("' + value + '")';
  else thumb.textContent = '✚';

  const meta = document.createElement('div');
  meta.className = 'img-meta';
  const url = document.createElement('input');
  url.type = 'text';
  url.id = id;
  url.dataset.path = path;
  url.placeholder = 'assets/images/… 或 https://…';
  url.value = value || '';

  const acts = document.createElement('div');
  acts.className = 'img-actions';
  const upload = document.createElement('button');
  upload.type = 'button';
  upload.dataset.upload = path;
  upload.textContent = '上传图片';
  const clear = document.createElement('button');
  clear.type = 'button';
  clear.dataset.clearImg = path;
  clear.textContent = '清除';
  acts.appendChild(upload);
  acts.appendChild(clear);

  const file = document.createElement('input');
  file.type = 'file';
  file.accept = 'image/png,image/jpeg,image/webp,image/gif,image/svg+xml';
  file.style.display = 'none';
  file.dataset.fileFor = path;

  meta.appendChild(url);
  meta.appendChild(acts);
  box.appendChild(thumb);
  box.appendChild(meta);
  box.appendChild(file);
  return box;
}

function listNode(f, path, list) {
  const wrap = document.createElement('div');
  wrap.className = 'field';
  const label = document.createElement('label');
  label.textContent = f.label;
  wrap.appendChild(label);

  const box = document.createElement('div');
  box.className = 'list-field';
  list.forEach((item, i) => box.appendChild(listItem(f, path, i, item, list.length)));
  wrap.appendChild(box);

  if (!f.variants && (!f.max || list.length < f.max)) {
    const add = document.createElement('button');
    add.type = 'button';
    add.className = 'list-add';
    add.dataset.addItem = path;
    add.dataset.listFields = JSON.stringify(f.fields || []);
    add.dataset.max = f.max || 99;
    add.dataset.itemLabel = f.itemLabel || '一项';
    add.textContent = '＋ 添加' + (f.itemLabel || '一项');
    wrap.appendChild(add);
  }
  return wrap;
}

function listItem(f, path, i, item, total) {
  const el = document.createElement('div');
  el.className = 'list-item';
  el.dataset.listPath = path;
  el.dataset.index = i;

  const variants = f.variants || null;
  const kind = variants ? ((item && item.kind) || Object.keys(variants)[0]) : null;
  const vmeta = variants ? (variants[kind] || {}) : null;
  const label = variants ? (vmeta.label || kind) : (f.itemLabel || '一项');

  let head = '<div class="list-item-head" draggable="true" title="拖动排序"><span class="drag-grip">⋮⋮</span><b>' + esc(label) + ' ' + (i + 1) + '</b>';
  if (variants) {
    head += '<select class="var-select" data-variant>' + Object.keys(variants).map((k) =>
      '<option value="' + k + '"' + (k === kind ? ' selected' : '') + '>' +
      esc(variants[k].label) + '</option>').join('') + '</select>';
  }
  head += '<button data-act="up" title="上移">↑</button>' +
    '<button data-act="down" title="下移">↓</button>' +
    '<button data-act="rm" title="删除">✕</button></div>';
  el.innerHTML = head;

  const body = document.createElement('div');
  body.className = 'list-item-body';
  const subFields = variants ? (vmeta.fields || []) : (f.fields || []);
  subFields.forEach((sub) => {
    body.appendChild(fieldNode(sub, path + '.' + i + '.' + sub.key, item ? item[sub.key] : undefined));
  });
  el.appendChild(body);
  return el;
}

/* ---------------------------------------------------------------- theme */

function renderTheme() {
  const t = state.site.theme;
  themePane.innerHTML = '';

  const presets = document.createElement('div');
  presets.className = 'theme-block';
  presets.innerHTML = '<h4>风格预设</h4><div class="presets"></div>';
  const grid = presets.querySelector('.presets');
  (state.schema.presets || []).forEach((p) => {
    const b = document.createElement('button');
    b.className = 'preset';
    b.type = 'button';
    b.dataset.preset = p.key;
    const pal = p.theme.palette;
    b.innerHTML = '<span class="swatch">' +
      ['bg', 'surface', 'ink', 'accent'].map((k) => '<i style="background:' + pal[k] + '"></i>').join('') +
      '</span><b>' + esc(p.label) + '</b><small>' + esc(p.description) + '</small>';
    grid.appendChild(b);
  });
  themePane.appendChild(presets);

  const lang = document.createElement('div');
  lang.className = 'theme-block';
  lang.innerHTML = '<h4>视觉语言</h4><div class="lang-row"></div>';
  (state.schema.styles || []).forEach((st) => {
    const b = document.createElement('button');
    b.className = 'lang-btn' + ((t.style || 'default') === st.key ? ' on' : '');
    b.type = 'button';
    b.dataset.style = st.key;
    b.innerHTML = '<b>' + esc(st.label) + '</b><small>' + esc(st.hint || '') + '</small>';
    lang.querySelector('.lang-row').appendChild(b);
  });
  themePane.appendChild(lang);

  const colors = document.createElement('div');
  colors.className = 'theme-block';
  colors.innerHTML = '<h4>配色</h4>';
  [['bg', '背景'], ['surface', '卡片'], ['ink', '文字'], ['muted', '次要文字'],
    ['primary', '主色'], ['accent', '强调色'], ['border', '描边']].forEach(([key, label]) => {
    const row = document.createElement('div');
    row.className = 'palette-row';
    row.innerHTML = '<span class="lbl">' + label + '</span>';
    const picker = document.createElement('input');
    picker.type = 'color';
    picker.value = t.palette[key] || '#ffffff';
    picker.dataset.themeColor = key;
    const hex = document.createElement('input');
    hex.type = 'text';
    hex.value = t.palette[key] || '';
    hex.dataset.themeHex = key;
    row.appendChild(picker);
    row.appendChild(hex);
    colors.appendChild(row);
  });
  themePane.appendChild(colors);

  const type = document.createElement('div');
  type.className = 'theme-block';
  type.innerHTML = '<h4>字体</h4>';
  [['display', '标题字体'], ['body', '正文字体']].forEach(([key, label]) => {
    const row = document.createElement('div');
    row.className = 'field';
    const lab = document.createElement('label');
    lab.textContent = label;
    const sel = document.createElement('select');
    sel.dataset.themeFont = key;
    (state.schema.fonts || []).forEach((f) => {
      const op = document.createElement('option');
      op.value = f.key;
      op.textContent = f.label;
      sel.appendChild(op);
    });
    sel.value = (t.fonts && t.fonts[key]) || (key === 'display' ? 'grotesk' : 'system');
    row.appendChild(lab);
    row.appendChild(sel);
    type.appendChild(row);
  });
  themePane.appendChild(type);

  const shape = document.createElement('div');
  shape.className = 'theme-block';
  shape.innerHTML = '<h4>版式</h4>';
  shape.appendChild(rangeRow('圆角', 'radius', t.radius, 0, 28, 'px'));
  shape.appendChild(rangeRow('内容宽度', 'maxWidth', t.maxWidth, 880, 1320, 'px'));
  const density = document.createElement('div');
  density.className = 'field';
  density.innerHTML = '<label>区块留白</label>' +
    '<select data-theme-key="density">' +
    '<option value="compact">紧凑</option><option value="comfortable">舒适</option><option value="airy">宽松</option>' +
    '</select>';
  density.querySelector('select').value = t.density || 'comfortable';
  shape.appendChild(density);
  themePane.appendChild(shape);

  const hint = document.createElement('p');
  hint.className = 'hint';
  hint.textContent = state.autosave
    ? '主题改动会立即反映到画布，并自动保存到 site.json。'
    : '主题改动会立即反映到画布；自动保存已关闭，点「保存」或按 Ctrl+S 才会写入 site.json。';
  themePane.appendChild(hint);
}

function rangeRow(labelText, key, value, min, max, unit) {
  const row = document.createElement('div');
  row.className = 'field';
  row.innerHTML = '<label>' + labelText + '</label>' +
    '<div class="range-row"><input type="range" min="' + min + '" max="' + max + '" step="1" ' +
    'value="' + value + '" data-theme-key="' + key + '"><b>' + value + unit + '</b></div>';
  return row;
}

function onColor(hex) {
  let h = String(hex || '#111111').replace('#', '');
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  const lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  return lum > 0.58 ? '#0b0d12' : '#ffffff';
}

function fontStack(key) {
  const f = (state.schema.fonts || []).find((x) => x.key === key);
  return (f && f.stack) || 'sans-serif';
}

function themeVars(t) {
  const p = t.palette;
  const space = { compact: 64, comfortable: 96, airy: 128 }[t.density] || 96;
  return {
    '--bg': p.bg, '--surface': p.surface, '--ink': p.ink, '--muted': p.muted,
    '--primary': p.primary, '--primary-ink': onColor(p.primary),
    '--accent': p.accent, '--border': p.border,
    '--r': (t.radius == null ? 14 : t.radius) + 'px',
    '--maxw': (t.maxWidth == null ? 1120 : t.maxWidth) + 'px',
    '--space': space + 'px',
    '--font-display': fontStack((t.fonts || {}).display),
    '--font-body': fontStack((t.fonts || {}).body),
  };
}

function applyThemeVars() {
  post({ type: 'theme', vars: themeVars(state.site.theme) });
}

/* ---------------------------------------------------------------- saving */

/* History model: a linear timeline of states.
   hist[0] is the state the project was opened with; hist[i] is the state
   after operation i. hpos points at the current state. Any earlier/later
   entry can be restored by clicking it (jumpHistory). */

function pushHistory(label) {
  flushPending();
  state.pendingLabel = label || '编辑';
}

/* Turn the pending operation into a history entry using the current state.
   Consecutive identical labels within MERGE_WINDOW_MS fold into one step
   (slider drags, colour pickers, typing bursts). */
function flushPending() {
  const label = state.pendingLabel;
  if (!label) return false;
  const snap = JSON.stringify(state.site);
  const cur = state.hist[state.hpos];
  if (cur && cur.snap === snap) { state.pendingLabel = null; return false; }
  const hadFuture = state.hpos < state.hist.length - 1;
  if (hadFuture) state.hist.length = state.hpos + 1;   // 新操作丢弃“可重做”分支
  const last = state.hist[state.hpos];
  const now = Date.now();
  // 只有本来就处于最新一步时才合并同名连续操作；从历史中间岔出去的新操作一定是独立一步
  if (!hadFuture && last && state.hpos === state.hist.length - 1 && state.hpos > 0 &&
      last.label === label && now - last.time < MERGE_WINDOW_MS) {
    last.snap = snap;
    last.time = now;
  } else {
    state.hist.push({ label: label, snap: snap, time: now });
    if (state.hist.length > MAX_HISTORY + 1) {
      state.hist.splice(1, state.hist.length - (MAX_HISTORY + 1));
    }
    state.hpos = state.hist.length - 1;
  }
  state.pendingLabel = null;
  updateHist();
  return true;
}

/* Called on every edit: finalises a new step, or folds the change into the
   current step when it is a continuation (more keystrokes, dragging). */
function touchHistory() {
  if (state.pendingLabel) { flushPending(); return; }
  if (state.hpos === state.hist.length - 1) {
    const cur = state.hist[state.hpos];
    if (cur) {
      const snap = JSON.stringify(state.site);
      if (snap !== cur.snap) { cur.snap = snap; renderHistoryList(); }
    }
  }
}

function updateHist() {
  const canUndo = state.hpos > 0;
  const canRedo = state.hpos < state.hist.length - 1;
  undoBtn.disabled = !canUndo;
  redoBtn.disabled = !canRedo;
  const badge = $('#histCount');
  if (badge) {
    const total = state.hist.length - 1;
    badge.textContent = total > 0 ? state.hpos + '/' + total : '';
  }
  if (histPanel && !histPanel.hidden) renderHistoryList();
}

function renderHistoryList() {
  if (!histBody) return;
  const cur = state.hpos;
  histBody.innerHTML = state.hist.map((h, i) => {
    const t = new Date(h.time);
    const hh = [t.getHours(), t.getMinutes(), t.getSeconds()]
      .map((n) => String(n).padStart(2, '0')).join(':');
    const cls = i === cur ? ' cur' : (i > cur ? ' future' : '');
    const tag = i === cur ? '<em class="tag cur-tag">当前</em>'
      : (i > cur ? '<em class="tag future-tag">可重做</em>' : '');
    return '<button type="button" class="hist-item' + cls + '" data-pos="' + i + '" title="' + esc(h.label) + '">' +
      '<i class="dot"></i><span class="idx">' + i + '</span>' +
      '<span class="lb">' + esc(h.label) + '</span>' + tag +
      '<time>' + hh + '</time></button>';
  }).join('');
  const sub = $('#histSub');
  if (sub) {
    sub.textContent = '可撤回 ' + cur + ' 步 · 可重做 ' + (state.hist.length - 1 - cur) + ' 步';
  }
  const curEl = histBody.querySelector('.hist-item.cur');
  if (curEl) curEl.scrollIntoView({ block: 'nearest' });
}

function openHistory() {
  if (!histPanel) return;
  flushPending();
  histPanel.hidden = false;
  histBtn.classList.add('on');
  renderHistoryList();
}

function closeHistory() {
  if (!histPanel) return;
  histPanel.hidden = true;
  histBtn.classList.remove('on');
}

/* Restore the state at timeline position `pos` — this is how undo, redo and
   "click any step" all work. Steps after pos stay listed as redo-able. */
function jumpHistory(pos) {
  flushPending();
  if (pos < 0 || pos >= state.hist.length || pos === state.hpos) { updateHist(); return; }
  state.hpos = pos;
  state.site = JSON.parse(state.hist[pos].snap);
  state.pendingLabel = null;
  state.snapped = false;
  if (!state.site.pages.some((p) => p.id === state.pageId)) {
    state.pageId = ((state.site.pages || [])[0] || {}).id || null;
  }
  if (!pageSections().some((s) => s.id === state.selectedId)) {
    state.selectedId = (pageSections()[0] || {}).id || null;
  }
  renderPageBar();
  renderAll();
  updateHist();
  scheduleSave(true);
  toast('第 ' + pos + ' 步：' + state.hist[pos].label);
}

/* ------------------------------------------------------- autosave / dirty */

function updateSaveUI() {
  if (saveBtn) {
    saveBtn.classList.toggle('dirty', state.dirty);
    saveBtn.title = state.dirty
      ? '有未保存的修改 — 点击保存到 site.json (Ctrl+S)'
      : '保存到 site.json (Ctrl+S)';
  }
  if (autosaveChk) autosaveChk.checked = state.autosave;
  document.body.classList.toggle('autosave-off', !state.autosave);
}

function setDirty(v) {
  state.dirty = !!v;
  updateSaveUI();
}

function setAutosave(on, persist) {
  state.autosave = !!on;
  if (!state.autosave) {
    // 关闭自动保存：取消还没触发的自动保存，改动只留在内存里
    if (state.saveTimer) { clearTimeout(state.saveTimer); state.saveTimer = null; }
    if (state.dirty) setStatus('未保存的修改', 'warn');
  } else {
    // 开启自动保存：把挂起的修改立刻写入 site.json
    if (state.dirty) {
      clearTimeout(state.saveTimer);
      saveExplicit();
    }
  }
  updateSaveUI();
  if (state.site && state.schema) renderTheme();
  toast(state.autosave ? '已开启自动保存：修改会自动写入 site.json' : '已关闭自动保存：修改只在点击「保存」或 Ctrl+S 时写入');
  if (persist !== false) {
    fetch('/api/prefs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ autosave: state.autosave }),
    }).catch(() => {});
  }
}

function scheduleSave(reload) {
  if (!state.site) return;
  if (reload) state.needReload = true;
  touchHistory();
  setDirty(true);
  if (!state.autosave) {
    // 自动保存已关闭：绝不写盘，只把结构变化推到内存预览（/live/）
    if (state.saveTimer) { clearTimeout(state.saveTimer); state.saveTimer = null; }
    setStatus('未保存的修改', 'warn');
    if (state.needReload) scheduleLiveRefresh(420);
    return;
  }
  setStatus('编辑中…');
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(save, 550);
}

/* Explicit save (button / Ctrl+S / export / turning auto-save back on):
   ends the current edit gesture, so further edits start a new history step. */
function saveExplicit() {
  state.snapped = false;
  return save();
}

async function save() {
  if (!state.site) return false;
  if (state.saveTimer) { clearTimeout(state.saveTimer); state.saveTimer = null; }
  clearTimeout(state.liveTimer);
  state.liveTimer = null;
  flushPending();
  setStatus('保存中…');
  try {
    const res = await fetch('/api/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ site: state.site }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || '保存失败');
    state.live = null;           // 磁盘已与内存一致，不再需要内存预览
    setDirty(false);
    const warns = data.warnings || [];
    setStatus('已保存' + (warns.length ? ' · ' + warns.length + ' 条提示' : ''), warns.length ? 'warn' : '');
    if (state.needReload) reloadFrame();
    return true;
  } catch (e) {
    setStatus('保存失败', 'err');
    toast(e.message);
    return false;
  }
}

/* ---------------------------------------------------- live preview (memory) */

let liveSeq = 0;

function scheduleLiveRefresh(delay) {
  clearTimeout(state.liveTimer);
  state.liveTimer = setTimeout(() => { state.liveTimer = null; liveRefresh(); }, delay == null ? 420 : delay);
}

/* Render the unsaved site snapshot in server memory (/live/) without touching
   site.json or the page files on disk. */
async function pushLive() {
  const seq = ++liveSeq;
  try {
    const res = await fetch('/api/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ site: state.site }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || '预览更新失败');
    if (seq !== liveSeq) return true;
    state.live = { token: data.token, files: data.files || [] };
    return true;
  } catch (e) {
    setStatus('预览更新失败', 'err');
    toast(e.message);
    return false;
  }
}

async function liveRefresh() {
  if (!state.site || state.autosave) return true;
  clearTimeout(state.liveTimer);
  state.liveTimer = null;
  const ok = await pushLive();
  if (ok && state.needReload) reloadFrame();
  return ok;
}

/* Rebuild the canvas right now: writes site.json only when auto-save is on;
   otherwise it only refreshes the in-memory preview. */
async function rebuildNow() {
  if (state.saveTimer) { clearTimeout(state.saveTimer); state.saveTimer = null; }
  if (state.autosave) return save();
  setDirty(true);
  state.needReload = true;
  const ok = await pushLive();
  if (ok && state.needReload) reloadFrame();
  return ok;
}

function reloadFrame() {
  state.needReload = false;
  try { state.restoreScroll = frame.contentWindow.scrollY || 0; } catch (e) { state.restoreScroll = 0; }
  loadFrame();
}

function loadFrame() {
  const file = pageFile(state.pageId);
  const useLive = !state.autosave && state.live && (state.live.files || []).indexOf(file) >= 0;
  const base = useLive ? '/live/' : '/preview/';
  const q = state.mode === 'preview' ? '?v=' : '?edit=1&v=';
  const stamp = (useLive ? state.live.token + '-' : '') + Date.now();
  frame.src = base + file + q + stamp;
}

/* ------------------------------------------------------------- mutations */

function selectSection(id, scroll = false, flashPane) {
  state.selectedId = id;
  renderList();
  renderInspector();
  if (state.tab !== 'content') switchTab('content');
  const li = sectionList.querySelector('.sec-item[data-id="' + id + '"]');
  if (li) li.scrollIntoView({ block: 'nearest' });
  contentPane.scrollTop = 0;
  if (flashPane) flash(contentPane.querySelector('.pane-head'));
  post({ type: 'select', id: id });
  if (scroll !== false) post({ type: 'scroll', id: id });
}

function commit(fn, label) {
  pushHistory(label || '编辑');
  fn();
  renderList();
  renderInspector();
  scheduleSave(true);
}

function addElementSection(kind) {
  const comp = compOf('blocks');
  const meta = (state.schema.elements || []).find((e) => e.type === kind);
  if (!comp.type || !meta) return;
  $('#addModal').hidden = true;
  commit(() => {
    const sec = {
      id: 'blocks-' + Math.random().toString(36).slice(2, 7),
      type: 'blocks',
      hidden: false,
      props: deep(comp.defaults),
    };
    sec.props.title = '';
    sec.props.eyebrow = '';
    sec.props.text = '';
    sec.props.items = [deep(meta.defaults)];
    pageSections().push(sec);
    state.selectedId = sec.id;
  }, '添加区块「' + (comp.label || '自由区块') + '」');
}

function addSection(type) {
  const comp = compOf(type);
  if (!comp.type) return;
  commit(() => {
    const sec = {
      id: type + '-' + Math.random().toString(36).slice(2, 7),
      type: type,
      hidden: false,
      props: deep(comp.defaults),
    };
    pageSections().push(sec);
    state.selectedId = sec.id;
  }, '添加区块「' + (comp.label || type) + '」');
  $('#addModal').hidden = true;
}

function sectionAct(act, id) {
  const sections = pageSections();
  const idx = sections.findIndex((s) => s.id === id);
  if (idx < 0) return;
  const nm = sectionLabel(sections[idx]);
  if (act === 'del') {
    commit(() => {
      sections.splice(idx, 1);
      const next = sections[Math.max(0, idx - 1)];
      state.selectedId = next ? next.id : null;
    }, '删除区块「' + nm + '」');
  } else if (act === 'dup') {
    commit(() => {
      const copy = deep(sections[idx]);
      copy.id = copy.type + '-' + Math.random().toString(36).slice(2, 7);
      sections.splice(idx + 1, 0, copy);
      state.selectedId = copy.id;
    }, '复制区块「' + nm + '」');
  } else if (act === 'hide') {
    commit(() => { sections[idx].hidden = !sections[idx].hidden; },
      (sections[idx].hidden ? '显示区块「' : '隐藏区块「') + nm + '」');
  } else if (act === 'up' && idx > 0) {
    commit(() => {
      const [s] = sections.splice(idx, 1);
      sections.splice(idx - 1, 0, s);
    }, '上移区块「' + nm + '」');
  } else if (act === 'down' && idx < sections.length - 1) {
    commit(() => {
      const [s] = sections.splice(idx, 1);
      sections.splice(idx + 1, 0, s);
    }, '下移区块「' + nm + '」');
  }
}

function previewPx(value) {
  const n = Math.round(Number(value) || 0);
  return Math.max(-2000, Math.min(2000, n));
}

function updatePreviewPosition(sec, idx) {
  const item = ((sec.props || {}).items || [])[idx];
  if (!item) return;
  const x = previewPx(item.x);
  const y = previewPx(item.y);
  let doc;
  try { doc = frame.contentDocument; } catch (e) { return; }
  if (!doc) return;
  const el = doc.querySelector('[data-el="props.items.' + idx + '"]');
  if (!el) return;
  el.setAttribute('data-x', String(x));
  el.setAttribute('data-y', String(y));
  el.style.transform = (x || y) ? 'translate(' + x + 'px,' + y + 'px)' : '';
}

function applyLive(path, value) {
  if (path.indexOf('theme.') === 0) { applyThemeVars(); return; }
  const m = path.match(/^pages\.(\d+)\.sections\.(\d+)\.(.+)$/);
  if (!m) { state.needReload = true; return; }
  const pg = state.site.pages[Number(m[1])];
  const sec = pg && pg.sections[Number(m[2])];
  if (!sec) return;
  const rel = m[3];
  const pos = rel.match(/^props\.items\.(\d+)\.(x|y)$/);
  if (pos) { updatePreviewPosition(sec, Number(pos[1])); return; }
  if (/\.(media|image|avatar)$/.test(rel)) { state.needReload = true; return; }
  if (/\.body$/.test(rel)) { state.needReload = true; return; }
  let doc;
  try { doc = frame.contentDocument; } catch (e) { return; }
  if (!doc) return;
  const el = doc.querySelector('[data-section="' + sec.id + '"] [data-field="' + rel + '"]');
  if (!el) { state.needReload = true; return; }
  el.innerHTML = esc(value).replace(/\n/g, '<br>');
}

function syncInspector(path, value) {
  const input = contentPane.querySelector('[data-path="' + path + '"]');
  if (input && input.type !== 'checkbox' && input.value !== String(value)) input.value = value;
  const thumb = contentPane.querySelector('[data-path="' + path + '"]');
  if (thumb && /\.(media|image|avatar)$/.test(path)) {
    const box = thumb.closest('.img-field');
    if (box) {
      const t = box.querySelector('.thumb');
      t.style.backgroundImage = value ? 'url("' + value + '")' : '';
      t.textContent = value ? '' : '✚';
      t.classList.toggle('has', !!value);
    }
  }
}

/* ----------------------------------------------------------------- events */

function bind() {
  const brand = $('#brandHome');
  if (brand) brand.addEventListener('click', () => {
    if (window.parent !== window) {
      window.parent.postMessage({ type: 'webpage-studio-home' }, '*');
    } else {
      window.location.href = '/';
    }
  });

  let dragItem = null;
  contentPane.addEventListener('dragstart', (e) => {
    const grip = e.target.closest('.list-item-head[draggable]');
    if (!grip) return;
    dragItem = grip.closest('.list-item');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', dragItem.dataset.index);
    dragItem.classList.add('dragging');
  });
  contentPane.addEventListener('dragover', (e) => {
    if (!dragItem) return;
    const target = e.target.closest('.list-item');
    if (target && target !== dragItem) { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; }
  });
  contentPane.addEventListener('drop', (e) => {
    if (!dragItem) return;
    const target = e.target.closest('.list-item');
    e.preventDefault();
    const from = Number(dragItem.dataset.index);
    const to = Number(target && target.dataset.index);
    const movedLabel = itemLabelOf(dragItem);
    dragItem.classList.remove('dragging');
    dragItem = null;
    if (!Number.isInteger(from) || !Number.isInteger(to) || from === to || !target) return;
    const m = /^pages\.(\d+)\.sections\.(\d+)\.props\.items$/.exec(target.dataset.listPath || '');
    if (!m) return;
    const arr = ((state.site.pages[+m[1]].sections[+m[2]].props || {}).items) || [];
    if (from < 0 || to < 0 || from >= arr.length || to >= arr.length) return;
    pushHistory('调整「' + movedLabel + '」顺序');
    arr.splice(to, 0, arr.splice(from, 1)[0]);
    renderInspector();
    scheduleSave(true);
    toast('元素顺序已更新');
  });
  contentPane.addEventListener('dragend', () => {
    if (dragItem) { dragItem.classList.remove('dragging'); dragItem = null; }
  });

  // section list
  sectionList.addEventListener('click', (e) => {
    const li = e.target.closest('.sec-item');
    if (!li) return;
    const btn = e.target.closest('[data-act]');
    if (btn) { sectionAct(btn.dataset.act, li.dataset.id); return; }
    selectSection(li.dataset.id);
  });

  // drag & drop reorder
  let dragId = null;
  sectionList.addEventListener('dragstart', (e) => {
    const li = e.target.closest('.sec-item');
    if (!li) return;
    dragId = li.dataset.id;
    li.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', dragId);
  });
  sectionList.addEventListener('dragend', () => {
    dragId = null;
    $$('.sec-item', sectionList).forEach((n) => n.classList.remove('dragging', 'drop-before', 'drop-after'));
  });
  sectionList.addEventListener('dragover', (e) => {
    e.preventDefault();
    const li = e.target.closest('.sec-item');
    if (!li || !dragId || li.dataset.id === dragId) return;
    $$('.sec-item', sectionList).forEach((n) => n.classList.remove('drop-before', 'drop-after'));
    const r = li.getBoundingClientRect();
    li.classList.add(e.clientY < r.top + r.height / 2 ? 'drop-before' : 'drop-after');
  });
  sectionList.addEventListener('drop', (e) => {
    e.preventDefault();
    const li = e.target.closest('.sec-item');
    if (!li || !dragId || li.dataset.id === dragId) return;
    const before = li.classList.contains('drop-before');
    const list = pageSections();
    const from = list.findIndex((s) => s.id === dragId);
    const to = list.findIndex((s) => s.id === li.dataset.id);
    if (from < 0 || to < 0) return;
    state.selectedId = dragId;
    commit(() => {
      const [moved] = list.splice(from, 1);
      const insert = from < to ? to - 1 : to;
      list.splice(before ? insert : insert + 1, 0, moved);
    }, '调整区块顺序');
  });

  // inspector inputs
  contentPane.addEventListener('focusin', (e) => {
    if (e.target.matches('[data-path]')) {
      state.snapped = false;
    }
  });
  contentPane.addEventListener('input', (e) => {
    const el = e.target.closest('[data-path]');
    if (!el) return;
    if (!state.snapped) { pushHistory('修改「' + fieldLabel(el) + '」'); state.snapped = true; }
    let value;
    if (el.type === 'checkbox') value = el.checked;
    else value = el.value;
    const path = el.dataset.path;
    setPath(state.site, path, value);
    applyLive(path, value);
    scheduleSave();
  });
  contentPane.addEventListener('change', (e) => {
    const at = e.target.closest('[data-action-type]');
    if (at) {
      const base = at.dataset.actionType;
      pushHistory('修改「' + fieldLabel(at) + '」');
      setPath(state.site, base + '.type', at.value);
      if (!getPath(state.site, base + '.value')) {
        setPath(state.site, base + '.value', at.value === 'page' ? ((state.site.pages[0] || {}).id || '') : '');
      }
      renderInspector();
      scheduleSave(true);
      return;
    }
    const vs = e.target.closest('[data-variant]');
    if (vs) {
      const item = vs.closest('.list-item');
      const listPath = item.dataset.listPath;
      const idx = Number(item.dataset.index);
      const list = getPath(state.site, listPath) || [];
      const cur = list[idx];
      const meta = (state.schema.elements || []).find((x) => x.type === vs.value);
      if (!cur || !meta) return;
      pushHistory('切换元素类型：' + (meta.label || vs.value));
      cur.kind = vs.value;
      Object.keys(meta.defaults).forEach((k) => {
        if (cur[k] === undefined) cur[k] = deep(meta.defaults[k]);
      });
      renderInspector();
      scheduleSave(true);
      return;
    }

    const el = e.target.closest('[data-path]');
    if (!el) return;
    if (el.type === 'checkbox' || el.tagName === 'SELECT') {
      if (!state.snapped) { pushHistory('修改「' + fieldLabel(el) + '」'); state.snapped = true; }
      const path = el.dataset.path;
      const value = el.type === 'checkbox' ? el.checked : el.value;
      setPath(state.site, path, value);
      applyLive(path, value);
      scheduleSave(path.indexOf('image') > -1 || path.indexOf('avatar') > -1);
    }
  });

  // list add / item actions / image upload
  contentPane.addEventListener('click', (e) => {
    const manageEl = e.target.closest('[data-manage-el]');
    if (manageEl) { openElementModal(); return; }
    const addEl = e.target.closest('[data-add-el]');
    if (addEl) { addElement(addEl.dataset.addEl); return; }

    const add = e.target.closest('[data-addItem]');
    if (add) {
      const path = add.dataset.addItem;
      const fields = JSON.parse(add.dataset.listFields || '[]');
      const current = getPath(state.site, path) || [];
      if (current.length >= Number(add.dataset.max)) return;
      const template = current[0] ? deep(current[0]) : {};
      if (!current[0]) {
        fields.forEach((f) => {
          template[f.key] = f.type === 'switch' ? false : f.type === 'list' ? [] : '';
        });
      }
      pushHistory('添加' + (add.dataset.itemLabel || '一项'));
      current.push(template);
      setPath(state.site, path, current);
      renderInspector();
      scheduleSave(true);
      return;
    }

    const rm = e.target.closest('[data-act="rm"]');
    if (rm) {
      const item = rm.closest('.list-item');
      const path = item.dataset.listPath;
      const idx = Number(item.dataset.index);
      pushHistory('删除「' + itemLabelOf(item) + '」');
      const list = getPath(state.site, path) || [];
      list.splice(idx, 1);
      renderInspector();
      scheduleSave(true);
      return;
    }

    const mv = e.target.closest('.list-item-head [data-act]');
    if (mv && mv.dataset.act !== 'rm') {
      const item = mv.closest('.list-item');
      const path = item.dataset.listPath;
      const idx = Number(item.dataset.index);
      const list = getPath(state.site, path) || [];
      const target = mv.dataset.act === 'up' ? idx - 1 : idx + 1;
      if (target < 0 || target >= list.length) return;
      pushHistory((mv.dataset.act === 'up' ? '上移「' : '下移「') + itemLabelOf(item) + '」');
      const [m] = list.splice(idx, 1);
      list.splice(target, 0, m);
      renderInspector();
      scheduleSave(true);
      return;
    }

    const upload = e.target.closest('[data-upload]');
    if (upload) {
      const box = upload.closest('.img-field');
      const file = box.querySelector('input[type=file]');
      file.click();
      return;
    }

    const clear = e.target.closest('[data-clearImg]');
    if (clear) {
      const path = clear.dataset.clearImg;
      pushHistory('清除' + fieldLabel(clear));
      setPath(state.site, path, '');
      const box = clear.closest('.img-field');
      const url = box.querySelector('[data-path]');
      url.value = '';
      box.querySelector('.thumb').style.backgroundImage = '';
      box.querySelector('.thumb').textContent = '✚';
      box.querySelector('.thumb').classList.remove('has');
      scheduleSave(true);
      return;
    }

    const secAct = e.target.closest('[data-sec-act]');
    if (secAct && state.selectedId) {
      sectionAct(secAct.dataset.secAct, state.selectedId);
    }
  });

  contentPane.addEventListener('change', async (e) => {
    const file = e.target.closest('input[type=file]');
    if (!file || !file.files || !file.files[0]) return;
    const path = file.dataset.fileFor;
    const f = file.files[0];
    if (f.size > 12 * 1024 * 1024) { toast('图片超过 12 MB'); return; }
    const dataUrl = await new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.onerror = reject;
      r.readAsDataURL(f);
    });
    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: f.name, data: dataUrl }),
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || '上传失败');
      pushHistory('上传图片');
      setPath(state.site, path, data.url);
      syncInspector(path, data.url);
      const box = file.closest('.img-field');
      if (box) {
        const thumb = box.querySelector('.thumb');
        thumb.style.backgroundImage = 'url("' + data.url + '")';
        thumb.textContent = '';
        thumb.classList.add('has');
        const u = box.querySelector('[data-path]');
        if (u) u.value = data.url;
      }
      scheduleSave(true);
      toast('图片已加入项目');
    } catch (err) {
      toast(err.message);
    }
  });

  // theme panel
  themePane.addEventListener('click', (e) => {
    const langBtn = e.target.closest('[data-style]');
    if (langBtn) {
      const next = langBtn.dataset.style;
      if ((state.site.theme.style || 'default') === next) return;
      const st = (state.schema.styles || []).find((x) => x.key === next);
      pushHistory('切换排版：' + (st ? st.label : next));
      state.site.theme.style = next;
      renderTheme();
      state.needReload = true;
      rebuildNow().then(() => {
        setStatus(next === 'premium' ? '已切换到 Premium 排版' : '已切换回标准排版', state.dirty ? 'warn' : '');
      });
      return;
    }

    const preset = e.target.closest('[data-preset]');
    if (preset) {
      const p = (state.schema.presets || []).find((x) => x.key === preset.dataset.preset);
      if (!p) return;
      pushHistory('应用主题预设：' + p.label);
      const before = state.site.theme.style || 'default';
      state.site.theme = deep(p.theme);
      renderTheme();
      applyThemeVars();
      // a preset can switch the visual language; that changes markup, so rebuild
      if ((state.site.theme.style || 'default') !== before) {
        state.needReload = true;
        rebuildNow();
      } else {
        scheduleSave(true);
      }
      return;
    }
  });
  themePane.addEventListener('input', (e) => {
    const color = e.target.closest('[data-themeColor]');
    const hex = e.target.closest('[data-themeHex]');
    const key = e.target.closest('[data-theme-key]');
    const font = e.target.closest('[data-themeFont]');
    if (color) {
      pushHistory('修改颜色·' + (paletteLabel(color) || color.dataset.themeColor));
      state.site.theme.palette[color.dataset.themeColor] = color.value;
      const row = color.closest('.palette-row');
      row.querySelector('[data-themeHex]').value = color.value;
      applyThemeVars();
      scheduleSave();
    } else if (hex) {
      const v = hex.value.trim();
      if (!/^#?[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$/.test(v)) return;
      const val = v[0] === '#' ? v : '#' + v;
      pushHistory('修改颜色·' + (paletteLabel(hex) || hex.dataset.themeHex));
      state.site.theme.palette[hex.dataset.themeHex] = val;
      hex.closest('.palette-row').querySelector('[data-themeColor]').value = val;
      applyThemeVars();
      scheduleSave();
    } else if (key) {
      const tk = key.dataset.themeKey;
      if (tk === 'radius' || tk === 'maxWidth') {
        pushHistory('调整' + (tk === 'radius' ? '圆角' : '内容宽度'));
        const val = Number(key.value);
        state.site.theme[tk] = val;
        key.closest('.range-row').querySelector('b').textContent = val + 'px';
      } else {
        pushHistory('调整区块留白');
        state.site.theme[tk] = key.value;
      }
      applyThemeVars();
      scheduleSave();
    } else if (font) {
      const frow = font.closest('.field');
      const fl = frow ? frow.querySelector('label') : null;
      pushHistory('修改字体·' + ((fl && fl.textContent) || font.dataset.themeFont));
      state.site.theme.fonts = state.site.theme.fonts || {};
      state.site.theme.fonts[font.dataset.themeFont] = font.value;
      applyThemeVars();
      scheduleSave();
    }
  });

  // tabs
  $$('.tabs button').forEach((b) => b.addEventListener('click', () => switchTab(b.dataset.tab)));
  $('#themeBtn').addEventListener('click', () => {
    switchTab('theme');
    themePane.scrollTop = 0;
  });

  // mode + viewport
  $('#modeSeg').addEventListener('click', (e) => {
    const b = e.target.closest('[data-mode]');
    if (b) setMode(b.dataset.mode);
  });
  viewportBar.addEventListener('click', (e) => {
    const p = e.target.closest('[data-vp]');
    if (p) {
      state.vp = { w: Number(p.dataset.vp), h: Number(p.dataset.vph) };
      state.vpKind = p.dataset.kind || null;
      applyViewport();
    }
    if (e.target.closest('#vpFit')) fitViewport();
  });
  ['vpW', 'vpH'].forEach((id) => {
    const input = $('#' + id);
    input.addEventListener('input', () => {
      const w = Number($('#vpW').value) || state.vp.w;
      const h = Number($('#vpH').value) || state.vp.h;
      state.vp = { w: clamp(w, 320, 2400), h: clamp(h, 320, 3000) };
      state.vpKind = null;  // typed sizes fall back to the width rule
      applyViewport();
    });
  });
  $('#emptyAdd').addEventListener('click', openAdd);
  bindResize();

  // top actions
  $('#undoBtn').addEventListener('click', undo);
  $('#redoBtn').addEventListener('click', redo);
  if (autosaveChk) {
    autosaveChk.addEventListener('change', () => setAutosave(autosaveChk.checked));
  }
  if (saveBtn) {
    saveBtn.addEventListener('click', () => saveExplicit());
  }
  if (histBtn) {
    histBtn.addEventListener('click', () => {
      if (histPanel.hidden) openHistory(); else closeHistory();
    });
  }
  $('#histClose').addEventListener('click', closeHistory);
  histBody.addEventListener('click', (e) => {
    const it = e.target.closest('.hist-item[data-pos]');
    if (it) jumpHistory(Number(it.dataset.pos));
  });
  document.addEventListener('pointerdown', (e) => {
    if (!histPanel || histPanel.hidden) return;
    if (e.target.closest('#histPanel') || e.target.closest('#histBtn')) return;
    closeHistory();
  });
  $('#exportBtn').addEventListener('click', async () => {
    // 导出读取磁盘上的 site.json，所以先保存（自动保存关闭时也是显式保存一次）
    const ok = await saveExplicit();
    if (ok) window.location.href = '/api/export?download=1';
  });

  // pages
  $('#pageSelect').addEventListener('change', (e) => switchPage(e.target.value));
  $('#pageAdd').addEventListener('click', () => openPageModal('add'));
  $('#pageManage').addEventListener('click', () => openPageModal('manage'));
  $('#closePage').addEventListener('click', () => { $('#pageModal').hidden = true; });
  $('#pageModal').addEventListener('click', (e) => { if (e.target.id === 'pageModal') $('#pageModal').hidden = true; });
  $('#pageBody').addEventListener('click', onPageAction);
  $('#pageFoot').addEventListener('click', onPageFoot);
  $('#closeElement').addEventListener('click', () => { $('#elementModal').hidden = true; });
  $('#elementModal').addEventListener('click', (e) => { if (e.target.id === 'elementModal') $('#elementModal').hidden = true; });
  $('#elementBody').addEventListener('click', onElementAction);

  // panel splitters
  bindSplitters();

  // keep the device shell fitted when the stage resizes (preview bar, window)
  if (window.ResizeObserver) {
    let raf = 0;
    new ResizeObserver(() => {
      if (state.mode !== 'preview') return;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(applyViewport);
    }).observe(stageInner);
  }
  frame.addEventListener('load', () => {
    if (state.mode === 'preview') applyViewport();
  });

  // add modal
  $('#addBtn').addEventListener('click', openAdd);
  $('#closeAdd').addEventListener('click', () => { $('#addModal').hidden = true; });
  $('#addModal').addEventListener('click', (e) => {
    if (e.target.id === 'addModal') $('#addModal').hidden = true;
    const elCard = e.target.closest('[data-add-element]');
    if (elCard) { addElementSection(elCard.dataset.addElement); return; }
    const card = e.target.closest('[data-add]');
    if (card) addSection(card.dataset.add);
  });

  // preview bridge
  window.addEventListener('message', onPreviewMessage);
  frame.addEventListener('load', onFrameLoad);

  // keyboard
  document.addEventListener('keydown', (e) => {
    const meta = e.ctrlKey || e.metaKey;
    const k = (e.key || '').toLowerCase();
    if (meta && k === 'z') {
      e.preventDefault();
      if (e.shiftKey) redo(); else undo();
    } else if (meta && k === 'y') {
      e.preventDefault();
      redo();
    } else if (meta && k === 's') {
      e.preventDefault();
      saveExplicit();
    } else if (e.key === 'Escape') {
      $('#addModal').hidden = true;
      closeHistory();
      if (state.mode === 'preview') setMode('edit');
    }
  });
}

function clamp(v, min, max) {
  return Math.min(max, Math.max(min, v));
}

async function setMode(mode) {
  if (!state.site || mode === state.mode) return;
  state.mode = mode;
  app.classList.toggle('preview', mode === 'preview');
  $$('#modeSeg button').forEach((b) => b.classList.toggle('on', b.dataset.mode === mode));
  viewportBar.hidden = mode !== 'preview';
  emptyStage.hidden = true;
  clearTimeout(state.saveTimer);
  state.saveTimer = null;
  clearTimeout(state.liveTimer);
  state.liveTimer = null;
  if (mode === 'preview') closeHistory();

  if (mode === 'preview') {
    if (state.autosave) {
      await save();
    } else if (state.dirty) {
      // 自动保存关闭：不写盘，只把当前状态推到内存预览（/live/）
      await pushLive();
    }
    state.needReload = false;
    applyViewport();
    loadFrame();
    requestAnimationFrame(() => { applyViewport(); requestAnimationFrame(applyViewport); });
    setStatus('预览模式 · 可交互');
  } else {
    resetViewport();
    state.needReload = false;
    loadFrame();
    renderAll();
    setStatus(state.dirty ? '未保存的修改' : '已保存', state.dirty ? 'warn' : '');
  }
}

function frameKind(w, hint) {
  if (hint) return hint;
  if (w <= 480) return 'phone';
  if (w <= 1120) return 'tablet';
  if (w <= 1600) return 'laptop';
  return 'desktop';
}

function applyViewport() {
  const kind = frameKind(state.vp.w, state.vpKind);
  state.frameKind = kind;
  deviceShell.dataset.kind = kind;
  devScreen.style.width = state.vp.w + 'px';
  devScreen.style.height = state.vp.h + 'px';

  const w = $('#vpW');
  const h = $('#vpH');
  if (w && document.activeElement !== w) w.value = state.vp.w;
  if (h && document.activeElement !== h) h.value = state.vp.h;

  // measure the shell at 1:1, then scale it down to fit the stage
  deviceShell.style.transform = 'none';
  const totalW = deviceShell.offsetWidth || state.vp.w;
  const totalH = deviceShell.offsetHeight || state.vp.h;
  const availW = Math.max(240, (stageInner.clientWidth || 800) - 48);
  const availH = Math.max(240, (stageInner.clientHeight || 700) - 48);
  const scale = Math.min(1, availW / totalW, availH / totalH);
  state.scale = scale;
  deviceShell.style.transform = scale < 1 ? 'scale(' + scale + ')' : 'none';
  deviceFit.style.width = Math.round(totalW * scale) + 'px';
  deviceFit.style.height = Math.round(totalH * scale) + 'px';

  const badge = $('#vpScale');
  if (badge) badge.textContent = Math.round(scale * 100) + '%';

  try { localStorage.setItem('ws.vp', JSON.stringify(state.vp)); } catch (e) {}
  $$('.vp-presets button').forEach((b) => {
    b.classList.toggle('on', Number(b.dataset.vp) === state.vp.w && Number(b.dataset.vph) === state.vp.h);
  });
  const open = $('#vpOpen');
  if (open) open.href = '/preview/' + pageFile(state.pageId) + '?v=' + Date.now();
}

function fitViewport() {
  const availW = Math.max(240, (stageInner.clientWidth || 800) - 48);
  const availH = Math.max(240, (stageInner.clientHeight || 700) - 48);
  deviceShell.style.transform = 'none';
  const chromeW = deviceShell.offsetWidth - state.vp.w;
  const chromeH = deviceShell.offsetHeight - state.vp.h;
  state.vp = {
    w: clamp(Math.round(availW - chromeW), 320, 2400),
    h: clamp(Math.round(availH - chromeH), 320, 3000),
  };
  applyViewport();
}

function resetViewport() {
  deviceShell.style.transform = 'none';
  deviceShell.style.width = '';
  deviceShell.style.height = '';
  devScreen.style.width = '';
  devScreen.style.height = '';
  deviceFit.style.width = '';
  deviceFit.style.height = '';
}

function bindResize() {
  window.addEventListener('resize', () => {
    if (state.mode === 'preview') applyViewport();
  });
  const handle = $('#resizeHandle');
  let drag = null;
  handle.addEventListener('pointerdown', (e) => {
    if (state.mode !== 'preview') return;
    e.preventDefault();
    drag = { x: e.clientX, y: e.clientY, w: state.vp.w, h: state.vp.h };
    try { handle.setPointerCapture(e.pointerId); } catch (err) {}
  });
  window.addEventListener('pointermove', (e) => {
    if (!drag) return;
    const k = state.scale || 1;
    state.vp = {
      w: clamp(Math.round(drag.w + (e.clientX - drag.x) / k), 320, 2400),
      h: clamp(Math.round(drag.h + (e.clientY - drag.y) / k), 320, 3000),
    };
    applyViewport();
  });
  window.addEventListener('pointerup', () => { drag = null; });
}

/* ------------------------------------------------------------------ pages */

function renderPageBar() {
  const sel = $('#pageSelect');
  if (!sel || !state.site) return;
  sel.innerHTML = (state.site.pages || []).map((pg, i) =>
    '<option value="' + pg.id + '">' + esc(pg.name) + (i === 0 ? ' · 首页' : '') + '</option>').join('');
  sel.value = state.pageId;
}

async function switchPage(id) {
  if (!state.site || id === state.pageId) return;
  if (state.autosave) {
    clearTimeout(state.saveTimer);
    state.saveTimer = null;
    await save();
  } else if (state.dirty) {
    // 自动保存关闭：不写盘，只保证内存预览里是最新的全部页面
    clearTimeout(state.liveTimer);
    state.liveTimer = null;
    await pushLive();
  }
  state.needReload = false;
  state.pageId = id;
  normalizeFiles();
  state.selectedId = (pageSections()[0] || {}).id || null;
  renderPageBar();
  renderAll();
  loadFrame();
}

function openPageModal(mode) {
  state.pageModalMode = mode;
  const body = $('#pageBody');
  const foot = $('#pageFoot');
  const pages = state.site.pages || [];
  if (mode === 'add') {
    $('#pageModalTitle').textContent = '新建页面';
    body.innerHTML =
      '<div class="fld"><span>页面名称</span><input type="text" id="npName" value="新页面"></div>' +
      '<label class="check"><input type="checkbox" id="npCopy"><span>复制当前页面的所有区块</span></label>' +
      '<label class="check"><input type="checkbox" id="npNav" checked><span>显示在导航中</span></label>' +
      '<p class="hintline">页面文件会自动命名为 <code>页面标识.html</code>，首页始终是 index.html。</p>';
    foot.innerHTML = '<button class="ghost-btn" id="pgCancel">取消</button><button class="primary-btn" id="pgCreate">创建页面</button>';
    setTimeout(() => { const n = $('#npName'); if (n) { n.focus(); n.select(); } }, 30);
  } else {
    $('#pageModalTitle').textContent = '页面管理';
    body.innerHTML = '<div class="page-list">' + pages.map((pg, i) =>
      '<div class="page-row" data-page-row="' + pg.id + '">' +
      '<input type="text" class="pg-name" value="' + esc(pg.name) + '">' +
      '<label><input type="checkbox" class="pg-nav"' + (pg.inNav ? ' checked' : '') + '>导航</label>' +
      '<button data-page-act="home"' + (i === 0 ? ' disabled' : '') + '>设为首页</button>' +
      '<button data-page-act="dup">复制</button>' +
      '<button class="danger" data-page-act="del"' + (pages.length < 2 ? ' disabled' : '') + '>删除</button>' +
      '</div>').join('') + '</div>' +
      '<p class="hintline">首页固定输出为 index.html；其余页面按页面标识输出。删除页面会同时删除其区块。</p>';
    foot.innerHTML = '<button class="ghost-btn" id="pgClose">关闭</button><button class="primary-btn" id="pgSave">保存更改</button>';
  }
  $('#pageModal').hidden = false;
}

function onPageAction(e) {
  const btn = e.target.closest('[data-page-act]');
  if (!btn) return;
  const row = btn.closest('[data-page-row]');
  const id = row.dataset.pageRow;
  const pages = state.site.pages;
  const idx = pages.findIndex((pg) => pg.id === id);
  if (idx < 0) return;
  const act = btn.dataset.pageAct;
  pushHistory(act === 'home' ? '设为首页' : act === 'dup' ? '复制页面' : '删除页面');
  if (act === 'home') {
    const [pg] = pages.splice(idx, 1);
    pages.unshift(pg);
  } else if (act === 'dup') {
    const copy = deep(pages[idx]);
    const nid = 'page-' + Date.now().toString(36).slice(-4);
    copy.id = nid;
    copy.name = pages[idx].name + ' 副本';
    copy.file = nid + '.html';
    copy.sections = (copy.sections || []).map((sec) => Object.assign({}, sec, { id: sec.id + '-' + nid }));
    pages.splice(idx + 1, 0, copy);
  } else if (act === 'del' && pages.length > 1) {
    pages.splice(idx, 1);
    if (state.pageId === id) state.pageId = pages[0].id;
  }
  normalizeFiles();
  renderPageBar();
  renderAll();
  openPageModal('manage');
}

async function onPageFoot(e) {
  if (e.target.id === 'pgCancel' || e.target.id === 'pgClose') {
    $('#pageModal').hidden = true;
    return;
  }
  if (e.target.id === 'pgCreate') {
    const name = ($('#npName').value || '新页面').trim();
    const copy = $('#npCopy').checked;
    const inNav = $('#npNav').checked;
    let id = 'page-' + Date.now().toString(36).slice(-4);
    const sections = copy ? deep(pageSections()).map((sec) => Object.assign({}, sec, { id: sec.id + '-' + id })) : [];
    pushHistory('新建页面「' + name + '」');
    state.site.pages.push({ id: id, name: name, file: id + '.html', inNav: inNav, sections: sections });
    normalizeFiles();
    state.pageId = id;
    state.selectedId = (pageSections()[0] || {}).id || null;
    $('#pageModal').hidden = true;
    renderPageBar();
    renderAll();
    scheduleSave(true);
    return;
  }
  if (e.target.id === 'pgSave') {
    pushHistory('编辑页面信息');
    $$('.page-row', $('#pageBody')).forEach((row) => {
      const pg = state.site.pages.find((p) => p.id === row.dataset.pageRow);
      if (!pg) return;
      pg.name = row.querySelector('.pg-name').value.trim() || pg.name;
      pg.inNav = row.querySelector('.pg-nav').checked;
    });
    normalizeFiles();
    $('#pageModal').hidden = true;
    renderPageBar();
    renderAll();
    scheduleSave(true);
  }
}

/* ------------------------------------------------------------- elements */

function slugify(text) {
  return String(text || '').toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, '-').replace(/^-+|-+$/g, '') || 'element';
}

function openElementModal(index) {
  state.elEdit = typeof index === 'number' ? index : -1;
  const body = $('#elementBody');
  const els = state.customEls || [];
  const cur = state.elEdit >= 0 ? els[state.elEdit] : null;
  body.innerHTML =
    '<div class="el-list">' + els.map((el, i) =>
      '<button type="button" class="el-item' + (i === state.elEdit ? ' on' : '') + '" data-el-edit="' + i + '">' +
      esc(el.icon || '◆') + ' ' + esc(el.label) + '</button>').join('') +
    '<button type="button" class="el-item" data-el-new="1">＋ 新建</button></div>' +
    '<div class="row-2"><div class="fld"><span>名称</span><input type="text" id="elName" value="' + esc(cur ? cur.label : '') + '" placeholder="例如：价格徽章"></div>' +
    '<div class="fld"><span>图标（1 个字）</span><input type="text" id="elIcon" value="' + esc(cur ? cur.icon : '◆') + '"></div></div>' +
    '<div class="fld"><span>说明</span><input type="text" id="elDesc" value="' + esc(cur ? cur.description : '') + '" placeholder="工作台里显示的说明"></div>' +
    '<div class="fld"><span>字段（每行：key|标签|类型）</span><textarea id="elFields" placeholder="text|文字|text\nlevel|级别|select">' +
    esc(cur ? (cur.fields || []).map((f) => f.key + '|' + f.label + '|' + f.type).join('\n') : '') + '</textarea>' +
    '<p class="hintline">类型：text / textarea / lines / number / switch / image / select（select 用 key|标签|select|a,b,c）</p></div>' +
    '<div class="fld"><span>HTML 模板（用 {{key}} 插入字段）</span><textarea id="elHtml" style="min-height:110px" placeholder="<div class=&quot;badge&quot;>{{text}}</div>">' +
    esc(cur ? cur.html : '') + '</textarea></div>' +
    '<div class="fld"><span>CSS（可选，只在该元素出现时加载）</span><textarea id="elCss">' + esc(cur ? cur.css : '') + '</textarea></div>' +
    '<div class="modal-foot" style="margin:0 -18px -18px;border-top:1px solid var(--ui-line);padding-top:12px">' +
    '<button class="ghost-btn" data-el-act="save">' + (cur ? '保存修改' : '创建元素') + '</button>' +
    (cur ? '<button class="danger-btn" data-el-act="del">删除</button>' : '') + '</div>';
  $('#elementModal').hidden = false;
}

function parseElFields(text) {
  return String(text || '').split('\n').map((line) => line.trim()).filter(Boolean).map((line) => {
    const parts = line.split('|').map((x) => x.trim());
    const f = { key: parts[0] || '', label: parts[1] || parts[0] || '', type: parts[2] || 'text' };
    if (f.type === 'select' && parts[3]) f.options = parts[3].split(',').map((x) => x.trim()).filter(Boolean);
    return f;
  }).filter((f) => f.key);
}

async function saveElements() {
  const res = await fetch('/api/elements', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ elements: state.customEls }),
  });
  const data = await res.json();
  if (!data.ok) throw new Error(data.error || '保存失败');
  state.customEls = data.elements;
  const schema = await fetch('/api/schema').then((r) => r.json());
  state.schema = schema;
  renderAll();
}

function onElementAction(e) {
  const edit = e.target.closest('[data-el-edit]');
  if (edit) { openElementModal(Number(edit.dataset.elEdit)); return; }
  if (e.target.closest('[data-el-new]')) { openElementModal(-1); return; }
  const act = e.target.closest('[data-el-act]');
  if (!act) return;
  const name = ($('#elName').value || '').trim();
  if (!name) { toast('先给元素起个名字'); return; }
  const fields = parseElFields($('#elFields').value);
  const defaults = {};
  fields.forEach((f) => {
    defaults[f.key] = f.type === 'switch' ? false : f.type === 'number' ? 0 : f.type === 'lines' ? '' : f.type === 'select' ? (f.options || [''])[0] : '';
  });
  const type = state.elEdit >= 0 ? state.customEls[state.elEdit].type : 'custom-' + slugify(name);
  const el = {
    type: type,
    label: name,
    icon: ($('#elIcon').value || '◆').slice(0, 2),
    description: ($('#elDesc').value || '').trim(),
    fields: fields,
    defaults: defaults,
    html: $('#elHtml').value,
    css: $('#elCss').value,
  };
  if (act.dataset.elAct === 'del' && state.elEdit >= 0) {
    state.customEls.splice(state.elEdit, 1);
  } else if (state.elEdit >= 0) {
    state.customEls[state.elEdit] = el;
  } else {
    state.customEls.push(el);
  }
  saveElements().then(() => {
    toast('元素库已更新');
    openElementModal(act.dataset.elAct === 'del' ? -1 : state.customEls.findIndex((x) => x.type === type));
  }).catch((err) => toast(err.message));
}

/* ------------------------------------------------------------- splitters */

const panels = { l: 250, r: 332 };

function applyPanels() {
  const max = Math.max(560, window.innerWidth - 460);
  panels.l = clamp(panels.l, 180, Math.min(440, max - panels.r));
  panels.r = clamp(panels.r, 250, Math.min(520, max - panels.l));
  document.documentElement.style.setProperty('--lw', panels.l + 'px');
  document.documentElement.style.setProperty('--rw', panels.r + 'px');
  try { localStorage.setItem('ws.panels', JSON.stringify(panels)); } catch (e) {}
}

function bindSplitters() {
  try {
    const saved = JSON.parse(localStorage.getItem('ws.panels') || 'null');
    if (saved && saved.l) { panels.l = saved.l; panels.r = saved.r || panels.r; }
  } catch (e) {}
  applyPanels();
  let drag = null;
  const start = (e, side) => {
    if (state.mode !== 'edit') return;
    e.preventDefault();
    drag = { side: side, x: e.clientX, l: panels.l, r: panels.r };
    e.currentTarget.classList.add('dragging');
  };
  const move = (e) => {
    if (!drag) return;
    if (drag.side === 'l') panels.l = drag.l + (e.clientX - drag.x);
    else panels.r = drag.r - (e.clientX - drag.x);
    applyPanels();
  };
  const end = () => {
    if (!drag) return;
    drag = null;
    $$('.splitter').forEach((n) => n.classList.remove('dragging'));
  };
  $('#splitL').addEventListener('pointerdown', (e) => start(e, 'l'));
  $('#splitR').addEventListener('pointerdown', (e) => start(e, 'r'));
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', end);
}

function switchTab(tab) {
  state.tab = tab;
  $$('.tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
  contentPane.hidden = tab !== 'content';
  themePane.hidden = tab !== 'theme';
}

function openAdd() {
  const grid = $('#addGrid');
  grid.innerHTML = '';
  const groups = {};
  (state.schema.components || []).forEach((c) => {
    (groups[c.group] = groups[c.group] || []).push(c);
  });
  const elBlock = document.createElement('div');
  elBlock.className = 'add-group';
  elBlock.innerHTML = '<h4>基础元素</h4><div class="add-grid"></div>';
  const elGrid = elBlock.querySelector('.add-grid');
  (state.schema.elements || []).forEach((el) => {
    const card = document.createElement('button');
    card.className = 'add-card';
    card.type = 'button';
    card.dataset.addElement = el.type;
    card.innerHTML = '<span class="ic">' + esc(el.icon) + '</span><b>' + esc(el.label) + '</b>' +
      '<small>' + esc(el.description) + '</small>';
    elGrid.appendChild(card);
  });
  grid.appendChild(elBlock);

  Object.keys(groups).forEach((g) => {
    const block = document.createElement('div');
    block.className = 'add-group';
    block.innerHTML = '<h4>' + esc(g) + '</h4><div class="add-grid"></div>';
    const gd = block.querySelector('.add-grid');
    groups[g].forEach((c) => {
      const card = document.createElement('button');
      card.className = 'add-card';
      card.type = 'button';
      card.dataset.add = c.type;
      card.innerHTML = '<span class="ic">' + esc(c.icon) + '</span><b>' + esc(c.label) + '</b>' +
        '<small>' + esc(c.description) + '</small>';
      gd.appendChild(card);
    });
    grid.appendChild(block);
  });
  $('#addModal').hidden = false;
}

/* Forward Ctrl/Cmd+Z / Ctrl+Shift+Z / Ctrl+Y pressed inside the canvas iframe
   (same-origin preview page) to the workbench undo/redo. While the canvas text
   is being edited in place or a form control has focus, the native behaviour
   is left alone. */
function bindFrameShortcuts() {
  let doc;
  try { doc = frame.contentDocument; } catch (e) { return; }
  if (!doc || doc.__wsShortcuts) return;
  doc.__wsShortcuts = true;
  doc.addEventListener('keydown', (e) => {
    const meta = e.ctrlKey || e.metaKey;
    if (!meta) return;
    const k = (e.key || '').toLowerCase();
    if (k !== 'z' && k !== 'y') return;
    const ae = doc.activeElement;
    if (ae && (ae.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName))) return;
    e.preventDefault();
    if (k === 'y' || e.shiftKey) redo(); else undo();
  });
}

function onFrameLoad() {
  bindFrameShortcuts();
  post({ type: 'select', id: state.selectedId });
  applyThemeVars();
  if (state.restoreScroll) {
    try { frame.contentWindow.scrollTo(0, state.restoreScroll); } catch (e) {}
    state.restoreScroll = 0;
  }
}

function onPreviewMessage(e) {
  const d = e.data || {};
  if (d.source !== 'ws-preview') return;
  if (d.type === 'ready') {
    post({ type: 'select', id: state.selectedId });
    applyThemeVars();
  } else if (d.type === 'select') {
    if (d.id) selectSection(d.id, false, true);
  } else if (d.type === 'selectEl') {
    const secIdx = pageSections().findIndex((s) => s.id === d.id);
    if (secIdx < 0) return;
    state.selectedId = d.id;
    renderList();
    if (state.tab !== 'content') switchTab('content');
    renderInspector();
    contentPane.scrollTop = 0;
    flash(contentPane.querySelector('.pane-head'));
    const parts = String(d.path || '').split('.');
    const idx = parts.pop();
    const listPath = 'pages.' + pageIndex() + '.sections.' + secIdx + '.' + parts.join('.');
    const item = contentPane.querySelector(
      '.list-item[data-list-path="' + listPath + '"][data-index="' + idx + '"]');
    if (item) {
      item.classList.add('sel');
      item.scrollIntoView({ block: 'center', behavior: 'smooth' });
      flash(item);
    }
    post({ type: 'select', id: d.id });
    post({ type: 'selectEl', id: d.id, path: d.path });
  } else if (d.type === 'moveStart') {
    pushHistory('移动元素位置');
  } else if (d.type === 'moveEl') {
    const si = pageSections().findIndex((s) => s.id === d.id);
    if (si < 0 || !d.path) return;
    const base = 'pages.' + pageIndex() + '.sections.' + si + '.' + d.path;
    const x = previewPx(d.x);
    const y = previewPx(d.y);
    setPath(state.site, base + '.x', x);
    setPath(state.site, base + '.y', y);
    syncInspector(base + '.x', x);
    syncInspector(base + '.y', y);
    scheduleSave();
  } else if (d.type === 'moveEnd') {
    flushPending();
    toast('元素位置已更新');
  } else if (d.type === 'field') {
    const si = pageSections().findIndex((s) => s.id === d.id);
    if (si < 0) return;
    const abs = 'pages.' + pageIndex() + '.sections.' + si + '.' + d.path;
    pushHistory('画布改字：' + fieldLabel({ dataset: { path: d.path } }));
    setPath(state.site, abs, d.value);
    syncInspector(abs, d.value);
    scheduleSave();
  }
}

function undo() {
  jumpHistory(state.hpos - 1);
}

function redo() {
  jumpHistory(state.hpos + 1);
}

init();
