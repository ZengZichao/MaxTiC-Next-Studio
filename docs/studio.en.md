# MaxTiC-Next Studio — Native Desktop Application User Guide

> 🌐 Chinese version: [studio.md](studio.md) · Project home: [README.md](../README.md) · Documentation index: [README.md](README.md)
>
> Applies to: MaxTiC-Next Studio **0.2.1** (core dependency `MaxTiC-Next>=0.2.0`; release builds pin `v0.3.1`)

MaxTiC-Next Studio is the **native graphical desktop application** for MaxTiC
(PySide6 / Qt 6). It calls the same core algorithm (`maxtic_next.api.rank`) as the
`maxtic-next` command line, in-process. It is maintained as a **separate repository and
separate release artefact**: this repo depends on the installed `MaxTiC-Next` package and
contains no algorithm code, while the core repo contains no GUI code.

## Contents

1. [Platform support](#1-platform-support)
2. [Installation](#2-installation)
3. [Launching](#3-launching)
4. [Interface layout](#4-interface-layout)
5. [Quick start](#5-quick-start)
6. [Parameter reference](#6-parameter-reference)
7. [Cancelling a run](#7-cancelling-a-run)
8. [Configuration management](#8-configuration-management)
9. [Language switching](#9-language-switching)
10. [Light and dark theme](#10-light-and-dark-theme)
11. [Keyboard shortcuts](#11-keyboard-shortcuts)
12. [Packaging and distribution](#12-packaging-and-distribution)
13. [Application icon](#13-application-icon)
14. [Technical architecture](#14-technical-architecture)
15. [Related documentation](#15-related-documentation)

## 1. Platform support

| Platform | From source (`pip`) | Prebuilt bundle | Automated checks |
|---|---|---|---|
| macOS | ✅ supported | ✅ `MaxTiC-Next-Studio-<version>-macos.zip` from GitHub Releases (un-notarized `.app`) | `.app` freeze smoke check on `macos-latest` |
| Linux | ✅ supported | — (build it yourself with PyInstaller) | ✅ Ubuntu 22.04 / latest, Python 3.9–3.13, full GUI test suite |
| Windows | ⚠️ expected to work from source (pure Python + Qt, no platform branches in `src/`) | — | not covered by CI |

- The runtime is platform-neutral: pure Python + PySide6 (Qt 6) + matplotlib; paths, settings,
  file dialogs, drag-and-drop and report opening all go through `os.path` / Qt APIs, and
  `src/` contains no `sys.platform` / `os.name` branches.
- As of v0.2.1, **official binary releases cover macOS only**; the one-shot build script and
  the release workflow are macOS-specific.
- Running from source on Linux / Windows is a supported path, but there are no official
  bundles; see [section 12](#12-packaging-and-distribution) for caveats on manual PyInstaller
  builds.

## 2. Installation

Studio depends on the separate repository [`MaxTiC-Next`](https://github.com/ZengZichao/MaxTiC-Next): install the core first, then Studio:

```bash
# 1) core algorithm (CLI + Python API); published on PyPI
pip install MaxTiC-Next

# 2) Studio desktop app (pulls in PySide6 / matplotlib)
pip install "git+https://github.com/ZengZichao/MaxTiC-Next-Studio.git"
```

Step 1 can be omitted: `pyproject.toml` declares `MaxTiC-Next>=0.2.0`, which pip resolves from
PyPI automatically. Studio itself is not on PyPI yet and is installed from the repository URL.
Working from a local clone instead: `pip install -e /path/to/MaxTiC-Next` (or
`pip install MaxTiC-Next`), then `pip install -e .` at the Studio repository root.
**Python ≥ 3.9** is required (CI covers 3.9–3.13).

After installation you get one command:

- `maxtic-studio`: the GUI entry point (also `python -m maxtic_studio`)

(`maxtic-next` is provided by the core repository and is unrelated to this one.)

> **Behaviour when the GUI dependencies are missing**: the `maxtic-studio` entry point is
> registered unconditionally in `pyproject`, so rather than dumping a raw
> `ModuleNotFoundError` traceback it prints installation guidance and **exits with code 3**.
> The runtime message is in Chinese:
>
> ```
> $ maxtic-studio
> MaxTiC-Next Studio 需要 GUI 依赖 PySide6（以及 matplotlib）。
> 安装：pip install "git+https://github.com/ZengZichao/MaxTiC-Next-Studio.git"
> 命令行功能不受影响：请使用核心仓库 MaxTiC-Next 的 maxtic-next。
> $ echo $?
> 3
> ```

## 3. Launching

```bash
maxtic-studio
```

Or launch it from Python:

```python
from maxtic_studio.main import main
main()
```

## 4. Interface layout

```
┌──────────────────────────────────────────────────────────────────┐
│ Menu: File | Run | View | Settings | Help                        │
├──────────────────────────────────────────────────────────────────┤
│ [Run ▶] [Cancel ■]  Preset:[____▾] [Reset]  [English▾] [☀ Light]│
├────────────────────────────────┬─────────────────────────────────┤
│ Basic │ Advanced               │ Results: 4 metric cards         │
│  inputs (tree / constraints /  │  [Ranking table] [Bar chart]    │
│          prefix)               │                                 │
│  core parameters (7 fields)    │  [Open report]   [Run demo]     │
│  live CLI command (read-only)  │  [CSV] [PNG] [PDF]              │
├────────────────────────────────┴─────────────────────────────────┤
│ Log: [Copy] [Clear] [Save] + colourised monospace output         │
└──────────────────────────────────────────────────────────────────┘
```

The two buttons on the right of the toolbar are the **language** and **light/dark theme**
switches (see sections 9 and 10). Both columns are wrapped in scroll areas: when the window
gets short, scroll bars appear instead of overlapping controls.

## 5. Quick start

1. Launch `maxtic-studio`
2. Menu → **Run** → **Run Demo** (automatically loads
   `examples/minitree.tree` + `examples/Cyano_CUTConstraints.tsv`)
3. Click **Run ▶**
4. The log panel shows the run progress in real time
5. When the run finishes, the ranking table and bar chart appear on the right
6. Click **Open HTML Report** to view the interactive report in your browser

## 6. Parameter reference

### Inputs

| Parameter | Description |
|---|---|
| Species tree | Newick-format file (internal node labels in the bootstrap field) |
| Constraints | One or more constraint files (dual-format TSV, space- or comma-separated) |

> Both inputs **transparently support compressed data**: `.gz` / gzip streams and tar
> archives (`.tar.gz` / `.tgz` / `.tar`) can be selected directly, with no need to
> decompress them by hand first; official upstream example bundles (such as ALE's
> `examples/reconciliations.tgz`) can also be selected as a whole. Boundaries and
> verified behavior: see the core manual,
> [chapter 05 §5.7](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/en/05_io_formats.md).

### Core parameters

| Parameter | Default | Description |
|---|---|---|
| Random seed | 42 | Drives `mix` tie-breaking and local search |
| Local search duration | 0 s | 0 = disabled |
| Metropolis temperature | 0.001 | Acceptance scale of the local search; smaller is more conservative |
| Randomization type | 0 | 0/1/2 |
| Minimum transfer distance | 0 | Filters by the phylogenetic distance column |
| Constraint weight threshold | 0.0 | Filters by weight proportion |
| Number of randomized tree samples | 0 | 0 = disabled |

### Advanced parameters (collapsed tabs)

In tab order:

- **Upstream Adapters**: the five upstream tools plus auto-detection share a single page
  driven by one "Upstream Tool Adapter" combo box, and **only the parameters the selected
  tool actually consumes are shown**.

  | Selected tool | CLI equivalent | Fields shown |
  |---|---|---|
  | None | — (native TSV parsing) | a one-line note only |
  | Auto-detect | `--from auto` | 5 common + endpoint hit rate + ARTra transfer kind + constraint source |
  | ALE | `--from ale` | 5 common + constraint source (`--ale-source`) |
  | RANGER-DTLx / ecceTERA / AleRax | `--from ranger`, … | 5 common + endpoint hit rate |
  | ARTra | `--from artra` | 5 common + endpoint hit rate + transfer kind |

  The "5 common" fields are min support, min family size, cache directory, parallel mode
  and silence-adapter-diagnostics. The visibility matrix is derived from the real
  signatures of the core `convert_from_*` functions: `convert_from_ale` has no
  `min_endpoint_hit_rate` parameter, so that field is hidden for ALE, and the transfer
  kind only appears for ARTra (and for auto-detection, which may resolve to ARTra).
  With "None" selected, `--ale-*` and friends are kept out of the live CLI preview and out
  of saved configurations — nothing would read them.
- **Pruning**: prune at the root node of the target taxon
- **Run mode**: dry-run only (`--dry-run`), whether to generate the interactive HTML report,
  and overwrite existing outputs (`--force`; the output prefix defaults to the constraint
  filename and an existing output set is confirmed before the run)
- **MCMC**: reversible MH sampler (preliminary implementation; convergence diagnostics
  are not validated; samples must not be treated as posterior draws).
  **The temperature defaults to `auto`** (sentinel value `0.0`, derived from the
  per-instance energy scale, i.e. `max(total weight, 1)/100`), consistent with the CLI;
  the spin box starts from the `auto` level, displayed as
  `auto (derived from the per-instance energy scale)`; enter a positive number only when
  you need a fixed temperature (the old GUI had a lower bound of 1e-6 and a default of
  0.01, yet 0.01 is exactly the temperature at which the chain effectively freezes, so
  that GUI would only ever produce samples that "are not posterior samples"; the three
  presets quick / standard / strict now also uniformly use `auto`)
- **Checkpoint**: checkpoint/resume for long-running tasks
- **Output**: two-stage constraint output; naming style (short / legacy)

> The near-optimal solution collection capacity (CLI `--near-optimal-top-k` /
> API `top_k`) has **no** GUI control: the desktop app always uses the default value of
> 50, i.e. the robustness/sensitivity summary examines at most 50 deduplicated
> near-optimal rankings. To widen the support set, use the CLI or the Python API
> (core manual [chapter 03 §3.6b](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/en/03_cli_reference.md),
> [chapter 08 §8.1b](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/en/08_advanced_features.md)).

## 7. Cancelling a run

Both the **Cancel ■** button and **Menu → Run → Cancel** go through `_on_cancel` →
`RunEngine.cancel()` → the `StopToken` in `maxtic_studio/cancellation.py`; the token is probed
by parameter name by `cancellation_hook` and injected as
**`api.rank(stop_check=token.should_stop)`**, and is passed all the way down to
`Ranker.run` → `optimisation_locale` (the first statement of the local-search main loop
body) and `MCMCSampler.sample` (between each chain step). Therefore:

- Cancellation genuinely interrupts the computation at **iteration boundaries** and
  delivers the best ranking found **up to the cancellation point**, without raising an
  exception and without destroying the results; the log panel pushes a notice, and
  `run_metadata["cancelled"]` can be checked programmatically;
- This differs from the old behavior, in which the button merely "waited for the run to
  finish and then discarded the results";
- If the underlying layer no longer accepts that parameter, the log panel explicitly
  reports "the current kernel version does not accept a cancellation callback;
  cancellation only takes effect at stage boundaries" instead of pretending it can
  interrupt;
- The only exception: an MCMC chain cancelled before it has produced any sample raises
  an error instead of returning empty statistics (core manual
  [chapter 08 §8.9](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/en/08_advanced_features.md)).

## 8. Configuration management

- **Save configuration** (Ctrl+S): exports all current parameters to a JSON file
  (including the equivalent CLI command)
- **Open configuration** (Ctrl+O): restores parameters from a JSON file
- Configuration files can be shared with CLI users to reproduce experiments

## 9. Language switching

The **"中文 / English"** button on the right of the toolbar shows the current UI language;
click it to pick the other one. Menu **Settings → Language** and the shortcut `Ctrl+Shift+L`
do the same. The switch takes effect **immediately, with no restart**: every panel, tab,
button, placeholder, menu and chart title is redrawn, and control metrics are recomputed
automatically (English strings are longer; the layout still does not overlap).

The language preference is saved in QSettings and restored on the next launch.

## 10. Light and dark theme

The **"☀ Light / ☾ Dark"** button on the right of the toolbar shows the current theme; click
it to switch. Menu **Settings → Dark Theme** and the shortcut `Ctrl+Shift+D` are the same
toggle. Both themes share one design-token set (`LIGHT` / `DARK` in `theme.py`); QPalette,
QSS, table striping and matplotlib chart colours all derive from it, and the chart is redrawn
with the new tokens immediately.

The theme preference is saved in QSettings and restored on the next launch.

## 11. Keyboard shortcuts

| Shortcut | Function |
|---|---|
| Ctrl+R | Start a run |
| Ctrl+O | Open configuration |
| Ctrl+S | Save configuration |
| Ctrl+Shift+L | Switch between Chinese / English |
| Ctrl+Shift+D | Switch between light / dark theme |
| Ctrl+Q | Quit |

## 12. Packaging and distribution

### Prebuilt application (shipped with releases)

Each GitHub Release attaches `MaxTiC-Next-Studio-<version>-macos.zip`; unzip it to obtain
`MaxTiC-Next-Studio.app`. The `.app` freezes the Python runtime and dependencies, so it runs
by double-clicking without installing Python (it is not notarized; see the Gatekeeper notes
below for the first launch). This is currently the **only** official binary artefact.

### Building the package yourself (macOS)

The packaging configuration lives in `packaging/maxtic_studio.spec`; the one-shot script
(which clears and rebuilds `build/` and `release/`):

```bash
pip install MaxTiC-Next && pip install -e ".[dev]"   # dev extra provides PyInstaller
bash packaging/build_studio_app.sh                   # artefact: release/MaxTiC-Next-Studio.app
```

On a `v*` tag, `.github/workflows/release.yml` runs the same script and publishes the zipped
`.app` as `MaxTiC-Next-Studio-<version>-macos.zip` on the GitHub Release.

### Other platforms (Linux / Windows, not verified)

```bash
pyinstaller packaging/maxtic_studio.spec --noconfirm   # default output: dist/MaxTiC-Next-Studio/
```

- PyInstaller's `BUNDLE` target only has an effect on macOS and is a no-op elsewhere, so on
  Linux / Windows this command produces a **plain onedir directory**
  (`dist/MaxTiC-Next-Studio/`), not a `.app` or an installer.
- Non-macOS machines normally have no `iconutil`; the icon script then falls back to a
  1024 px PNG that the spec does not attach to the bundle, so Linux / Windows outputs have
  **no custom application icon** (Windows gets PyInstaller's default exe icon).
- This path is **not covered by CI** and no release artefact is produced from it; it is only
  a developer convenience for freezing the app locally.

### First launch on macOS

The first launch of an un-notarized `.app` under Gatekeeper reports "unable to verify
the developer":

- **Method 1**: right-click → Open → Open anyway
- **Method 2**: run `xattr -cr /path/to/MaxTiC-Next-Studio.app` in a terminal

## 13. Application icon

There is exactly one icon master: `src/maxtic_studio/assets/maxtic-studio.svg` — a rooted
species tree, a lateral transfer arc crossing branches, and one lit-up internal node (the
thing MTC ranks), coloured from the brand tokens in `theme.py`.

- **At runtime**: `appicon.py` locates the SVG and Qt renders it directly as the window
  icon and the macOS Dock tile; it resolves from a source checkout, an installed wheel and
  a frozen `.app` alike.
- **When packaging**: `packaging/make_app_icon.py` rasterises the same SVG into an `.icns`
  (Qt SVG rendering + macOS `iconutil`; without `iconutil` it falls back to a 1024 px PNG
  preview). The spec copies the `.icns` verbatim into `Contents/Resources` and points
  `CFBundleIconFile` at it.

Changing the icon therefore means editing the SVG only: no hand-drawn png/icns is kept in
the repository, and the two cannot drift apart.
Preview: `python packaging/make_app_icon.py --png /tmp/icon.png`.

> One trap worth recording: do **not** hand the icns to `BUNDLE(icon=...)`. PyInstaller
> re-encodes whatever you pass it and, measured here, silently drops the 512/1024 variants,
> which makes the Dock icon soft on Retina. The spec instead drops our own `iconutil` output
> verbatim into `Contents/Resources` and points `CFBundleIconFile` at it.

## 14. Technical architecture

```
MaxTiC-Next Studio (native PySide6 desktop app)
├─ UI layer: main window / forms / log / result views
├─ Metrics layer: metrics.py owns font sizes and control heights
│                (painting and layout reservation come from one source)
├─ Control layer: parameter assembly, run engine (QThread)
└─ Adapter layer: calls maxtic_next.api.rank directly (same process, not a subprocess)
```

- **No browser engine**: no dependency on Chromium / WebView / Electron
- **Algorithm reuse**: the GUI serves only as an entry point and a display layer; the
  algorithms are not reimplemented
- **Thread safety**: `api.rank` runs inside a QThread, and stdout is streamed to the
  log panel

## 15. Related documentation

- [README.md](../README.md) — project overview, platform-support matrix, installation and development entry points
- [docs/README.md](README.md) — documentation map and editorial conventions
- [CHANGELOG.md](../CHANGELOG.md) — version history
- [CONTRIBUTING.md](../CONTRIBUTING.md) — development setup, quality gates and release process
- [.github/SECURITY.md](../.github/SECURITY.md) — vulnerability reporting and scope
- [Core manual (MaxTiC-Next)](https://github.com/ZengZichao/MaxTiC-Next/blob/main/docs/manual/README.md) — parameter semantics, I/O formats and advanced features