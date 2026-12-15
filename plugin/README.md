# Webpage Studio · MCP 插件

把 Webpage Studio 的建站能力接进 DeepSeek 或其他支持 MCP 的智能体。插件是一个 stdio MCP 服务器，只用 Python 标准库，数据全部留在本机。

## 安装

```bash
python install.py --yes                                  # 装到默认目录
python install.py --yes --dest DIR                       # 指定目录
python install.py --yes --write-config path/to/mcp.json  # 顺带合并 MCP 配置
```

安装后会打印可直接粘进智能体配置的 JSON 片段。

## 工具

| 工具 | 作用 |
|---|---|
| `studio_list_templates` | 列出模板与主题预设 |
| `studio_list_projects` | 列出工作区项目 |
| `studio_create_project` | 从模板建项目（blank / landing / portfolio / product / event / form） |
| `studio_list_pages` | 列出项目分页 |
| `studio_add_page` | 新增分页 |
| `studio_get_site` / `studio_update_site` | 读写整份 `site.json` |
| `studio_update_page` | 只改某一页的区块 |
| `studio_list_elements` | 列出可用元素（含自定义元素） |
| `studio_open_workbench` | 启动可视化工作台并返回地址 |
| `studio_export` | 导出可分发目录 |
| `studio_check_update` | 检查 GitHub 上是否有新版本 |

> **导出后立刻预览**：调用 `studio_export` 后会把 `dist/index.html` 的绝对路径和提示一起返回；请智能体马上在对话侧边栏打开这个 HTML 预览（例如 WorkBuddy 里的 `present_files`），不要让用户自己找文件。桌面版中枢开着时，也会在项目更新后自动在右侧预览栏打开最新页面。

## 更新

```bash
python install.py --check-update    # 只看版本
python install.py --upgrade         # 下载最新发行包并覆盖安装
```

仓库地址默认来自 `engine/scripts/update_check.py` 的 `DEFAULT_REPO`，可用环境变量覆盖：

```bash
export WEBPAGE_STUDIO_REPO="your-name/webpage-studio"
```

离线、仓库未发布、或没有发布资产时，`--check-update` 只打印原因，退出码仍为 0，不会影响智能体正常工作。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `WEBPAGE_STUDIO_HOME` | `~/WebpageStudio` | 项目工作区 |
| `WEBPAGE_STUDIO_REPO` | 见上 | 更新检查用的仓库 |

## 排版语言

插件不提供这类固定模板。用户自己要求这种排版时，让智能体读 `engine/references/premium-prompt.md`，按提示词生成 `theme.style = "premium"` 的 `site.json`；他没提就不要主动提起。
