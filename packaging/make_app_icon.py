#!/usr/bin/env python3
"""由 SVG 母版生成应用图标（macOS .icns / Windows .ico / 预览 PNG）。

SVG 是唯一母版：``assets/maxtic-studio.svg`` 改一次，运行时图标（Qt 直接吃 SVG）
与打包图标（macOS 的 .icns、Windows 的 .ico）都从这里派生，避免"改了 SVG 忘了改
图标"的漂移。

渲染用 Qt 自己的 SVG 模块，因此不引入 rsvg / cairosvg / Inkscape 之类外部依赖
——PySide6 本来就是 Studio 的硬依赖；.ico 的多尺寸封装复用 matplotlib 已带的
Pillow，同样不新增依赖。

用法：

    python packaging/make_app_icon.py --png /tmp/icon.png          # 预览
    python packaging/make_app_icon.py --icns release/maxtic.icns   # macOS 打包用
    python packaging/make_app_icon.py --ico release/maxtic.ico     # Windows 打包用
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = os.path.join(REPO_ROOT, "src", "maxtic_studio", "assets", "maxtic-studio.svg")

# iconutil 只认这套规范命名（16/32/128/256/512 及其 @2x）；
# 写成 64 或 1024 会被它静默丢掉，Dock 在 Retina 上就会发虚。
ICNS_BASE = (16, 32, 128, 256, 512)

# Windows .ico 的标准尺寸集（16–256，含任务栏/资源管理器/高 DPI 所需档位）。
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _qt_offscreen_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    return app


def render(png_path: str, size: int = 512, svg_path: str = SVG) -> None:
    """把 SVG 按 ``size`` 渲染成 PNG（含 alpha）。"""
    from PySide6.QtGui import QIcon, QPixmap
    import PySide6.QtSvg  # 触发可用性检查：缺 QtSvg 时这里就报错，而不是静默出空图标

    del PySide6

    _qt_offscreen_app()
    icon = QIcon(svg_path)
    if icon.isNull():
        raise SystemExit(f"Qt could not load SVG icon: {svg_path} (check PySide6 QtSvg)")
    pixmap: QPixmap = icon.pixmap(size, size)
    if pixmap.isNull():
        raise SystemExit(f"SVG rendering failed: {svg_path} @ {size}px")
    if not pixmap.save(png_path):
        raise SystemExit(f"failed to write PNG: {png_path}")


def build_icns(icns_path: str, svg_path: str = SVG) -> str:
    """生成 .icns。非 macOS 或无 iconutil 时退化为一份 1024px PNG。"""
    iconutil = shutil.which("iconutil")
    if not iconutil:
        fallback = os.path.splitext(icns_path)[0] + ".png"
        render(fallback, 1024, svg_path)
        print(f"iconutil not found; falling back to PNG: {fallback}")
        return fallback

    workdir = tempfile.mkdtemp(prefix="maxtic-iconset-")
    try:
        set_dir = os.path.join(workdir, "icon.iconset")
        os.makedirs(set_dir)
        for px in ICNS_BASE:
            render(os.path.join(set_dir, f"icon_{px}x{px}.png"), px, svg_path)
            render(os.path.join(set_dir, f"icon_{px}x{px}@2x.png"), px * 2, svg_path)
        os.makedirs(os.path.dirname(os.path.abspath(icns_path)), exist_ok=True)
        subprocess.run([iconutil, "-c", "icns", set_dir, "-o", icns_path], check=True)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    return icns_path


def build_ico(ico_path: str, svg_path: str = SVG) -> str:
    """生成 Windows 多尺寸 .ico（以 256px 渲染为基底，由 Pillow 缩出小尺寸）。"""
    try:
        from PIL import Image
    except ImportError as exc:  # matplotlib 通常已带 Pillow；缺失时给出可操作提示
        raise SystemExit("generating .ico needs Pillow: pip install pillow") from exc

    os.makedirs(os.path.dirname(os.path.abspath(ico_path)), exist_ok=True)
    workdir = tempfile.mkdtemp(prefix="maxtic-ico-")
    try:
        png = os.path.join(workdir, "icon-256.png")
        render(png, max(ICO_SIZES), svg_path)
        with Image.open(png) as img:
            img.save(ico_path, format="ICO", sizes=[(px, px) for px in ICO_SIZES])
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    return ico_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", help="渲染一张预览 PNG")
    ap.add_argument("--icns", help="生成 .icns 到该路径")
    ap.add_argument("--ico", help="生成 Windows .ico 到该路径")
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--svg", default=SVG)
    a = ap.parse_args()
    if a.png:
        render(a.png, a.size, a.svg)
        print(f"created {a.png}")
    if a.icns:
        print(f"created {build_icns(a.icns, a.svg)}")
    if a.ico:
        print(f"created {build_ico(a.ico, a.svg)}")
    if not (a.png or a.icns or a.ico):
        ap.error("one of --png, --icns or --ico is required")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
