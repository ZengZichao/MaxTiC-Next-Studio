"""跨平台支持守卫：字体回退、三平台 CI 测试与三平台发布产物。

这些断言不启动 GUI，只盯住静态配置，防止后续改动把某个平台悄悄移除。
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mono_font_stack_covers_macos_windows_and_linux():
    from maxtic_studio.metrics import MONO_FAMILIES

    for family in (
        "Menlo",  # macOS
        "Consolas",  # Windows
        "DejaVu Sans Mono",  # Linux
        "Liberation Mono",  # Linux
        "Noto Sans Mono",  # Linux
    ):
        assert family in MONO_FAMILIES, f"等宽字体回退缺少 {family}"


def test_ci_runs_tests_and_bundle_smoke_on_all_three_platforms():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for runner in ("ubuntu-22.04", "ubuntu-latest", "windows-latest", "macos-latest"):
        assert runner in ci, f"CI 矩阵缺少 {runner}"
    assert "QT_QPA_PLATFORM: offscreen" in ci
    assert "packaging/build_studio_bundle.py" in ci
    assert "packaging/check_bundle.py" in ci


def test_release_publishes_archives_for_all_three_platforms():
    rel = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "CITATION.cff" in rel
    assert "packaging/build_studio_bundle.py" in rel
    assert "packaging/check_bundle.py" in rel
    assert "-macos.zip" in rel
    assert "-linux-" in rel
    assert "-windows-" in rel
    assert "notarize_macos.sh" in rel
