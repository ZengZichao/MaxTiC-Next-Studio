#!/usr/bin/env python3
"""检查 ``release/`` 下当前平台的桌面端产物是否完整（可选：真实启动冒烟）。

供 CI 与发布流水线调用::

    python packaging/check_bundle.py            # 只检查目录结构/内置资源
    python packaging/check_bundle.py --launch   # 另外以 offscreen 模式启动冻结产物数秒

断言与 ``packaging/maxtic_studio.spec`` 的打包内容一一对应：入口可执行文件、
内部数据（``examples`` 与 ``assets/maxtic-studio.svg``）、平台图标（macOS .icns /
Windows .ico）。``--launch`` 用来抓 hidden import 或 Qt 平台插件缺失这类只在
运行时才暴露的问题。
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"


def _fail(msg: str) -> None:
    raise SystemExit(f"[check_bundle] {msg}")


def _check_macos() -> Path:
    app = RELEASE / "MaxTiC-Next-Studio.app"
    exe = app / "Contents" / "MacOS" / "MaxTiC-Next-Studio"
    if not exe.is_file():
        _fail(f"missing macOS executable: {exe}")
    resources = app / "Contents" / "Resources"
    for rel in ("examples/minitree.tree", "assets/maxtic-studio.svg", "maxtic-studio.icns"):
        if not (resources / rel).is_file():
            _fail(f"missing bundled resource: {resources / rel}")
    return exe


def _check_onedir() -> Path:
    bundle = RELEASE / "MaxTiC-Next-Studio"
    if not bundle.is_dir():
        _fail(f"missing bundle directory: {bundle}")
    is_win = sys.platform.startswith("win")
    exe = bundle / ("MaxTiC-Next-Studio.exe" if is_win else "MaxTiC-Next-Studio")
    if not exe.is_file():
        _fail(f"missing executable: {exe}")

    svg_ok = any(
        p.is_file() and p.parent.name == "assets" for p in bundle.rglob("maxtic-studio.svg")
    )
    if not svg_ok:
        _fail("bundled assets/maxtic-studio.svg not found in the bundle")
    demo_ok = any(
        p.is_file() and p.parent.name == "examples" for p in bundle.rglob("minitree.tree")
    )
    if not demo_ok:
        _fail("bundled examples/minitree.tree not found in the bundle")

    if is_win:
        ico = ROOT / "build" / "maxtic-studio.ico"
        if not ico.is_file() or ico.read_bytes()[:4] != b"\x00\x00\x01\x00":
            _fail(f"Windows build did not produce a valid .ico: {ico}")
    return exe


def _launch_smoke(exe: Path, seconds: float) -> None:
    """启动冻结产物并让它存活 ``seconds`` 秒：提前退出视为失败。"""
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    # 避免污染运行器/开发者的真实偏好目录（Linux 走 XDG_CONFIG_HOME）
    tmp = tempfile.mkdtemp(prefix="maxtic-bundle-smoke-")
    env.setdefault("XDG_CONFIG_HOME", tmp)
    proc = subprocess.Popen(
        [str(exe)],
        cwd=str(exe.parent),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        rc = proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        print(f"[check_bundle] frozen app stayed alive for {seconds:.0f}s (offscreen); smoke OK")
        return
    out = (proc.stdout.read() if proc.stdout else "") or ""
    _fail(f"frozen app exited early within {seconds:.0f}s (returncode={rc}):\n{out[-2000:]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--launch", action="store_true", help="启动冻结产物做存活冒烟")
    ap.add_argument("--launch-seconds", type=float, default=6.0)
    args = ap.parse_args()

    if not RELEASE.is_dir():
        _fail(f"missing release/ directory: {RELEASE} (run packaging/build_studio_bundle.py first)")

    exe = _check_macos() if sys.platform == "darwin" else _check_onedir()
    print(f"[check_bundle] layout check passed: {exe}")
    if args.launch:
        _launch_smoke(exe, args.launch_seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
