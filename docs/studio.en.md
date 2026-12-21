# MaxTiC-Next Studio — Native Desktop Application User Guide

> 🌐 Chinese version: [studio.md](studio.md) · Project home: [README.md](../README.md) · Documentation index: [README.md](README.md)
>
> Applies to: MaxTiC-Next Studio **0.2.2** (core dependency `MaxTiC-Next>=0.2.0`; release builds pin `v0.3.1`)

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
| macOS | ✅ supported | ✅ `MaxTiC-Next-Studio-<version>-macos.zip` (`.app`; ad-hoc signed, notarized only when Apple signing secrets are configured) | ✅ full GUI test suite on `macos-latest` (Python 3.12) + `.app` freeze & launch smoke |
| Linux | ✅ supported | ✅ `MaxTiC-Next-Studio-<version>-linux-<arch>.tar.gz` (onedir) | ✅ full GUI test suite on Ubuntu 22.04 / latest (Python 3.9–3.13) + bundle freeze & launch smoke |
| Windows | ✅ supported | ✅ `MaxTiC-Next-Studio-<version>-windows-<arch>.zip` (onedir, embedded multi-size `.ico`) | ✅ full GUI test suite on `windows-latest` (Python 3.12) + bundle freeze & launch smoke |

- The runtime is platform-neutral: pure Python + PySide6 (Qt 6) + matplotlib; paths, settings,
  file dialogs, drag-and-drop and report opening all go through `os.path` / Qt APIs, and
  `src/` contains no `sys.platform` / `os.name` branches. Platform-specific code lives only
  in `packaging/` (`.icns` / `.ico` icons and the notarization helper).
- Since v0.2.2, official binary releases cover **macOS, Linux and Windows**, and CI
  freeze-smoke-builds the bundle on all three platforms. None of the bundles carries a
  commercial code-signing certificate; macOS ad-hoc signing is not notarization (the release
  workflow adds Developer ID signing and notarization automatically once the repository
  Apple secrets are configured; see [section 12](#12-packaging-and-distribution)).
- Linux bundles need a standard desktop graphics stack and system CJK fonts (for example
  `fonts-noto-cjk`); Qt does not bundle fonts. See
  [section 12](#12-packaging-and-distribution) for details.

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
**Python ≥ 3.9** is required (CI covers 3.9–3.13 on Linux and 3.12 on Windows / macOS).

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

### Prebuilt applications (shipped with releases)

Each GitHub Release attaches frozen bundles for all three platforms (the Python runtime and
dependencies are embedded, so no Python installation is needed):

| Platform | Asset | After extraction | Notes |
|---|---|---|---|
| macOS | `MaxTiC-Next-Studio-<version>-macos.zip` | `MaxTiC-Next-Studio.app` | Double-click to run; see the Gatekeeper notes below if not notarized |
| Linux | `MaxTiC-Next-Studio-<version>-linux-<arch>.tar.gz` | `MaxTiC-Next-Studio/` (executable `MaxTiC-Next-Studio` inside) | Executable bit preserved; needs a desktop graphics stack |
| Windows | `MaxTiC-Next-Studio-<version>-windows-<arch>.zip` | `MaxTiC-Next-Studio/` (`MaxTiC-Next-Studio.exe` inside) | Executable embeds a multi-size `.ico`; unsigned, SmartScreen may warn |

- **Linux runtime requirements**: X11 or Wayland desktop, GL/EGL, libxkbcommon, fontconfig,
  D-Bus and the other usual desktop libraries (matching the CI packages `libgl1 libegl1
  libxkbcommon0 libdbus-1-3 libfontconfig1`). The Chinese UI needs system CJK fonts (for
  example `fonts-noto-cjk` / `noto-fonts-cjk`, `fonts-wqy-microhei`); Qt does not bundle
  fonts, so Chinese renders as boxes without one. The monospace log / CLI preview falls back
  through JetBrains Mono, Cascadia Code, Menlo, Consolas, SF Mono, DejaVu Sans Mono,
  Liberation Mono and Noto Sans Mono.
- **macOS**: built on `macos-latest`; by default the `.app` is only ad-hoc signed and not
  notarized. Once the repository secrets listed under "Signing and notarization" below are
  configured, the release workflow signs and notarizes it automatically.
- **Windows**: built on `windows-latest` (x64) without a commercial code-signing
  certificate, so the first launch may show a SmartScreen prompt ("More info → Run anyway").

### Building the bundle yourself (macOS / Linux / Windows)

The packaging configuration lives in `packaging/maxtic_studio.spec`; the cross-platform
one-shot script (which clears and rebuilds `build/` and `release/`):

```bash
pip install MaxTiC-Next && pip install -e ".[dev]"   # dev extra provides PyInstaller
python packaging/build_studio_bundle.py              # stages the artefact in release/
python packaging/check_bundle.py --launch            # layout check + frozen-app launch smoke
```

| Platform | Output under `release/` | Asset produced by the release workflow |
|---|---|---|
| macOS | `MaxTiC-Next-Studio.app` | `MaxTiC-Next-Studio-<version>-macos.zip` |
| Linux | `MaxTiC-Next-Studio/MaxTiC-Next-Studio` | `MaxTiC-Next-Studio-<version>-linux-<arch>.tar.gz` |
| Windows | `MaxTiC-Next-Studio/MaxTiC-Next-Studio.exe` | `MaxTiC-Next-Studio-<version>-windows-<arch>.zip` |

- The historical macOS wrapper `bash packaging/build_studio_app.sh` still works; it only
  delegates to `build_studio_bundle.py`.
- Generating the Windows `.ico` needs Pillow (usually pulled in by matplotlib; otherwise
  `pip install pillow`).
- On a `v*` tag, `.github/workflows/release.yml` first checks `CITATION.cff`, then runs the
  same build script plus `check_bundle.py --launch` on each of the three platforms, archives
  the artefacts as listed above and publishes them together on the GitHub Release.
- Artefacts are PyInstaller onedir directories (dependencies under `_internal/`, demo data
  and the icon master bundled inside); there are no OS installers (dmg / msi / deb /
  AppImage).

### First launch on macOS

The first launch of an un-notarized `.app` under Gatekeeper reports "unable to verify
the developer":

- **Method 1**: right-click → Open → Open anyway
- **Method 2**: run `xattr -cr /path/to/MaxTiC-Next-Studio.app` in a terminal

### Signing and notarization (optional, macOS)

`packaging/notarize_macos.sh` applies Developer ID signing (hardened runtime), submits the
bundle through `xcrun notarytool submit --wait` and staples the ticket with
`xcrun stapler staple`. The release workflow invokes it automatically only when the
following repository secrets are configured (it is skipped when `MACOS_CERTIFICATE` is
empty):

| Secret | Contents |
|---|---|
| `MACOS_CERTIFICATE` | base64-encoded Developer ID Application `.p12` certificate |
| `MACOS_CERTIFICATE_PASSWORD` | `.p12` password |
| `MACOS_KEYCHAIN_PASSWORD` | temporary CI keychain password (chosen by you) |
| `MACOS_SIGN_IDENTITY` | certificate Common Name (e.g. `Developer ID Application: Name (TEAMID)`) |
| `APPLE_ID` | Apple ID e-mail |
| `APPLE_TEAM_ID` | Apple Developer Team ID |
| `APPLE_APP_PASSWORD` | app-specific password |

Without the secrets the artefacts are still published, but remain un-notarized.

## 13. Application icon

There is exactly one icon master: `src/maxtic_studio/assets/maxtic-studio.svg` — a rooted
species tree, a lateral transfer arc crossing branches, and one lit-up internal node (the
thing MTC ranks), coloured from the brand tokens in `theme.py`.

- **At runtime**: `appicon.py` locates the SVG and Qt renders it directly as the window
  icon and the macOS Dock tile; it resolves from a source checkout, an installed wheel and
  a frozen bundle alike.
- **macOS packaging**: `packaging/make_app_icon.py` rasterises the same SVG into an `.icns`
  (Qt SVG rendering + macOS `iconutil`; without `iconutil` it falls back to a 1024 px PNG
  preview). The spec copies the `.icns` verbatim into `Contents/Resources` and points
  `CFBundleIconFile` at it.
- **Windows packaging**: the same module's `build_ico()` renders the SVG at 256 px and uses
  Pillow to pack 16/24/32/48/64/128/256 px variants into one `.ico`, which the spec embeds
  through `EXE(icon=...)`.
- **Linux**: the window icon still comes from the bundled SVG (there is no single-file
  executable icon convention).

Changing the icon therefore means editing the SVG only: no hand-drawn png/icns/ico is kept
in the repository, and they cannot drift apart.
Preview: `python packaging/make_app_icon.py --png /tmp/icon.png` (`--icns` / `--ico` export
the packaging icons).

> One trap worth recording: on macOS do **not** hand the icns to `BUNDLE(icon=...)`.
> PyInstaller re-encodes whatever you pass it and, measured here, silently drops the
> 512/1024 variants, which makes the Dock icon soft on Retina. The spec instead drops our
> own `iconutil` output verbatim into `Contents/Resources` and points `CFBundleIconFile`
> at it.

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