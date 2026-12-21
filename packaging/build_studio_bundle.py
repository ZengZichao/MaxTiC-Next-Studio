#!/usr/bin/env python3
"""一键构建当前平台的 MaxTiC-Next Studio 桌面端产物（macOS / Linux / Windows）。

前置（在用于打包的 Python 环境里执行一次）::

    pip install MaxTiC-Next          # 核心算法（或 git+https://github.com/ZengZichao/MaxTiC-Next.git）
    pip install -e ".[dev]"          # 本 Studio 包 + PyInstaller
    # Windows 生成 .ico 需要 Pillow（matplotlib 通常已带入；缺失时 pip install pillow）

用法（仓库根目录或任意位置均可）::

    python packaging/build_studio_bundle.py
    /path/to/venv/bin/python packaging/build_studio_bundle.py

产物（统一归位到 ``release/``，先清空 ``build/`` 与 ``release/``）::

    macOS    release/MaxTiC-Next-Studio.app
    Windows  release/MaxTiC-Next-Studio/MaxTiC-Next-Studio.exe
    Linux    release/MaxTiC-Next-Studio/MaxTiC-Next-Studio
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _remove_tree(path: Path) -> None:
    """删除目录；Windows 上文件句柄/杀毒扫描可能短暂占用，重试几次。"""
    if not path.exists():
        return
    for _ in range(3):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(1)
    shutil.rmtree(path)


def main() -> int:
    _remove_tree(ROOT / "build")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            str(ROOT / "packaging" / "maxtic_studio.spec"),
            "--noconfirm",
            "--distpath",
            str(ROOT / "build" / "pyinstaller"),
            "--workpath",
            str(ROOT / "build" / "pyinstaller-work"),
        ],
        cwd=str(ROOT),
        check=True,
    )

    dist = ROOT / "build" / "pyinstaller"
    out_dir = ROOT / "release"
    _remove_tree(out_dir)
    out_dir.mkdir(parents=True)

    if sys.platform == "darwin":
        src = dist / "MaxTiC-Next-Studio.app"
        if not src.is_dir():
            raise SystemExit(f"expected .app not found: {src}")
        shutil.move(str(src), str(out_dir / src.name))
        print(f"[build] created release/{src.name}")
        print("[build] if Gatekeeper blocks first launch: xattr -cr release/MaxTiC-Next-Studio.app")
    else:
        src = dist / "MaxTiC-Next-Studio"
        if not src.is_dir():
            raise SystemExit(f"expected onedir directory not found: {src}")
        shutil.move(str(src), str(out_dir / src.name))
        exe = "MaxTiC-Next-Studio.exe" if sys.platform.startswith("win") else "MaxTiC-Next-Studio"
        print(f"[build] created release/MaxTiC-Next-Studio/{exe}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
