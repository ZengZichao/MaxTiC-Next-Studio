# Contributing to MaxTiC-Next Studio

Thanks for your interest in contributing! This document covers the development setup,
quality gates, UI invariants, documentation conventions and the release process.
中文速览见文末。

## Development setup

Studio targets Python 3.9–3.13 (see `pyproject.toml`; CI runs 3.9–3.13 on Ubuntu). It
depends on the separate core repository
[`MaxTiC-Next`](https://github.com/ZengZichao/MaxTiC-Next) (published on PyPI) plus
PySide6 and matplotlib.

```bash
git clone https://github.com/ZengZichao/MaxTiC-Next-Studio
cd MaxTiC-Next-Studio
python -m pip install MaxTiC-Next          # core algorithm, from PyPI
python -m pip install -e ".[dev]"          # GUI deps + pytest / ruff / mypy / PyInstaller
```

Working on the core as well? Install it in editable mode before installing Studio:
`pip install -e /path/to/MaxTiC-Next`.

On a headless Linux machine the Qt offscreen platform also needs the system libraries used
by CI: `libgl1 libegl1 libxkbcommon0 libdbus-1-3 libfontconfig1`.

## Running the test suite

```bash
pytest tests/ -q                       # GUI tests switch to the offscreen Qt platform themselves
pytest tests/test_app_icon.py -q       # icon + documentation consistency checks
```

CI (`.github/workflows/ci.yml`) runs the suite on Ubuntu 22.04 / latest for Python
3.9–3.13, runs the lint-and-types job, and smoke-checks a macOS `.app` freeze on
`macos-latest`. Windows is not part of the matrix.

## Style checks (all blocking in CI)

```bash
ruff check src tests packaging
ruff format --check src tests packaging
mypy
```

Rule sets live in `pyproject.toml` (`[tool.ruff.lint]` and the `[tool.mypy]` overrides).

## UI invariants (please keep)

- `metrics.py` is the single source of truth for font sizes and control heights; apply them
  with `setFont()` / `setMinimumHeight()`. QSS keeps only colours, radii and padding — never
  `font-size` / `min-height`, which affect painting but not `sizeHint`.
- Both columns stay wrapped in a `QScrollArea`; rerun `enforce_metrics()` after a language
  switch, because English strings are longer and the reserved space must be recomputed.
- New user-facing strings go through `i18n.py` (`_()`) and must exist in both the `zh` and
  `en` tables.
- Studio calls `maxtic_next.api.rank` in-process and rewrites no computation; do not
  re-implement algorithm logic in this repository.

## Documentation conventions

- User-facing documents are bilingual pairs and must be updated in the same change, keeping
  section order parallel: `README.md` ↔ `README.zh.md`, `docs/studio.en.md` ↔
  `docs/studio.md`.
- Reference the core dependency only by its GitHub repository URL
  (`https://github.com/ZengZichao/MaxTiC-Next`) or the PyPI name `MaxTiC-Next`, never by a
  local directory path. `tests/test_app_icon.py` guards this rule.
- Facts have single sources of truth: version in `pyproject.toml` (kept in sync with
  `src/maxtic_studio/__init__.py` and `CITATION.cff`), UI labels and shortcuts in
  `src/maxtic_studio/i18n.py` and `src/maxtic_studio/main_window.py`, packaging behaviour in
  `packaging/maxtic_studio.spec` and `packaging/build_studio_app.sh`.
- See [`docs/README.md`](docs/README.md) for the documentation map.

## Commit and pull-request conventions

- Follow Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, …), as in the history.
- Open pull requests against `main`; all CI checks are required before merge.
- Keep docs and code in the same change when behaviour, UI labels or shortcuts change.

## Release process

1. Bump the version in `pyproject.toml` and `src/maxtic_studio/__init__.py`.
2. Update `CITATION.cff` (`version`, `date-released`, cited core reference).
3. If the validated core release changed, bump `CORE_REF` in **both**
   `.github/workflows/ci.yml` and `.github/workflows/release.yml`. The install-time floor
   (`MaxTiC-Next>=0.2.0`) only moves when a new core API is actually used.
4. Update `CHANGELOG.md`.
5. Tag with an annotated tag (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`) and push it. The
   Release workflow checks that `CITATION.cff`'s `version` matches the tag, freezes the
   macOS `.app`, zips it as `MaxTiC-Next-Studio-<version>-macos.zip` and publishes a GitHub
   Release; Zenodo archives the release via its webhook.

## License

By contributing, you agree that your contributions are licensed under the repository
license (CeCILL-2.1).

---

## 中文速览

- 开发安装：`pip install MaxTiC-Next` 后执行 `pip install -e ".[dev]"`；无显示器的 Linux
  还需 CI 所列的 Qt 系统库（`libgl1 libegl1 libxkbcommon0 libdbus-1-3 libfontconfig1`）。
- 提交前自检：`pytest tests/ -q`、`ruff check src tests packaging`、
  `ruff format --check src tests packaging`、`mypy`。
- UI 约定：字号与控件高度只在 `metrics.py` 定义，并用 `setFont()` / `setMinimumHeight()`
  落地；QSS 不写 `font-size` / `min-height`。新文案必须同时进入 `i18n.py` 的 `zh` 与
  `en` 两张表。算法只在核心仓库维护，本仓库不下沉计算逻辑。
- 文档约定：中英文档成对且同一次改动同步（`README.md` ↔ `README.zh.md`，
  `docs/studio.en.md` ↔ `docs/studio.md`）；核心依赖只用 GitHub 仓库地址或 PyPI 包名
  `MaxTiC-Next` 表述；文档地图与事实来源见 `docs/README.md`。
- 提交信息遵循 Conventional Commits；向 `main` 发起 PR，全部 CI 通过后合并。
- 发版：同步 `pyproject.toml` / `__init__.py` / `CITATION.cff` 的版本号，更新
  `CHANGELOG.md`，需要时同步 `ci.yml` 与 `release.yml` 两处 `CORE_REF`，打带注释的
  `vX.Y.Z` 标签触发 Release 流水线。