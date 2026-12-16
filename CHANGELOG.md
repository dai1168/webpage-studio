# Changelog

## 2.5.10

- 修复桌面主界面在更新等弹窗打开时，底部提示（toast）被弹窗背景模糊/遮罩压住看不清的问题：`#toast` 改为顶层 `popover="manual"`，显示时通过 `showPopover()` 进入浏览器 top layer，层级高于 `dialog::backdrop`；弹窗在提示之后打开时也会自动重新置顶（`promoteToast`）。弹窗背景的 `backdrop-filter: blur(2px)` 与半透明遮罩保持不变。
- 桌面版跨平台构建（macOS / Linux）：新增 `tools/build_platform.py`，构建 `webpage-studio-desktop-macos.zip` 与 `webpage-studio-desktop-linux.zip`（与 Windows 桌面同布局，保留 `.command` / `.sh` 可执行权限位）；发布流水线 `release.yml` 在 ubuntu job 构建、上传并纳入 `docs/latest.json` 与 Pages 镜像（含 `sha256`），同时新增 Linux 安装冒烟与 macOS runner 的安装/启动冒烟。
- macOS 安装：`install.py` 在 `~/Applications` 生成 `Webpage Studio.app`（`Info.plist`、启动脚本、从 `engine/assets/app.ico` 内嵌 PNG 帧用纯 Python 生成的 `AppIcon.icns`），双击 `Install Webpage Studio.command` 即可安装到 `~/Library/Application Support/WebpageStudio` 并启动。
- Linux 安装：`install.py` 写入 `~/.local/share/applications/webpage-studio.desktop` 与 256px 图标、`start.sh`；解压后运行 `./install.sh` 完成安装并启动；新增通用 `--launch` 参数供安装脚本调用。
- 运行时跨平台：`hub.py` 的 `browser_exe()` 支持 macOS（Chrome / Chromium / Edge / Brave / Vivaldi）与 Linux（google-chrome / chromium / microsoft-edge / brave-browser 等），以 `--app` 独立窗口打开、没有时回退默认浏览器；`pick_folder()` 在 macOS 用 `osascript`、Linux 用 `zenity` / `kdialog`；`_sync_launchers()` 各平台同步启动项；`uninstall.py` 支持 POSIX 的应用包/菜单项/图标清理与 `sh` 延迟删除。
- 应用内更新：`update_check.pick_asset()` 按当前平台选择桌面包（`-macos.zip` / `-linux.zip` / 通用 zip，旧版本或缺平台包时回退通用 zip）；`install.py --upgrade` 改用 `download_asset()` 走镜像与 sha256 校验。
- 文档：`README.md`、`INSTALL.md` 中英双语补充 macOS / Linux 桌面版安装步骤与限制说明。

## 2.5.9

- 修复应用内更新偶发「下载完走到重启却打不开应用」的问题：旧窗口关闭后 `WebpageStudio.exe` 等文件可能仍被系统占用几秒，更新助手 `APPLY_HELPER` 现在会等待并重试覆盖（每个文件最多约 30 秒），不再因 `WinError 32` 中途失败把安装目录留在半更新状态；即使个别文件最终仍被占用，也会写入 `%TEMP%\webpage-studio-update-error.log` 并继续重启应用。
## 2.5.8

- 应用内更新下载增加总时长预算：`download(..., deadline=)` 按整体耗时截断慢速滴流（不再只靠 socket 空闲超时），镜像源单源最多 25 秒、GitHub 源最长 90 秒；镜像太慢或 sha256 校验不符时更快切到下一个源并进入重试。
## 2.5.7

- 更新检测快路径更稳：`latest.json` 请求超时从 3.5 秒放宽到 4.5 秒，并在网络/TLS 握手失败（非 HTTP 4xx）时快速重试一次，两次都失败才回退 GitHub API；避免网络抖动时明明有静态清单却落到较慢的 API。
- 顺带：GitHub API `/releases/latest` 在发布后短时间内可能仍返回上一版，静态 `latest.json` 由发布流水线直接写入，版本信息更及时。

## 2.5.6

- 介绍页（GitHub Pages）加载更快：运行时不再请求 `api.github.com` 改写下载按钮，改为优先读取同源静态 `latest.json`（发布流水线生成，读不到才回退 GitHub API），下载按钮直接指向最新安装包直链；页面配图与视频封面由 PNG/JPG 转成 WebP（hub 77→38 KB、preview-laptop 99→26 KB、preview-phone 202→24 KB、poster 55→14 KB、loop-poster 28→9 KB，首屏同组资源 693 KB → 302 KB，约 −56%）。
- 更新检测更快更稳：`update_check.py` 先读 `https://dai1168.github.io/webpage-studio/latest.json`（静态 CDN、不受 GitHub API 限流影响，3.5 秒超时），失败或仓库不匹配时自动回退 `api.github.com/releases/latest`；结果新增 `source`（`pages` / `api`），资产可带 `mirror` 与 `sha256`。
- 应用内更新下载更快：发布流水线把桌面更新包镜像到 `docs/updates/webpage-studio-desktop.zip`，并在 `latest.json` 里给出镜像地址与 sha256；桌面端新增 `download_asset()` 优先走 Pages 镜像（30 秒超时），镜像不可用或校验不符时自动回退 GitHub Release 并重试，校验通过才安装。
- 发布流水线（`.github/workflows/release.yml`）在发布 Release 后新增步骤：自动生成并提交 `docs/latest.json` 与桌面包镜像到 `main`（`[skip ci]`），GitHub Pages 随之更新；新增 `tools/publish_update_feed.py`，`.gitignore` 放行 `docs/updates/webpage-studio-desktop.zip`。
- README 演示动图 `docs/media/demo.gif` 由 2.75 MB 压到 1.57 MB（720 宽 / 11 fps / 96 色）。
- 档案同步：介绍页源项目（`示例项目\webpage-studio-landing`）与 MCP 工作区里的项目已改用 WebP 资源与新下载脚本，重新导出覆盖 `docs/`。

## 2.5.5

- 工作台顶栏新增「自动保存」开关（默认开启，按用户记忆在系统应用数据目录，不写进项目文件夹）和「保存」按钮（Ctrl/Cmd+S，蓝点表示有未保存修改）。关闭自动保存后，任何操作都不会写 `site.json` 或重建页面文件：文字/主题仍实时改画布，结构变化通过新增的 `POST /api/preview` + `GET /live/<页面>` 在服务端内存里渲染，不动磁盘；切到预览模式、切页面、撤销重做同样只走内存预览；导出前会显式保存一次；有未保存修改时离开页面会提醒。重新打开自动保存会立刻把挂起的修改写盘。
- 工作台撤销/重做升级为带中文操作名的线性历史（最多 100 步，连续输入/拖拽/滑块在 0.9 秒内合并为一步）：顶栏「历史」打开操作历史面板，列出「初始状态」和每一步操作（如「修改「标题」」「添加区块「价格方案」」「隐藏区块「首屏 Hero」」「应用主题预设：极简白」），点任意一步即可精确撤回或重做到该状态，之后的步骤保留为「可重做」，新操作会丢弃重做分支；撤销/重做按钮与 Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y 走同一套跳转逻辑。
- 工作台服务端新增 `GET/POST /api/prefs`（自动保存偏好，存于 `%LOCALAPPDATA%\WebpageStudio\prefs.json`，非 Windows 为 `~/.webpage-studio/prefs.json`）与 `POST /api/preview` / `GET /live/*`（未保存状态的内存预览，支持多页与相对资源，不落盘）。
- 桌面中枢主界面顶栏改为置顶（`position: sticky`）：项目列表上下滚动时，Logo、版本、MCP 状态、新建项目、检查更新等按钮始终钉在窗口顶部不随内容滚走；离开顶部时顶栏下方出现淡阴影；层级低于工作台全屏层与预览侧栏，不影响它们。
- 工作台顶栏显式设为 sticky 置顶（`z-index` 提到 30，仍低于弹窗与历史面板），内容区滚动不会带动作图区顶栏。
- 撤销 / 重做快捷键在画布 iframe 里也生效：焦点在画布（预览页）时按 Ctrl/Cmd+Z、Ctrl+Shift+Z、Ctrl+Y 同样触发工作台撤销/重做；当正在画布上就地编辑文字（contenteditable）或焦点在表单控件里时保留原生撤销行为，不抢按键。

## 2.5.4

- 桌面端 MCP 检测增加明确的过程与结果反馈：点击「检测 MCP 连接」后，按钮变为「正在检测…」并禁用、对话框内显示「正在检测 MCP 连接…」、标题栏角标显示「MCP 检测中…」；检测完成后无论结果如何都会提示——已连接（含版本号）、未检测到运行中服务（区分配置已就绪/配置未写入）、或检测失败（含错误原因），同时在对话框内保留最近一次检测结果。
- 点击标题栏 MCP 角标打开对话框时，也会先显示检测中状态，再给出检测结果；检测失败时角标显示「MCP 检测失败 · 点此重试」。

## 2.5.3

- 桌面端 MCP 状态更准确：除了心跳时间，还会确认写心跳的进程是否真的在运行，MCP 服务退出后立即显示为待连接，不再出现最长 45 秒的“假已连接”。
- 区分“已配置但服务未运行”和“未连接”：配置已指向当前安装时，角标显示「MCP 已配置 · 待连接」，对话框会解释 WorkBuddy 显示的「已连接」与桌面端检测到的服务进程状态为什么可能不一致，以及如何让智能体重连。

## 2.5.2

- 修复 MCP 服务在中文 Windows 上也用 GBK 编码读写标准输入输出，导致工具返回的中文乱码（如项目标题）或直接报 `UnicodeEncodeError`（遇到 © 等字符）的问题：启动时把 stdin/stdout/stderr 统一为 UTF-8。

## 2.5.1

- 修复桌面应用内打开工作台可能只显示空壳且没有任何提示的问题：打开工作台时给 iframe 地址加时间戳避开旧缓存；工作台页面载入成功/失败都会告知桌面端；9 秒无响应或读取项目数据失败时，用内置对话框说明原因，并提供「重新载入」和「在浏览器打开」。
- 工作台载入 `site.json` 失败时提示具体错误（状态栏标红 + 提示条），不再静默停在空界面。
- 工作台服务改为独占端口绑定，桌面端/MCP 指定端口被占用时直接报错退出，不再悄悄换端口导致应用内嵌的地址与实际服务不一致。

## 2.5.0

- 导出后的侧边栏预览改到智能体窗口里：`studio_export` 现在带有 MCP Apps 预览面板（独立循环预览服务 + `studio_preview` 刷新），在支持 MCP Apps 的宿主（如 WorkBuddy）里调用导出后，成品页面会自动出现在右侧边栏；其他宿主仍按返回的 `index` 路径用 `present_files` 打开。
- 桌面应用不再在项目变化时自动弹出预览（侧边栏预览属于智能体窗口）：项目列表仍会自动刷新，页面预览保留为每个项目的「预览」按钮手动打开。
- 修复 `plugin/mcp_server.py` 在非 WorkBuddy 客户端下 `protocolVersion` 固定写死的问题，改为协商回显。

## 2.4.1

- 修复 `Start Webpage Studio.cmd` 里的目录切换写成了字面量 `%%~dp0`，导致备用启动脚本找不到 `WebpageStudio.exe` 的问题。

## 2.4.0

- 桌面版改为独立应用窗口：新增原生启动器 `WebpageStudio.exe`（Win32 + 系统自带 WebView2），双击后是自己的窗口、图标和任务栏项，不再通过 Edge/Chrome 的浏览器窗口打开；关闭窗口会同时结束由它启动的本地服务，重复启动只会唤起已有窗口。系统缺少 WebView2 或页面超时未加载时自动回退到默认浏览器，不影响使用。
- 安装包改为向导式：欢迎页 →「选择安装位置」页（明确标注安装到、默认路径、浏览按钮、所需/可用空间与已有版本提示）→ 安装进度 → 完成页（可勾选立即启动）。不再一打开就弹出文件夹选择框。
- 快捷方式、开始菜单项和 `Start Webpage Studio.cmd` 直接指向 `WebpageStudio.exe`；应用内一键更新后由更新助手重新启动原生窗口。
- 新增 `tools/build_native.py`：用 MinGW-w64 gcc 编译启动器与安装向导（WebView2 SDK 自动下载缓存），产物放在 `desktop/native/bin/` 随桌面发行包分发。

## 2.3.1

- 修复多个中枢实例可以同时监听同一端口：Windows 的 `SO_REUSEADDR` 允许重复绑定，残留的旧实例（旧代码 / 旧工作区）会继续应答，双击应用时可能连到旧实例。现在中枢改用 `SO_EXCLUSIVEADDRUSE` 独占端口，再次启动会直接唤起已运行实例的窗口；端口被其他程序占用时自动换下一个空闲端口。

## 2.3.1

- 修复多个中枢实例可以同时监听同一端口：Windows 的 `SO_REUSEADDR` 允许重复绑定，残留的旧实例（旧代码 / 旧工作区）会继续应答，双击应用时可能连到旧实例。现在中枢改用 `SO_EXCLUSIVEADDRUSE` 独占端口，再次启动会直接唤起已运行实例的窗口；端口被其他程序占用时自动换下一个空闲端口。

## 2.3.0

- 桌面版新增「项目位置」：可在应用内更改项目存放文件夹，并可选把现有项目一起移过去；改动会同步启动脚本、快捷方式和智能体的 MCP 配置。
- 桌面版新增「导入项目」：选择已有项目文件夹（或装着多个项目的上级文件夹）即可复制进工作台，重名自动加后缀，原文件夹不改动。
- 桌面版新增右侧预览侧边栏：项目列表点「预览」打开成品页面；启动时自动预览最近改动的项目；智能体通过 MCP 创建或修改项目后，检测到变化会自动在侧边栏打开并刷新预览。
- 修复桌面版看不到智能体所建项目：此前桌面版与 MCP 可能使用不同默认工作区。现在启动器不再写死 `--workspace`，桌面版从 `.workspace` 读取并在启动时自动把检测到的 MCP 配置同步到同一项目目录。
- 修复 exe 安装包在自带嵌入式 Python 下 `install.py` 无法导入 `mcp_setup`，导致安装后没有写入 MCP 配置的问题（显式把脚本所在目录加入 `sys.path`）。
- 修复 exe 安装包在自带嵌入式 Python 下 `install.py` 无法导入 `mcp_setup`，导致安装后没有写入 MCP 配置的问题（显式把脚本所在目录加入 `sys.path`）。
- MCP `studio_export` 返回 `index` 预览文件路径与 `previewUrl`，`SKILL.md` 与插件说明要求导出后立刻在侧边栏打开预览。
- 一键更新更稳：点击更新与下载前强制刷新最新 Release；下载遇到超时或 502 自动重试最多 3 次，首字节等待放宽到 90 秒。
- README、INSTALL 与社交预览图更新为中英双语。

## 2.2.24

- 应用内更新下载更稳：GitHub 下载偶尔超时或 502 时自动重试最多 3 次（界面显示「下载中断，正在重试」），不会一次失败就放弃。

## 2.2.23

- 修复一键更新会用到 6 小时更新检查缓存里的旧版本：现在点击更新按钮和真正下载前都会强制刷新最新 Release，避免新版刚发布时仍显示旧提示，或被旧缓存降级。

## 2.2.22

- 修复用命令行重新安装或 `--upgrade` 覆盖已有的桌面版时，启动器、快捷方式和自动写入的 MCP 配置会被改成「运行安装脚本的那个 Python」：现在优先沿用安装目录里已有的 `python/` 运行时，只有全新安装且没有自带运行环境时才复制或回退。

## 2.2.21

- 桌面中枢的所有提示改为应用内对话框：发现新版本、卸载、移除项目、连接 MCP 都不再调用浏览器 `alert` / `confirm`。
- 应用内一键更新：有新版本时点击按钮可查看更新说明并「立即更新」，自动下载桌面更新包、校验版本、覆盖安装并重启，窗口自动刷新到新版本；失败时在对话框里给出原因和发布页入口。
- 桌面版安装完成后自动配置 MCP：写入 `mcp-config.json`，并把 `webpage-studio` 合并进 WorkBuddy（一定）以及检测到的 Cursor / Claude Desktop 配置；已有其他服务保留，无法解析的配置文件不动。卸载时清理指向本安装的条目。
- `mcp_server.py` 支持 `--workspace`（与桌面共用工作区）并写入心跳；桌面标题栏新增 MCP 状态徽标（已连接 / 未连接 · 点此连接），点开可一键写入配置或查看连接步骤。
- 智能体安装流程：新增 `INSTALL.md`，并在 `SKILL.md` 中要求智能体先询问用户选桌面版还是 Skill 版并列出两者特点。
- 端口已被占用时（重复双击快捷方式、更新后重启）不再静默失败：复用已运行的实例并打开它的窗口。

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
