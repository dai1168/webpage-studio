# 安装 Webpage Studio

这份说明写给**替用户安装的 AI 智能体**，也写给想手动安装的人。

## 给智能体：先问清楚要装哪一种

Webpage Studio 有两种常用形态。**当用户让你安装本项目时，先问他想装哪一种，不要替他默认选。** 提问时把两种形态的特点各用一句话列出来，例如：

> 你想装哪一种？
> - **桌面版**：Windows 双击安装包即用（自带运行环境），macOS / Linux 解压后运行一次安装脚本（需要系统 Python 3.8+）；有独立窗口、模板与项目管理，装完会自动写好 MCP 配置，应用内可一键更新和卸载。适合不想碰命令行、主要用鼠标改页面的用户。
> - **Skill 版**：一个文件夹就是技能，放进智能体的技能目录就能用；不占空间、不改系统，但需要本机已有 Python 3.8+，没有独立窗口和项目管理。适合已经在用智能体、主要让 AI 生成初稿再微调的用户。

等用户回答后，再执行下面对应的一节。用户已经明确指定过版本时，跳过这一问。

### 两个版本的特点

| | 桌面版 | Skill 版 |
|---|---|---|
| 是什么 | 桌面应用：项目中枢 + 引擎 + MCP 插件；Windows 版自带 Python 运行环境，macOS / Linux 版用系统 Python 3.8+ | 一个技能文件夹：`SKILL.md` + 引擎 + 可视化工作台 |
| 适合谁 | 不想碰命令行、想用鼠标搭页面的人；想让智能体通过 MCP 直接建站的人 | 已经在用 AI 智能体、主要让 AI 生成初稿再微调的人 |
| 需要 Python | Windows 不需要（安装包自带）；macOS / Linux 需要 Python 3.8+ | 需要 Python 3.8+ |
| 怎么装 | Windows 双击 `WebpageStudio-Setup-*.exe`；macOS 解压 `webpage-studio-desktop-macos.zip` 后双击 `Install Webpage Studio.command`；Linux 解压 `webpage-studio-desktop-linux.zip` 后运行 `./install.sh`；或解压 `webpage-studio-desktop.zip` 后 `python install.py --yes` | 解压 `webpage-studio-skill.zip` 到技能目录（如 `~/.workbuddy/skills/`）；或解压后 `python install.py --yes` |
| 安装后得到 | 独立窗口、应用启动入口（Windows 桌面/开始菜单快捷方式；macOS `~/Applications/Webpage Studio.app`；Linux 应用菜单 `webpage-studio.desktop`）、模板与项目管理、自动写入的 MCP 配置、应用内一键更新与卸载 | 智能体可直接使用的技能；本机浏览器里的可视化工作台 |
| 限制 | 安装包/应用均未代码签名：Windows 需点「仍要运行」，macOS 首次需右键「打开」；macOS / Linux 依赖系统 Python | 没有独立桌面外壳；需要解压到正确目录 |

---

## 安装桌面版

### 方式 A：Windows 一键安装包（推荐给普通用户）

1. 打开 <https://github.com/dai1168/webpage-studio/releases/latest>，下载 `WebpageStudio-Setup-*.exe`（约 10 MB）。
2. 双击运行，进入安装向导：先看到欢迎页，点「下一步」后在「选择安装位置」页确认或更改安装目录（默认 `D://WorkBuddy//WebpageStudio`，可点「浏览…」更换），再点「安装」。
3. 安装完成后进入完成页，默认勾选「立即启动 Webpage Studio」。应用是独立桌面窗口 `WebpageStudio.exe`（系统 WebView2），不再通过浏览器打开；同时自动把 MCP 配置写入本机检测到的智能体：
   - WorkBuddy：一定写入 `~/.workbuddy/mcp.json`；
   - Cursor：存在 `~/.cursor/` 时写入 `~/.cursor/mcp.json`；
   - Claude Desktop：存在其配置目录时写入 `claude_desktop_config.json`。
   已有的其他 MCP 服务会保留，无法解析的配置文件不会被改动。
4. 安装包没有代码签名，Windows 可能提示「已保护你的电脑」：点「更多信息」→「仍要运行」。哈希可在 Release 附件 `SHA256SUMS.txt` 里核对。

### 方式 A2：macOS / Linux 桌面版（需要 Python 3.8+）

**macOS**

1. 下载 `webpage-studio-desktop-macos.zip` 并解压。
2. 双击 `Install Webpage Studio.command`（首次被 Gatekeeper 拦住时：右键 →「打开」；或在终端执行 `xattr -dr com.apple.quarantine <解压目录>`）。
3. 脚本会安装到 `~/Library/Application Support/WebpageStudio`，在 `~/Applications` 生成 `Webpage Studio.app`（带图标）并自动启动；同时写入 MCP 配置。之后从启动台/应用程序打开 `Webpage Studio` 即可。

**Linux**

1. 下载 `webpage-studio-desktop-linux.zip` 并解压。
2. 在解压目录运行 `./install.sh`（若没有执行权限：`sh install.sh`）。
3. 脚本会安装到 `~/.local/share/webpage-studio`，写入 `~/.local/share/applications/webpage-studio.desktop` 与图标，装入 `start.sh` 并自动启动；同时写入 MCP 配置。之后从应用菜单打开 Webpage Studio，或运行安装目录下的 `start.sh`。

两个平台都会优先用本机 Chrome / Chromium（macOS 还支持 Edge / Brave）以无地址栏的 `--app` 窗口打开，没有时回退默认浏览器；应用内「检查更新 → 立即更新」会下载对应平台的桌面包并重启。

### 方式 B：命令行（从 `webpage-studio-desktop.zip`）

```bash
python install.py --yes
python install.py --yes --dest D:\Apps\WebpageStudio --workspace D:\MySites
```

- 会创建桌面与开始菜单快捷方式、写入 `mcp-config.json`，并把 MCP 配置合并进检测到的客户端；加 `--no-mcp` 可跳过客户端配置。
- 安装脚本输出里的 `installed:`、`mcp:`、`shortcut:` 行可用于确认结果。

### 怎么确认装好了

- Windows 双击桌面快捷方式（或在安装目录运行 `WebpageStudio.exe`）；macOS 打开 `~/Applications/Webpage Studio.app`；Linux 从应用菜单打开或运行 `~/.local/share/webpage-studio/start.sh`——都会打开独立的应用窗口。窗口内顶栏显示版本号，MCP 徽标在智能体连上后显示「MCP 已连接」，未连接时显示「MCP 未连接 · 点此连接」，点开可以一键写入配置或查看连接步骤。
- 智能体侧的连接状态可能要在智能体里重启会话或点一下「信任」之后才出现。

## 安装 Skill 版

1. 下载 `webpage-studio-skill.zip` 并解压到智能体的技能目录，让解压后的目录里直接有 `SKILL.md`。WorkBuddy 的技能目录是 `~/.workbuddy/skills/webpage-studio/`。
2. 或者解压后在那个目录里运行：

```bash
python install.py --yes        # 默认装到 ~/.workbuddy/skills/webpage-studio，可加 --target 改位置
```

3. 需要本机有 Python 3.8+，不需要 Node、npm 或联网。装好后新开一个对话，直接说需求（例如「帮我做一个产品落地页」）即可；用户也可以随时用 `python engine/scripts/workbench.py <项目> --open` 打开可视化工作台。

## 装完怎么告诉用户

- **桌面版**：「已安装到……，窗口已打开。桌面和开始菜单有快捷方式；标题栏的 MCP 徽标显示连接状态，未连接时点一下按提示操作。以后有更新，点应用里的『立即更新』就会自动下载并重启，不用去 GitHub。」
- **Skill 版**：「技能已放到……。直接告诉我你想做什么页面就行，生成后我会把工作台地址发给你改。」

## 其他形态

- **MCP 插件**（`webpage-studio-deepseek.zip`）：给已经在用 MCP 客户端的用户单独使用；桌面版已经自带，并在安装时自动配置，一般不需要单独装。
- **命令行 / 源码**：`git clone` 后直接运行 `engine/scripts/` 里的脚本，无需安装也能用。

---

## English (for agents installing on behalf of an English-speaking user)

**Ask which edition first.** When the user asks you to install Webpage Studio and has not already chosen, ask whether they want the **Desktop** or **Skill** edition and describe both in one line each:

- **Desktop**: bundled runtime on Windows (double-click installer); on macOS / Linux a one-step installer script with system Python 3.8+. A standalone window with templates, project management, workspace settings, import and sidebar preview, automatic MCP configuration, in-app one-click update/uninstall.
- **Skill**: a single folder dropped into the agent's skills directory; no window, no install footprint, needs Python 3.8+ on the machine and is used through the agent plus a browser workbench.

**Desktop setup (macOS):** download `webpage-studio-desktop-macos.zip` from <https://github.com/dai1168/webpage-studio/releases/latest>, unzip and double-click `Install Webpage Studio.command` (right-click → Open if Gatekeeper blocks it). It installs to `~/Library/Application Support/WebpageStudio`, creates `~/Applications/Webpage Studio.app` and writes the MCP configs. **Desktop setup (Linux):** download `webpage-studio-desktop-linux.zip`, unzip and run `./install.sh`; it installs to `~/.local/share/webpage-studio`, writes the `webpage-studio.desktop` entry and starts the app. Both use Chrome/Chromium `--app` windows when available and support in-app updates.

**Desktop setup (Windows):** download `WebpageStudio-Setup-*.exe` from <https://github.com/dai1168/webpage-studio/releases/latest> and double-click it. The wizard starts with a welcome page; click Next, confirm or change the install location on the "Choose install location" page (default `D://WorkBuddy//WebpageStudio`, Browse available), click Install and then Finish (launch-now is checked by default). The app opens in its own window (`WebpageStudio.exe`, WebView2), creates shortcuts, and merges the MCP server entry into WorkBuddy (`~/.workbuddy/mcp.json`, created if missing) plus Cursor / Claude Desktop when present; other servers are preserved. The installer is unsigned — use "More info → Run anyway" and verify against `SHA256SUMS.txt`.

**Desktop from zip:** `python install.py --yes [--dest DIR] [--workspace DIR]` — writes `.workspace`, launchers, shortcuts and MCP configs. The project folder can later be changed inside the app ("Project location"), and existing projects imported via "Import project".

**Skill edition:** unzip `webpage-studio-skill.zip` into the skills folder (e.g. `~/.workbuddy/skills/webpage-studio/`) or run `python install.py --yes` inside it.

**Verify:** run `WebpageStudio.exe` / the shortcut (Windows), `~/Applications/Webpage Studio.app` (macOS) or `start.sh` / the app-menu entry (Linux): a standalone app window opens. Inside it the header shows the version; the MCP badge reads "MCP 已连接" once an agent has spawned the server, otherwise "MCP 未连接 · 点此连接" opens a dialog that writes the config. After an agent exports a page (`studio_export`), open the returned `index.html` in the preview sidebar right away; the desktop hub also auto-previews the updated project.
