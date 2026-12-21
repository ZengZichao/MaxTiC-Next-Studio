# Changelog

All notable changes to MaxTiC-Next Studio are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). Before 1.0, a minor version may
contain behaviour changes; check the notes before upgrading.

The core algorithm package [`MaxTiC-Next`](https://github.com/ZengZichao/MaxTiC-Next) keeps
its own [changelog](https://github.com/ZengZichao/MaxTiC-Next/blob/main/CHANGELOG.md).

## [Unreleased]

### Changed

- Documentation system made consistent:
  - `README.md` / `README.zh.md` restructured into parallel sections (contents, platform
    support, install, launch, quick start, interface, language/theme, build, development,
    repository layout, documentation map, citation, license); both languages now carry the
    same badge set.
  - Install instructions updated: the core package is published on PyPI
    (`pip install MaxTiC-Next`), so the outdated "once published to PyPI" notes were removed.
  - Added an explicit platform-support matrix (macOS: source + official `.app` bundle,
    Linux: source + CI-tested, Windows: source only and not covered by CI) and corrected the
    Linux/Windows PyInstaller notes (onedir output, no custom icon, not verified in CI).
  - `docs/studio.en.md` caught up with the Chinese guide (immediate language switching,
    theme section, `Ctrl+Shift+L` / `Ctrl+Shift+D` shortcuts); both guides got a table of
    contents, the run-mode tab, the correct `maxtic_studio/cancellation.py` path and the
    correct `.icns` packaging description, and now link core-manual chapters on GitHub.
  - Added `docs/README.md` (documentation map and editorial conventions),
    `CONTRIBUTING.md`, `CHANGELOG.md` and `CODE_OF_CONDUCT.md`; updated
    `.github/SECURITY.md` (supported versions, scope) and the stale dependency comment in
    `requirements.txt`.

## [0.2.1] - 2026-12-20

Patch release fixing 22 confirmed Studio defects, reconciling the GUI with the core
interface behaviour, and hardening run shutdown. No algorithm or data format is touched:
Studio still only calls `maxtic_next.api.rank`. Validated against core `v0.3.1` (the
CI/release pin); the install-time floor stays `MaxTiC-Next>=0.2.0`.

### Added

- Pre-run overwrite confirmation covering the three ranking products and
  `-o/--constraints-out`, plus the `--force` option.
- Configuration-file validation (structure, types, ranges) with a dialog instead of a
  half-loaded UI; out-of-range values are rejected rather than clamped.
- Adapter field matrix derived from the core `convert_from_*` signatures; `ale_source` is
  exposed in auto-detect mode as `--ale-source`.
- Regression tests `tests/test_confirmed_defects.py`, `tests/test_core_contract_sync.py`
  and `tests/test_pending_items.py`.

### Changed

- `RunEngine.run` now converges any `BaseException` into a single terminal signal, so the
  window can no longer stay stuck in the running state.
- ALE cache format suffix is internal (`.pkl` → `.json`); Studio only passes a cache
  directory.
- CI pins the Python 3.9 job to `ubuntu-22.04`; core reference `CORE_REF` moved to `v0.3.1`.

### Fixed

- Closing the window no longer force-kills the worker thread (`QThread.terminate` removed):
  cooperative cancel plus a "keep waiting" dialog on timeout, avoiding a leaked stdout lock
  and truncated checkpoint/cache writes.
- Guard against re-entry of the run handler and against rebuilding the menu bar on a
  language switch (duplicated shortcuts, a second concurrent run).
- Language switches retranslate menus in place instead of leaking `QAction`s.
- PNG/PDF export is disabled when matplotlib is unavailable and warns when saving fails;
  "incremental scoring" is ticked by default, matching CLI/API defaults.
- CLI preview: `--artra-transfer-kind` is emitted in auto-detect mode and a broken
  `maxtic-next """` command is no longer produced; `--from-ale` together with `--from` is
  normalised to a single flag.
- Input validation: show the real path for a missing species tree, say "not a file" for
  directories, reject non-file drops; `.uml_rec` / `.xml` / `.tgz` added to the constraint
  filter.
- Reject `--target-clade` pointing at a leaf and `--target-clade-ancestor-map` without
  `--target-clade` before the run starts; reject `constraints_out` without an adapter.
- UI polish: preserve manual column widths, keep the log toggle in sync, keep the
  done/error/cancelled status across languages, restore the empty-state font after a
  dry run, report log-save failures, fix dark-theme selection contrast, drop the dead
  `stage_loading_tree` / `stage_ranking` copy.

## [0.2.0] - 2026-10-26

### Added

- Bilingual HTML reports: every run writes `<prefix>.html` (Chinese, by the core) and
  `<prefix>.en.html` (English, by `RunEngine`); the report button opens a language menu
  when both exist.
- Ranking table: all columns are interactive (draggable separators, the node column
  absorbs the remaining width); the merged "Δobjective (front/back)" column is split into
  two single-meaning columns with an explainer row.
- Ranking chart: per-bar value labels, a reference grid and a how-to-read hint line.
- CI and maintenance hardening: concurrency cancellation, `ci-ok` aggregate gate, a
  tag-triggered release workflow (build `.app`, check `CITATION.cff` against the tag,
  publish the GitHub Release), security policy, `CODEOWNERS`, Dependabot policy.

### Changed

- All buttons share one height and font (32 px / 13 pt); Run/Cancel no longer use the
  oversized 44 px treatment.
- "Run demo" moved from the results panel to the input panel, where the demo data lands.
- App icon tile shrinks to the macOS grid (~80.5% of the canvas).
- Dependency floor raised to `MaxTiC-Next>=0.2.0` for the new core `lang` parameter.
- `README.md` became the English-primary document with `README.zh.md` as the Chinese
  mirror (project badges added).

### Fixed

- Seven usability findings (table columns, chart annotations, button sizing, demo
  placement, icon scale), covered by `tests/test_issue_fixes.py`.

## [0.1.1] - 2026-09-30

### Changed

- Citation metadata corrected: Eric Tannier (original MaxTiC) moved from authors to
  references; the placeholder project author was dropped.
- `README.md` became the English document with `README.zh.md` holding the Chinese one.
- Badge and `CITATION.cff` identifiers use the concept DOI.

## [0.1.0] - 2026-09-29

### Added

- Initial public release: a PySide6 / Qt 6 native desktop front-end for MaxTiC-Next, with
  basic and advanced parameter panels, live CLI preview, ranking table and matplotlib bar
  chart, light/dark themes, Chinese/English UI, JSON configuration save/load, CSV / PNG /
  PDF export, cooperative cancellation, and a PyInstaller macOS `.app` build.
- Python 3.9 test coverage and a packaging spec importable below Python 3.11 (via `tomli`).

[Unreleased]: https://github.com/ZengZichao/MaxTiC-Next-Studio/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/ZengZichao/MaxTiC-Next-Studio/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/ZengZichao/MaxTiC-Next-Studio/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/ZengZichao/MaxTiC-Next-Studio/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/ZengZichao/MaxTiC-Next-Studio/releases/tag/v0.1.0