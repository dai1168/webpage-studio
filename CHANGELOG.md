# Changelog

## 2.2.20

- 修复桌面与开始菜单快捷方式图标整体偏右：`app.ico` 各尺寸图像在方画布上没有居中，左侧透明、右侧被裁，看起来图标向右跑了。现在按矢量 logo 在 16 / 24 / 32 / 48 / 64 / 128 / 256 七个尺寸重新居中渲染并打包，快捷方式、开始菜单与窗口图标都对齐正常。

## 2.2.19

- 修复安装目录选择器始终回退默认位置：`BROWSEINFOW.pszDisplayName` 被错误声明为 `LPWSTR`，给其赋值 `create_unicode_buffer()` 抛 `TypeError`，异常被静默吞掉，导致每次都使用默认安装路径。现在改为内联 `c_wchar` 数组、让对话框置前，并把选择器异常写入安装日志。
- 安装完成消息框弹出后不再卡在控制台等待按键；应用改用 ShellExecute 启动，避免安装器因持有子进程句柄而无法退出。

## 2.2.18

- 修复双击桌面图标打不开：桌面快捷方式用 `pythonw.exe`（无控制台）启动，`sys.stdout`/`sys.stderr` 为 `None`，`print()` 与 `flush()` 抛 `AttributeError`，进程在启动服务前静默退出。现在启动时把空的标准流指向空设备，命令行与双击两种入口都能正常启动。
- 安装完成后自动启动应用并弹出窗口，不再只提示手动运行启动脚本。

## 2.2.17

- 修复安装位置选择失效：64 位 Python 下 `SHBrowseForFolderW` 返回的 PIDL 指针被默认的 32 位返回类型截断，导致你选好的目录解析失败、被误判为「取消」而强制装到默认位置。现在显式声明指针类型，选择目录可正常生效。

## 2.2.16

- 修复双击安装包「没反应」：旧安装器会在无窗口状态下用 `input()` 询问安装位置，导致卡住。现在改为弹出原生文件夹选择对话框（取消则用默认位置），并实现完成后弹出结果提示，全程无需键盘输入。
- 修复验证卸载时残留的延迟卸载脚本可能被再次触发、误删程序与项目目录的问题。

## 2.2.15

- 编辑预览中的任意自由区块元素（按钮、图片、输入、文字等）单击即可选中，并自动定位到右侧对应的元素属性卡片。
- 编辑预览支持左键拖动元素改变位置：拖动时即时预览，松开后写入元素的 `x` / `y` 偏移、进入撤销栈并自动保存；右侧新增「水平偏移 px / 垂直偏移 px」可直接微调。
- 元素位置随导出的 HTML 一起输出，预览与最终页面保持一致。

## 2.2.14

- 编辑时点击左侧区块不再让画布网页自动滚动到该区块，保留当前滚动位置。
- 元素新增「字体 / 字号 px」属性：可选继承、系统、衬线、等宽，字号 10–96px；作用于自定义元素（blocks 的 items），渲染时写入元素样式。
- 右侧元素列表支持拖动标题栏排序，改动进入撤销栈并自动保存。
- 应用图标改为多尺寸 ICO（16/24/32/48/64/128/256），大图高质量缩小生成，解决任务栏发糊。

## 2.2.13

- 新增矢量徽标 `assets/logo.svg`（圆角矩形之外完全透明，半填充方框字形用矢量路径绘制，不再依赖系统字体）。
- 桌面/开始菜单快捷方式图标改为由该 SVG 渲染的带透明通道 ico；hub 与工作台的窗口图标（favicon）也换成同一矢量徽标。

## 2.2.12

- 主界面标题栏新增 GitHub 仓库链接（https://github.com/dai1168/webpage-studio）和「卸载」按钮。
- 卸载：新增 `desktop/uninstall.py`，只删除指向当前安装目录的桌面/开始菜单快捷方式；程序文件默认删除、项目目录默认保留，界面二次确认后才连项目一起删。程序自删交给延迟批处理，避免占用正在运行的 hub。
- 主界面 `/api/uninstall` 会启动卸载脚本并在 1.2 秒后关闭 hub。

## 2.2.11

- **单窗口**：点项目「打开工作台」不再新开 Edge 应用窗口，而是在主窗口内嵌显示工作台；通常整个应用只有一个窗口。工作台左上角的品牌图标变成按钮，点击通过 postMessage 通知主界面返回项目列表；Esc 同样返回。
- 主界面支持 `?project=<名称>` 直达某个项目的工作台，便于分享与排查。

## 2.2.10

- 修复预览外壳没居中：外壳的布局盒仍是未缩放宽度，容器居中后再以左上角为原点缩放，视觉整体向左偏了约「(原宽−缩放宽)/2」。缩放原点改为顶部中心后，MacBook / 桌面 / 宽屏 三种外壳都居中。
- 新增应用图标 `engine/assets/app.ico`：取自主界面左上角的渐变方块与半填充方框字形，安装时写入桌面和开始菜单快捷方式。

## 2.2.9

- 预览设备外壳：MacBook 改为笔记本外壳（地址框居中、摄像头凹槽落在屏幕上沿而非标题栏、铝底用固定外扩避免宽屏被裁）；桌面与宽屏改用独立的显示器外壳（细边框、居中摄像头点、支架与底座），不再和 MacBook 共用一套。
- 三个宽度预设现在带设备类型标识；手动输入尺寸仍按宽度自动判断（≤480 手机、≤1120 平板、≤1600 笔记本、更宽显示器）。
- 支持 `?mode=preview&w=..&h=..&device=..` 直接进入预览，方便分享与排查。
- 预览框右下角的缩放拖拽把手由亮蓝色改为低调灰色。

## 2.2.8

- 安装器的完成提示只在有终端时弹窗；无人值守运行时不再被模态对话框卡住。

## 2.2.7

- 工作区默认跟着安装位置走（`<安装目录>\workspace`），不再默认写 `%USERPROFILE%\WebpageStudio`；如果旧位置已有项目则继续沿用，也可以用 `--workspace` 或 `WEBPAGE_STUDIO_HOME` 指定。

## 2.2.6

- **独立窗口**：hub 用 Chromium 的 `--app` 模式打开界面，无标签页、无地址栏，配独立 profile（`<workspace>/.app-profile`）。找 Edge → Chrome → 默认浏览器依次降级；`--browser` 可强制回浏览器标签页。「打开工作台」也走同一套，不再弹新标签。
- **新建项目**：原来「创建」按钮是表单提交按钮，对话框会先关掉再执行请求，出错时只闪一个 toast，看起来就是「没反应」。现在按钮改为 `type=button`，成功后关窗、失败保留并把错误显示在对话框上；回车即提交，创建中禁用防重复。
- 模板从 3 个补齐为 6 个：**空白项目**、产品落地页、个人作品集、实体产品发布、活动 / 大会、报名 / 收集表。表头新增「＋ 新建项目」，默认选中空白，项目名自动填日期，可改。
- **安装位置**：默认改为 `D:\WorkBuddy\WebpageStudio`（没有 D 盘则依次 E/F，最后才回落 `%LOCALAPPDATA%`）；交互式安装会提示输入路径，回车用默认；仍支持 `--dest` 与 `WEBPAGE_STUDIO_DEST`。
- **快捷方式**：安装时创建桌面与开始菜单快捷方式（`Webpage Studio.lnk`），目标为 `pythonw.exe hub.py --open`，不弹黑框；`--no-shortcuts` 可跳过。
- 修复：Windows 上 `SO_REUSEADDR` 允许绑定已占用端口，导致「打开工作台」返回别的实例的地址；改用 `SO_EXCLUSIVEADDRUSE`，并在启动后校验 `/api/schema` 真的就绪，否则报「端口被占用」而不是打开错误页面。

## 2.2.5

- 安装器不再依赖控制台：`setup.py` 用 `sys.executable` 定位解包目录（双击时 cwd 不可靠），无论有无终端都会弹窗告知安装位置，失败则给出日志路径与错误码。
- 修掉一个会让人以为「打不开」的体验问题：安装成功后原先只在控制台打印一行就退出，双击场景下窗口一闪而过。现在改为弹窗确认。
- 安装日志开头记录 cwd / argv / executable / 解包目录，便于排查。

## 2.2.4

- **Windows 安装包（.exe）**：`tools/build_exe.py` 用系统自带的 IExpress 生成 `WebpageStudio-Setup-<版本>.exe`，内含官方 embeddable Python 运行时，目标机器无需预装 Python。发布工作流新增 `windows-latest` 任务，每个 tag 自动构建并挂到 Release。
- 安装器行为：解包 → 以 `--yes --force` 安装到 `%LOCALAPPDATA%\WebpageStudio` → 把运行时复制到安装目录的 `python\` 并写启动器指向它；`WEBPAGE_STUDIO_DEST` 可覆盖安装位置；无终端时自动跳过按键等待（日志写到 `%TEMP%\webpage-studio-setup.log`）。
- 修复：`embedded_python()` 在复制运行时前没有创建 `python\` 目录，导致内置运行时安装直接失败。
- 打包约束记录在 `build_exe.py` 里：IExpress 把所有文件塞进一个 CAB 且**文件名必须全局唯一**，因此应用整体作为 `app.zip` 传递；IExpress 也不支持子目录，所以运行时平铺后由安装脚本自行收拢。

## 2.2.3

- **排版语言改名**：`theme.style` 的 `apple` → `premium`，预设 `apple`/`apple-dark` → `premium`/`premium-dark`，CSS 选择器 `data-style="apple"` → `data-style="premium"`，`APPLE_CSS` → `PREMIUM_CSS`。旧值仍可用：`normalize_style()` / `normalize_preset()` 会自动映射，老项目重新构建即迁移。
- **不给用户看到这类词**：README、桌面版与工作台的 UI 文案、MCP 工具描述、manifest 一律不再出现具体风格名；工作台里只叫 `Premium 排版`，预设卡片只写 `Premium · 白场留白` / `Premium · 深夜模式`。
- **只在用户主动提及时启用**：`SKILL.md` 与 `references/premium-prompt.md` 现在明确——用户自己说到这类风格才用；他没提，就不套这套排版，也不在对话、页面文案或方案建议里主动出现这些词。
- 改名参考文件：`references/apple-prompt.md` → `premium-prompt.md`，`apple-design.md` → `premium-design.md`（数值来源与 MIT 归属保留）。

## 2.2.2

- 修复：`install.py --upgrade --dest DIR` 用运行脚本自身的版本判断是否需要升级，导致指向另一个安装目录时误报「已是最新」。现在读取目标目录里的 `engine/VERSION` 做比较，并打印 `2.2.0 -> 2.2.2` 这样的升级路径。
- 已用真实 Release 走通：`app2`（2.2.0）→ 下载 v2.2.1 → 重新安装 → 版本与 `DEFAULT_REPO` 均正确。

## 2.2.1

- **更新通道指向真实仓库**：`DEFAULT_REPO` 由占位值改为 `dai1168/webpage-studio`；`manifest.json` 版本与 homepage 修正（原先仍写 2.1.0、指向他人的仓库）。
- 修复：`install.py --check-update` 在源码检出（`repo/desktop`）下运行时会因找不到 `engine/scripts` 而静默退出，且异常被吞掉没有任何提示。现在会同时探测安装布局与源码布局，并把失败原因打印出来。
- 桌面版与插件版安装脚本的 `--check-update` / `--upgrade` 均已在真实 Release 上验证通过。

## 2.2.0

- **风格改为提示词**：删除内置的风格模板，`init_project.py`、桌面版与插件版的模板列表都不再出现它。新增 `references/premium-prompt.md`（可直接执行的设计提示词），`SKILL.md` 明确「用户自己要求时读这份提示词现场生成」，不再展示模板卡片。
- **更新通道**：新增 `engine/scripts/update_check.py`（GitHub Releases API，stdlib，离线安全，缓存 6 小时）。桌面版启动后台检查、标题栏显示版本与「检查更新」、`/api/update` 接口；MCP 插件新增 `studio_check_update` 工具；桌面与插件安装脚本支持 `--check-update` 与 `--upgrade`。
- **开源仓库化**：仓库拆为 `engine/` `desktop/` `plugin/` `tools/`，`tools/build.py` 从仓库打包三个 zip；新增 GitHub Actions 发布工作流（tag 与 `engine/VERSION` 不一致直接失败）。
- 文档：重写根 README，新增 CONTRIBUTING、.gitignore、`engine/VERSION`。

## 2.1.0

- **Premium 视觉语言**：`theme.style` 新增 `premium`，对应 CSS 以 `html[data-style="premium"]` 限定；新增预设 `premium` / `premium-dark`。字号收窄，按钮 44×44px 热区与胶囊形状，单一强调色，深色纯黑。
- **真实设备外壳**：预览模式下按宽度渲染 iPhone / iPad / MacBook 外壳（灵动岛、状态栏、侧键、Home 条、红绿灯、地址栏、摄像头凹槽、铝底），自动等比缩放并显示比例，拖拽改尺寸按缩放换算。
- 修复：`hero.center` 缺 `.hero-copy` 居中规则导致文字左对齐；导航显式链接与 `inNav` 自动追加重复；`state.customEls` 被无条件清空导致刷新后自定义元素丢失；切换视觉语言与保存的竞态；笔记本摄像头凹槽压住地址栏。

## 2.0.0

- **多页面**：`site.json` 升级为 `pages[]`，首页固定 `index.html`；工作台支持新建 / 复制 / 删除 / 设为首页 / 导航开关。
- **元素动作**：按钮与图片支持 `action`（page / anchor / url / email / tel，可设新标签页）。
- **自定义元素**：`elements.json` + 工作台可视化编辑器（字段、HTML 模板、CSS）。
- **可拖拽分栏**：左右控制栏宽度可拖，记忆到 localStorage。
- **三个发行版**：桌面应用、Agent 技能、DeepSeek / MCP 插件，安装脚本均支持 `--yes`。

## 1.1.0

- 手动建站：`--blank` 空白模板、自由区块与 11 种元素（含输入框、下拉框、滑块、勾选框）。
- 编辑 / 预览同屏切换，预览可改宽高、适应窗口、拖拽缩放。
- 点画布区块或元素，右侧面板自动定位并高亮。

## 1.0.0

- 首个版本：`site.json` 驱动渲染、14 个组件、5 套主题预设、可视化工作台、单文件导出。
