# MaxTiC-Next Studio

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23053056.svg)](https://doi.org/10.5281/zenodo.23053056)
[![CI](https://github.com/ZengZichao/MaxTiC-Next-Studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ZengZichao/MaxTiC-Next-Studio/actions/workflows/ci.yml)
[![License: CeCILL-2.1](https://img.shields.io/badge/License-CeCILL--2.1-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![ORCID](https://img.shields.io/badge/ORCID-0000--0001--6553--970X-a6ce39?logo=orcid&logoColor=white)](https://orcid.org/0000-0001-6553-970X)

> Native desktop front-end (PySide6 / Qt 6) for MaxTiC-Next · bilingual UI (English / 中文) · light & dark themes · no browser engine

**Language:** English · [中文](README.zh.md)
**User guide:** [docs/studio.en.md](docs/studio.en.md) · [docs/studio.md](docs/studio.md)
**Docs index:** [docs/README.md](docs/README.md) · **Changelog:** [CHANGELOG.md](CHANGELOG.md)

MaxTiC ranks the internal nodes of a species tree by **Maximum Time Consistency** (MTC)
against lateral gene transfer constraints. This repository is its **graphical front-end**:
pick files, tune parameters, run, read the ranking, export reports.

The algorithm itself lives in a separate repository,
**[`MaxTiC-Next`](https://github.com/ZengZichao/MaxTiC-Next)** (CLI + Python API, published on
PyPI). Studio is only an entry point and a view: it calls `maxtic_next.api.rank` in-process
and rewrites no computation. Each repository ships independently and contains none of the
other's code.

## Contents

- [Platform support](#platform-support)
- [Install](#install)
- [Launch](#launch)
- [Quick start](#quick-start)
- [Interface](#interface)
- [Language and theme](#language-and-theme)
- [Building the desktop app](#building-the-desktop-app)
- [Development and tests](#development-and-tests)
- [Repository layout](#repository-layout)
- [Documentation](#documentation)
- [Citation](#citation)
- [License](#license)

## Platform support

| Platform | From source (`pip`) | Prebuilt bundle | Automated checks |
|---|---|---|---|
| macOS | ✅ supported | ✅ `MaxTiC-Next-Studio-<version>-macos.zip` from GitHub Releases (un-notarized `.app`) | `.app` freeze smoke check on `macos-latest` |
| Linux | ✅ supported | — (build it yourself with PyInstaller) | ✅ full GUI test suite on Ubuntu 22.04 / latest, Python 3.9–3.13 |
| Windows | ⚠️ expected to work from source (pure Python + Qt, no platform branches in `src/`) | — | not covered by CI |

- The runtime code is platform-neutral: pure Python, PySide6 (Qt 6) and matplotlib; paths,
  settings, file dialogs, drag-and-drop and report opening all go through `os.path` / Qt APIs.
- Official binary releases are **macOS only** as of v0.2.1 (see
  [Releases](https://github.com/ZengZichao/MaxTiC-Next-Studio/releases)):
  `packaging/maxtic_studio.spec`, `packaging/build_studio_app.sh` and `release.yml` target
  the macOS `.app` bundle. Linux and Windows have no official artifacts.
- On Linux / Windows `pyinstaller packaging/maxtic_studio.spec --noconfirm` produces a plain
  PyInstaller onedir directory without a custom application icon; that path is not verified
  in CI. Details: [docs/studio.en.md](docs/studio.en.md#12-packaging-and-distribution).

## Install

Requires **Python ≥ 3.9** (CI covers 3.9–3.13). Studio itself is installed from GitHub; the
core algorithm is published on PyPI.

```bash
# 1) core algorithm (CLI + Python API)
pip install MaxTiC-Next

# 2) this repository (pulls in PySide6 and matplotlib)
pip install "git+https://github.com/ZengZichao/MaxTiC-Next-Studio.git"
```

Step 1 can be omitted: `pyproject.toml` declares `MaxTiC-Next>=0.2.0` and pip resolves it
from PyPI automatically. Working from local clones instead: `pip install -e /path/to/MaxTiC-Next`
(or `pip install MaxTiC-Next`), then `pip install -e .` in this repository.

## Launch

```bash
maxtic-studio          # or: python -m maxtic_studio
```

If the GUI dependencies are missing, `maxtic-studio` prints install instructions and exits
with status `3` instead of dumping a bare traceback. The CLI (`maxtic-next`, provided by the
core package) is unaffected.

## Quick start

1. Run `maxtic-studio`
2. Menu → **Run** → **Run Demo** (loads `examples/minitree.tree` + `examples/Cyano_CUTConstraints.tsv`)
3. Click **Run ▶**; the log streams progress and the ranking table and bar chart appear on the right
4. Click **Open HTML Report** to view the interactive report in your default browser

Full walkthrough: [`docs/studio.en.md`](docs/studio.en.md).

## Interface

```
┌────────────────────────────────────────────────────────────────────┐
│ [▶ Run] [■ Cancel]  Preset:[▾] [Reset]      [English▾] [ Light]  │
├───────────────────────────┬────────────────────────────────────────┤
│ Basic │ Advanced          │ Results: 4 metric cards / table / chart│
│  input · core params · CLI│  report · export CSV/PNG/PDF           │
├───────────────────────────┴────────────────────────────────────────┤
│ Log (monospace, colourised, copy/save)                             │
└────────────────────────────────────────────────────────────────────┘
```

- **Live CLI preview** — every parameter edit immediately yields the exact command line
  that reproduces the run.
- **Table ↔ chart linking** — selecting a ranking row highlights the matching bar.
- **Cooperative cancellation** — a long run finishes its current stage and exits cleanly
  rather than being killed.
- **Drag & drop** — drop species trees and constraint files onto the inputs; the last
  directory is remembered.

## Language and theme

Both switches sit in the **toolbar**, always visible — no menu digging:

| | Entry points | Behaviour |
|---|---|---|
| Language | "中文 / English" button · Settings menu · `Ctrl+Shift+L` | Redraws every panel, tab, button, placeholder and chart title immediately; no restart |
| Theme | "☀ Light / ☾ Dark" button · Settings menu · `Ctrl+Shift+D` | QPalette, QSS, table striping and matplotlib colours all switch from one token set |

Preferences persist in `QSettings`. See `i18n.py` (a lightweight dict table — no Qt
Linguist build step) and `theme.py` (one design token set; light and dark only change
values, never structure).

## Building the desktop app

**macOS** (official artifact path):

```bash
pip install MaxTiC-Next && pip install -e ".[dev]"   # dev extra provides PyInstaller
bash packaging/build_studio_app.sh                   # -> release/MaxTiC-Next-Studio.app
```

GitHub Releases attach `MaxTiC-Next-Studio-<version>-macos.zip` (unzip to obtain
`MaxTiC-Next-Studio.app`). An un-notarized `.app` is blocked by Gatekeeper on first launch:
right-click → Open, or `xattr -cr release/MaxTiC-Next-Studio.app`.

**Linux / Windows** (no official bundle; not verified in CI): the documented fallback is
`pyinstaller packaging/maxtic_studio.spec --noconfirm`. The macOS `BUNDLE` step is a no-op
there, so it yields a plain onedir directory (`dist/MaxTiC-Next-Studio/`) without a custom
application icon. See
[docs/studio.en.md](docs/studio.en.md#12-packaging-and-distribution) for the caveats.

## Development and tests

```bash
pip install MaxTiC-Next && pip install -e ".[dev]"
pytest tests/ -q                 # GUI cases switch to the Qt offscreen platform (QT_QPA_PLATFORM=offscreen)
ruff check src tests packaging
ruff format --check src tests packaging
mypy
```

CI runs the test matrix on Ubuntu 22.04 / latest across Python 3.9–3.13, runs the
lint-and-types job, and smoke-checks the macOS `.app` freeze on `macos-latest`.
See [CONTRIBUTING.md](CONTRIBUTING.md) for development conventions and the release process.

## Repository layout

```
src/maxtic_studio/
├── main.py            entry point: QApplication + theme assembly
├── main_window.py     toolbar / split layout / menus / run control / preferences
├── metrics.py         control sizes and font tokens (single source of truth)
├── theme.py           light/dark design tokens → QPalette + QSS
├── appicon.py         locates and renders the SVG icon master
├── i18n.py            zh/en tables and the _() lookup
├── params.py          parameter collection, validation, JSON round-trip, CLI builder
├── run_engine.py      QThread run engine (log stream / stages / cancellation)
├── cancellation.py    StopToken / per-task stdout guard
├── node_scores.py     per-node objective deltas (Qt-free)
├── results_view.py    ranking table model
├── widgets/           input / advanced / results / log panels
└── assets/            maxtic-studio.svg — the single icon master
packaging/             PyInstaller spec, macOS build script, SVG→.icns/.png icon generator
examples/              demo data (bundled into the .app)
docs/                  user guide (zh / en) and documentation index
tests/                 GUI smoke, no-overlap layout, adapter visibility matrix, icon/doc checks
.github/               CI/release workflows, security policy, CODEOWNERS
CHANGELOG.md           version history (Keep a Changelog)
CONTRIBUTING.md        development setup, checks, documentation conventions, release process
CODE_OF_CONDUCT.md     Contributor Covenant 2.1
CITATION.cff           machine-readable citation metadata
```

## Documentation

| Document | Contents |
|---|---|
| [docs/studio.en.md](docs/studio.en.md) · [docs/studio.md](docs/studio.md) | User guide: platform support, interface, parameters, run control, packaging |
| [docs/README.md](docs/README.md) | Documentation map and editorial conventions |
| [CHANGELOG.md](CHANGELOG.md) | Version history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup, quality gates, release process |
| [.github/SECURITY.md](.github/SECURITY.md) | Supported versions, private vulnerability reporting, scope |
| [CITATION.cff](CITATION.cff) | How to cite Studio, the core algorithm and the original MaxTiC paper |
| [Core manual](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/README.md) | Full bilingual manual of the algorithm package `MaxTiC-Next` |

## Citation

If you use MaxTiC-Next Studio, please cite the desktop front-end, the core algorithm
`MaxTiC-Next`, and the original MaxTiC paper. Machine-readable metadata is in
[CITATION.cff](CITATION.cff).

- Studio DOI: [10.5281/zenodo.23053056](https://doi.org/10.5281/zenodo.23053056)
- Core algorithm DOI: [10.5281/zenodo.23053050](https://doi.org/10.5281/zenodo.23053050)
- Original MaxTiC: Tannier, E. *MaxTiC: Fast ranking of a phylogenetic tree by Maximum Time
  Consistency with lateral gene transfers.* [doi:10.1101/127548](https://doi.org/10.1101/127548)

## License

CeCILL 2.1, same as the core repository — see [LICENSE](LICENSE). Charts depend on
matplotlib (PSF family), the GUI on PySide6 (LGPL).