#!/usr/bin/env bash
# 一键打包 MaxTiC-Next Studio 为 macOS .app（兼容入口；跨平台请用
# packaging/build_studio_bundle.py，本脚本只是它的 macOS 包装）。
#
# 前置（在用于打包的 Python 环境里执行一次）：
#   pip install MaxTiC-Next          # 核心算法（或 git+https://github.com/ZengZichao/MaxTiC-Next.git）
#   pip install -e ".[dev]"          # 本 Studio 包（含 PySide6 / matplotlib / PyInstaller）
#
# 用法（仓库根目录或任意位置均可）：
#   bash packaging/build_studio_app.sh
#   PYTHON=/path/to/venv/bin/python bash packaging/build_studio_app.sh
#
# 产物：release/MaxTiC-Next-Studio.app
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
"$PY" packaging/build_studio_bundle.py