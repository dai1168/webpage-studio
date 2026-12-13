# 贡献指南

## 环境

只需要 Python 3.8+。没有构建系统、没有依赖、没有 Node。

```bash
git clone https://github.com/webpage-studio/webpage-studio.git
cd webpage-studio

python engine/scripts/init_project.py demo --dir /tmp/ws --template landing
python engine/scripts/check.py /tmp/ws/demo
python engine/scripts/workbench.py /tmp/ws/demo --open
```

Windows 上把 `python` 换成 `python`，macOS/Linux 常用 `python3`。

## 代码结构

| 目录 | 职责 | 进不进包里 |
|---|---|---|
| `engine/` | 技能本体：渲染器 `studio/render.py`、组件与主题注册表 `studio/schema.py`、三个 CLI、工作台 UI | 三个包都嵌一份 |
| `desktop/` | 桌面中枢：项目管理、开工作台、MCP 配置、更新提示 | 桌面包 |
| `plugin/` | MCP 服务器（stdio）与插件安装脚本 | 插件包 |
| `tools/build.py` | 从仓库组装三个 zip | 不进包 |

**改渲染规则改 `engine/studio/render.py`；加组件或主题改 `engine/studio/schema.py`；改工作台改 `engine/assets/workbench/`。** 不要在生成的 `index.html` 上改，它是构建产物。

## 加一个组件

1. 在 `engine/scripts/studio/schema.py` 的 `COMPONENTS` 里注册 `fields` 与 `defaults`，并加进 `SECTION_ORDER`。
2. 在 `engine/scripts/studio/render.py` 写 `r_<name>(p, path, ctx=None)`，登记到 `RENDERERS` 与 `ANCHORS`。
3. 用 `data-field="props.<key>"` 标记可编辑文本，工作台靠它做双击编辑。
4. 跑 `python engine/scripts/check.py <project>`，再在工作台里试一遍增删与排序。

## 提交前

```bash
# 模板检查必须 0 fail
for t in blank landing portfolio product event form; do
  python engine/scripts/init_project.py ci-$t --dir /tmp/ci --template $t --force >/dev/null
  python engine/scripts/check.py /tmp/ci/ci-$t
done

# 打包
python tools/build.py

# 更新检查的离线分支不能抛异常
python engine/scripts/update_check.py --repo x/y-does-not-exist --json || true
```

工作台改动请附一张改动前后的截图，并说明在 1600×1000 与 1440×900 下都正常。

## 约定

- **只用标准库**。不引入 npm、CDN、网络字体、遥测。任何新依赖都需要先说清楚为什么标准库做不到。
- **不破坏可编辑性**。AI 与用户都只改 `site.json`；页面里的文本节点必须带 `data-field`。
- **文案说人话**。不要「赋能」「一站式」「颠覆」；数字要能验证。
- **提交信息**：`<area>: <what>`，例如 `render: 修复 hero 居中失效`、`workbench: 预览支持设备外壳`。
- **一个 PR 一件事**。顺手重构请单独开。

## 发布

1. 改 `engine/VERSION` 与 `plugin/manifest.json` 的 `version`，两者必须一致。
2. 在 `CHANGELOG.md` 顶部加一节。
3. `git tag vX.Y.Z && git push origin vX.Y.Z`。

Actions 会构建、跑检查、比对 tag 与版本号，然后发布 Release。桌面版与插件版的更新检查读的就是这个 Release，所以**资产名不能改**：`webpage-studio-skill.zip`、`webpage-studio-desktop.zip`、`webpage-studio-deepseek.zip`。

## 关于 Apple 设计规范

`engine/references/apple-design.md` 是数值依据，`apple-prompt.md` 是给 AI 的提示词。**不要把它做成模板**：苹果风依赖字号阶梯与留白密度，固定模板只会产出「蓝白网页」。需要演示时让 AI 按提示词现场生成。
