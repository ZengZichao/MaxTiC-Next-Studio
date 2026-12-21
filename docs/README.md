# MaxTiC-Next Studio 文档 / Documentation

本目录与仓库根目录共同构成 MaxTiC-Next Studio 的文档体系：面向用户的中英双语说明，
加上面向贡献者的开发/发布约定与社区治理文件。

This directory, together with the repository root, forms the documentation system of
MaxTiC-Next Studio: a bilingual user-facing manual plus contributor, release and
community-governance documents.

## 文档地图 / Documentation map

| 文件 / File | 读者 / Audience | 内容 / Purpose |
|---|---|---|
| [README.md](../README.md) · [README.zh.md](../README.zh.md) | users & evaluators | Overview, platform support, install, quick start, build, tests, citation |
| [studio.en.md](studio.en.md) · [studio.md](studio.md) | end users | Full user guide: platform support, interface, parameters, run control, packaging |
| [CHANGELOG.md](../CHANGELOG.md) | users & maintainers | Version history ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/), SemVer) |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | contributors | Development setup, quality gates, UI invariants, documentation rules, release process |
| [CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md) | community | Contributor Covenant 2.1 |
| [.github/SECURITY.md](../.github/SECURITY.md) | reporters | Supported versions, private vulnerability reporting, scope |
| [CITATION.cff](../CITATION.cff) | citing authors | Machine-readable citation metadata |
| [Core manual](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/README.md) | users | Full bilingual manual of the core package `MaxTiC-Next` (external) |

## 编写约定 / Editorial conventions

### 1. 双语成对 / Bilingual pairs

- 面向用户的文档成对维护，且必须在同一次改动中同步更新：
  `README.md` ↔ `README.zh.md`，`docs/studio.en.md` ↔ `docs/studio.md`。
  两边的章节顺序、表格与数字保持一一对应。英文为主文档，中文为镜像。
- User-facing documents are maintained in pairs and updated in the same change:
  `README.md` ↔ `README.zh.md`, `docs/studio.en.md` ↔ `docs/studio.md`.
  Section order, tables and numbers stay parallel; English is primary, Chinese mirrors it.

### 2. 单一事实来源 / Single sources of truth

| 事实 / Fact | 以哪里为准 / Source of truth |
|---|---|
| 版本号 / Version | `pyproject.toml`（与 `src/maxtic_studio/__init__.py`、`CITATION.cff` 同步；发布流水线校验 `CITATION.cff` 与标签一致） |
| 界面文案与快捷键 / UI labels & shortcuts | `src/maxtic_studio/i18n.py`、`src/maxtic_studio/main_window.py` |
| 参数语义与默认值 / Parameter semantics | 核心仓库手册（`MaxTiC-Next` `docs/manual/`）与 `pyproject.toml` 中的核心依赖下限 |
| 平台矩阵与 CI / Platform matrix & CI | `.github/workflows/ci.yml`、`.github/workflows/release.yml` |
| 打包行为与产物 / Packaging | `packaging/maxtic_studio.spec`、`packaging/build_studio_bundle.py`、`packaging/check_bundle.py`、`packaging/make_app_icon.py`、`packaging/notarize_macos.sh` |

文档与代码冲突时，以事实来源为准并在同一次改动中修正文档；不要在本目录另写一份会漂移的
"参数大全"。

When docs and code disagree, fix the docs from the source of truth in the same change; do
not duplicate parameter tables here.

### 3. 依赖表述 / Dependency references

- 对核心依赖只允许两种表述：GitHub 仓库地址
  `https://github.com/ZengZichao/MaxTiC-Next`，或 PyPI 包名 `MaxTiC-Next`。
- 不要用本地目录路径描述仓库间依赖（由 `tests/test_app_icon.py` 的 `test_docs_*` 守卫）。
- Reference the core dependency only by its GitHub repository URL or the PyPI package name
  `MaxTiC-Next`; never describe the dependency by a local directory path (guarded by
  `tests/test_app_icon.py::test_docs_*`).

### 4. 事实性表述 / Factual claims

- 平台支持与打包说明只写经过验证的事实；未在 CI 或实机验证的路径必须标注
  “未验证 / not verified”，不得写成官方成品。
- 引用核心手册的章节时给出可点击的 GitHub 链接，并写明章节号。
- State only verified platform/packaging facts; mark unverified paths explicitly and never
  present them as official artefacts. Link core-manual chapters with their chapter numbers.

## 校验 / Checks

```bash
pytest tests/test_app_icon.py -q    # includes the documentation consistency guard tests
```

修改文档后至少运行上述用例，并通读双语对照确认配对完整。
After editing any document, run the check above and verify that both languages of the pair
were updated.