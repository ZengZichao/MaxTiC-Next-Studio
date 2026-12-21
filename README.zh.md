# MaxTiC-Next Studio

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23053056.svg)](https://doi.org/10.5281/zenodo.23053056)
[![CI](https://github.com/ZengZichao/MaxTiC-Next-Studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ZengZichao/MaxTiC-Next-Studio/actions/workflows/ci.yml)
[![License: CeCILL-2.1](https://img.shields.io/badge/License-CeCILL--2.1-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![ORCID](https://img.shields.io/badge/ORCID-0000--0001--6553--970X-a6ce39?logo=orcid&logoColor=white)](https://orcid.org/0000-0001-6553-970X)

> 原生桌面端（PySide6 / Qt 6）· 中英双语界面 · 亮暗双主题 · 免浏览器引擎

**语言：** [English](README.md) · 中文
**使用说明：** [docs/studio.md](docs/studio.md) · [docs/studio.en.md](docs/studio.en.md)
**文档索引：** [docs/README.md](docs/README.md) · **更新日志：** [CHANGELOG.md](CHANGELOG.md)

MaxTiC 用「最大时间一致性（MTC）」给物种树内部节点排序，以解释基因横向转移（HGT）
约束。本仓库是它的**图形化前端**：选文件、调参数、点运行、看排名、导出报告。

算法本身不在这里——它来自独立仓库 **[`MaxTiC-Next`](https://github.com/ZengZichao/MaxTiC-Next)**
（CLI + Python API，已发布到 PyPI）。Studio 只是入口与展示层：同进程调用
`maxtic_next.api.rank`，不重写任何计算。两个仓库各自独立发行，互不含对方代码。

## 目录

- [平台支持](#平台支持)
- [安装](#安装)
- [启动](#启动)
- [快速开始](#快速开始)
- [界面](#界面)
- [语言与主题](#语言与主题)
- [打包为桌面应用](#打包为桌面应用)
- [开发与测试](#开发与测试)
- [目录结构](#目录结构)
- [文档](#文档)
- [引用](#引用)
- [许可](#许可)

## 平台支持

| 平台 | 源码安装（pip） | 预编译成品 | 自动化验证 |
|---|---|---|---|
| macOS | ✅ 支持 | ✅ `MaxTiC-Next-Studio-<版本>-macos.zip`（`.app`；ad-hoc 签名，仅在配置 Apple 签名凭据时公证） | ✅ `macos-latest`（Python 3.12）完整 GUI 测试 + `.app` 冻结与启动冒烟 |
| Linux | ✅ 支持 | ✅ `MaxTiC-Next-Studio-<版本>-linux-<arch>.tar.gz`（onedir） | ✅ Ubuntu 22.04 / latest（Python 3.9–3.13）完整 GUI 测试 + 产物冻结与启动冒烟 |
| Windows | ✅ 支持 | ✅ `MaxTiC-Next-Studio-<版本>-windows-<arch>.zip`（onedir，内嵌多尺寸 `.ico`） | ✅ `windows-latest`（Python 3.12）完整 GUI 测试 + 产物冻结与启动冒烟 |

- 运行时本身与平台无关：纯 Python + PySide6（Qt 6）+ matplotlib；路径、设置、文件对话框、
  拖放与打开报告全部走 `os.path` / Qt 接口，`src/` 内没有平台分支；平台相关代码只存在于
  `packaging/`（macOS 的 `.icns`、Windows 的 `.ico`）。
- 自 v0.2.2 起，[Releases](https://github.com/ZengZichao/MaxTiC-Next-Studio/releases) 同时
  发布三平台冻结产物，CI 也会在三个平台上实际冻结并冒烟验证。三平台产物都**没有**商业代码
  签名证书；macOS 的 ad-hoc 签名不等于公证（在仓库配置好文档列出的 Apple Secrets 后，发布
  流水线会自动执行 Developer ID 签名与公证）。
- Linux 产物需要常规桌面图形栈（X11/Wayland、GL/EGL、xkbcommon、fontconfig、D-Bus），中文
  界面还需要系统装有 CJK 字体（如 `fonts-noto-cjk`）——Qt 不内置字体。首次打开说明与细节见
  [docs/studio.md](docs/studio.md#12-打包分发)。

## 安装

需要 **Python ≥ 3.9**（CI 覆盖 3.9–3.13）。Studio 本身按 GitHub 仓库安装；核心算法包已发布到 PyPI。

```bash
# 1) 核心算法（CLI + Python API）
pip install MaxTiC-Next

# 2) 本仓库（会一并拉起 PySide6 与 matplotlib）
pip install "git+https://github.com/ZengZichao/MaxTiC-Next-Studio.git"
```

第 1 步可以省略：`pyproject.toml` 已声明 `MaxTiC-Next>=0.2.0`，pip 会自动从 PyPI 解析。
已克隆到本地时改用可编辑安装：`pip install -e /path/to/MaxTiC-Next`（或
`pip install MaxTiC-Next`），再在本仓库执行 `pip install -e .`。

## 启动

```bash
maxtic-studio          # 或：python -m maxtic_studio
```

没有安装 GUI 依赖时，`maxtic-studio` 不会抛裸回溯，而是打印安装指引并以退出码 `3` 退出；
命令行功能（核心包提供的 `maxtic-next`）不受影响。

## 快速开始

1. 启动 `maxtic-studio`
2. 菜单 → **运行** → **用示例数据演示**（自动加载 `examples/minitree.tree` + `examples/Cyano_CUTConstraints.tsv`）
3. 点击 **运行 ▶**；日志面板实时显示进度，完成后右侧出现排名表与条形图
4. 点击 **在外部浏览器打开 HTML 报告** 查看交互式报告

完整说明见 [`docs/studio.md`](docs/studio.md)。

## 界面

```
┌────────────────────────────────────────────────────────────────────┐
│ [▶ 运行] [■ 取消]  预设:[▾] [重置默认]      [中文▾] [ 浅色]  就绪 │
├───────────────────────────┬────────────────────────────────────────┤
│ 基本设置 │ 高级参数        │ 结果：4 张指标卡 / 排名表 / 条形图     │
│  输入 · 核心参数 · CLI    │ 报告 · 导出 CSV/PNG/PDF                │
├───────────────────────────┴────────────────────────────────────────┤
│ 日志（等宽、着色、可复制/保存）                                    │
└────────────────────────────────────────────────────────────────────┘
```

- **实时 CLI 预览**：面板里改任何参数，下方即时给出可复制粘贴复现同一次运行的命令行。
- **表 ↔ 图联动**：点排名表某一行，条形图对应条高亮。
- **协作式取消**：长跑任务不会强杀，当前阶段跑完后干净退出。
- **拖拽输入**：物种树 / 约束文件可直接拖进输入框；目录位置被记住。

## 语言与主题

两个开关都在**工具条右侧**，一眼可见，不必翻菜单：

| | 入口 | 行为 |
|---|---|---|
| 界面语言 | 「中文 / English」按钮 · 设置菜单 · `Ctrl+Shift+L` | 立即重画全部面板、标签页、按钮、占位符与图表标题，无需重启 |
| 界面主题 | 「☀ 浅色 / ☾ 深色」按钮 · 设置菜单 · `Ctrl+Shift+D` | QPalette、QSS、表格斑马纹与 matplotlib 配色同源切换 |

偏好写入 `QSettings`，重启保留。实现见 `i18n.py`（轻量 dict 翻译表，不引入 Qt Linguist
构建步骤）与 `theme.py`（一套设计令牌，浅/深只换值不换结构）。

## 打包为桌面应用

一个脚本即可构建当前平台的产物（会清空并重建 `build/` 与 `release/`）：

```bash
pip install MaxTiC-Next && pip install -e ".[dev]"   # dev 额外依赖提供 PyInstaller
python packaging/build_studio_bundle.py
python packaging/check_bundle.py --launch            # 目录结构检查 + offscreen 启动冒烟
```

| 平台 | `release/` 下的产物 | 发布资产 |
|---|---|---|
| macOS | `MaxTiC-Next-Studio.app` | `MaxTiC-Next-Studio-<版本>-macos.zip` |
| Linux | `MaxTiC-Next-Studio/MaxTiC-Next-Studio`（onedir） | `MaxTiC-Next-Studio-<版本>-linux-<arch>.tar.gz` |
| Windows | `MaxTiC-Next-Studio/MaxTiC-Next-Studio.exe`（onedir，多尺寸 `.ico`） | `MaxTiC-Next-Studio-<版本>-windows-<arch>.zip` |

图标统一由 SVG 母版现场渲染：macOS 用 `iconutil` 生成 `.icns`，Windows 用 Pillow 封装 `.ico`
（matplotlib 已依赖 Pillow）。macOS 上原有的 `bash packaging/build_studio_app.sh` 仍可用，
内部委托给同一个 Python 脚本。未公证的 `.app` 首次打开会被 Gatekeeper 拦下（右键 → 打开，或
`xattr -cr release/MaxTiC-Next-Studio.app`）；未签名的 Windows exe 可能触发 SmartScreen。
详见 [docs/studio.md](docs/studio.md#12-打包分发)。

## 开发与测试

```bash
pip install MaxTiC-Next && pip install -e ".[dev]"
pytest tests/ -q                 # GUI 用例自动切换 Qt offscreen 平台（QT_QPA_PLATFORM=offscreen）
ruff check src tests packaging
ruff format --check src tests packaging
mypy
```

CI 在 Ubuntu 22.04 / latest（Python 3.9–3.13）、`windows-latest` 与 `macos-latest`
（Python 3.12）上运行完整 GUI 测试套件，另含 lint/类型检查，并在三个平台上做桌面产物冻结与
启动冒烟。开发约定与发布流程见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 目录结构

```
src/maxtic_studio/
├── main.py            入口：QApplication + 主题装配
├── main_window.py     主窗口：工具条 / 分割布局 / 菜单 / 运行控制 / 偏好
├── metrics.py         控件尺寸与字号令牌（布局与绘制的唯一事实来源）
├── theme.py           浅/深设计令牌 → QPalette + QSS
├── appicon.py         定位并渲染 SVG 图标母版（源码/安装/冻结三态通用）
├── i18n.py            中/英翻译表与 _() 查询
├── params.py          参数收集、校验、JSON 互转、CLI 命令拼装
├── run_engine.py      QThread 运行引擎（日志流 / 阶段 / 取消）
├── cancellation.py    StopToken / 每任务 stdout 守卫
├── node_scores.py     逐节点目标值变化量（不依赖 Qt）
├── results_view.py    排名表模型
├── widgets/           输入 / 高级参数 / 结果 / 日志 四个面板
└── assets/            maxtic-studio.svg —— 应用图标唯一母版
packaging/             PyInstaller spec、跨平台构建/自检脚本、SVG→.icns/.ico 图标生成器、macOS 公证辅助脚本
examples/              演示数据（随冻结产物内置）
docs/                  使用说明（中 / 英）与文档索引
tests/                 GUI 冒烟、布局不重叠、适配器显隐矩阵、图标与文档一致性检查
.github/               CI / 发布流水线、安全策略、CODEOWNERS
CHANGELOG.md           版本历史（Keep a Changelog）
CONTRIBUTING.md        开发安装、自检、文档约定与发布流程
CODE_OF_CONDUCT.md     Contributor Covenant 2.1
CITATION.cff           机器可读的引用元数据
```

## 文档

| 文档 | 内容 |
|---|---|
| [docs/studio.md](docs/studio.md) · [docs/studio.en.md](docs/studio.en.md) | 使用说明：平台支持、界面、参数、运行控制、打包分发 |
| [docs/README.md](docs/README.md) | 文档地图与编写约定 |
| [CHANGELOG.md](CHANGELOG.md) | 版本历史 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 开发安装、质量门禁、发布流程 |
| [.github/SECURITY.md](.github/SECURITY.md) | 支持版本、私下报告漏洞、适用范围 |
| [CITATION.cff](CITATION.cff) | 如何引用 Studio、核心算法与原始 MaxTiC 论文 |
| [核心手册](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/README.md) | 算法包 `MaxTiC-Next` 的完整中英双语手册 |

## 引用

使用 MaxTiC-Next Studio 时，请同时引用本桌面前端、核心算法 `MaxTiC-Next` 与原始 MaxTiC
论文。机器可读元数据见 [CITATION.cff](CITATION.cff)。

- Studio DOI：[10.5281/zenodo.23053056](https://doi.org/10.5281/zenodo.23053056)
- 核心算法 DOI：[10.5281/zenodo.23053050](https://doi.org/10.5281/zenodo.23053050)
- 原始 MaxTiC：Tannier, E. *MaxTiC: Fast ranking of a phylogenetic tree by Maximum Time
  Consistency with lateral gene transfers.* [doi:10.1101/127548](https://doi.org/10.1101/127548)

## 许可

CeCILL 2.1（与核心仓库一致）——见 [LICENSE](LICENSE)。图表依赖 matplotlib（PSF 系），
GUI 依赖 PySide6（LGPL）。