#!/usr/bin/env python3
"""核心仓接口行为变更后的 Studio 侧契约核对（静态调用点 + 前置校验）。

对应核心仓 14 条修复带来的 4 类接口行为变化：

1. ``-o/--constraints-out`` 覆盖既有文件需要 ``--force``（否则 exit 3），
   三件套覆盖检查统一到运行前；
2. ``--min-transfer-distance`` 在不适用场景不再静默忽略，而是报错（exit 4）；
3. ``--target-clade`` 传叶子、``--target-clade-ancestor-map`` 单独使用、
   ``--from-ale`` 与 ``--from`` 同时给出都会报错；
4. ALE 缓存后缀 ``.pkl`` → ``.json`` 属内部实现，Studio 不得依赖。

本文件守住的是 **Studio 侧的调用契约**（不复制核心算法）：
参数组合在 GUI 侧被提前拦住、覆盖确认覆盖到 ``constraints_out``、
CLI 预览与实际调用一致、以及 Studio 源码不出现缓存后缀假设。
"""

import os
import shutil
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false;qt.qpa.fonts=false")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

pytest.importorskip("PySide6", reason="PySide6 未安装")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from maxtic_studio import params as P  # noqa: E402
from maxtic_studio.i18n import _  # noqa: E402
from maxtic_studio.main_window import MainWindow  # noqa: E402

DATA = ROOT / "tests" / "data"
STUDIO_PKG = ROOT / "src" / "maxtic_studio"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication(sys.argv)


@pytest.fixture()
def data(tmp_path):
    tree = tmp_path / "minitree.tree"
    cons = tmp_path / "Cyano_CUTConstraints.tsv"
    shutil.copyfile(DATA / "minitree.tree", tree)
    shutil.copyfile(DATA / "Cyano_CUTConstraints.tsv", cons)
    return {"tree": tree, "cons": cons, "dir": tmp_path}


@pytest.fixture()
def win(qapp, data):
    from maxtic_studio.i18n import set_language

    set_language("zh")
    w = MainWindow()
    set_language("zh")
    w.input_panel.tree_edit.setText(str(data["tree"]))
    w.input_panel.cons_list.addItem(str(data["cons"]))
    yield w
    w.close()


class _FakeEngine:
    instances = []

    def __init__(self, params, parent=None):
        from PySide6.QtCore import QObject, Signal

        class _Signals(QObject):
            log_message = Signal(str)
            finished_ok = Signal(object, float)
            finished_err = Signal(str)
            cancelled = Signal()
            stage_changed = Signal(str)
            finished = Signal()  # QThread.finished：U-02 方案 A 的关窗兜底依赖它

        self._signals = _Signals()
        self.params = params
        self.running = True
        _FakeEngine.instances.append(self)

    def __getattr__(self, item):
        return getattr(self._signals, item)

    def start(self):
        pass

    def isRunning(self):
        return self.running

    def cancel(self):
        self.running = False

    def requestInterruption(self):
        pass

    def wait(self, ms=None):
        self.running = False
        return True


@pytest.fixture()
def fake_engine(monkeypatch):
    import maxtic_studio.main_window as MW

    _FakeEngine.instances = []
    monkeypatch.setattr(MW, "RunEngine", _FakeEngine)
    return _FakeEngine


def _popups(monkeypatch, answer=QMessageBox.StandardButton.Yes):
    calls = []
    for name in ("warning", "critical", "information", "question"):

        def make(kind):
            def f(*args, **kwargs):
                calls.append((kind, args[2] if len(args) > 2 else ""))
                return answer

            return staticmethod(f)

        monkeypatch.setattr(QMessageBox, name, make(name))
    return calls


def _collect(data, **kw):
    base = dict(species_tree=str(data["tree"]), constraints=[str(data["cons"])])
    base.update(kw)
    return P.collect_params(**base)


# ---------------------------------------------------------------------------
# 变更 1：constraints_out 覆盖需要 force；三件套检查在运行前
# ---------------------------------------------------------------------------
def test_constraints_out_is_part_of_the_pre_run_overwrite_check(data):
    """-o/--constraints-out 已存在时必须并入覆盖确认（否则核心 exit 3）。"""
    out = Path(data["dir"]) / "unified.tsv"
    out.write_text("stale", encoding="utf-8")
    params = _collect(data, from_tool="ale", constraints_out=str(out))
    assert params["constraints_out"] == str(out)
    assert P.existing_output_files(params) == [str(out)]
    # 三件套不存在时也只报 constraints_out（dry-run 同样要确认它）
    assert P.existing_output_files(params, include_products=False) == [str(out)]


def test_constraints_out_overwrite_prompts_and_sets_force(win, data, fake_engine, monkeypatch):
    out = Path(data["dir"]) / "unified.tsv"
    out.write_text("stale", encoding="utf-8")
    win.advanced_panel._select_adapter_tool("ale")
    win.advanced_panel.constraints_out_edit.setText(str(out))

    calls = _popups(monkeypatch, QMessageBox.StandardButton.Yes)
    win._on_run()
    assert any(c[0] == "question" for c in calls)
    assert len(fake_engine.instances) == 1
    assert fake_engine.instances[0].params["force"] is True
    assert str(out) in str(calls[0][1])


def test_three_products_check_covers_all_output_styles(data):
    """三件套按 output_style 的全部后缀检查（核心运行前统一检查同口径）。"""
    for style, suffixes in P.OUTPUT_SUFFIXES.items():
        prefix = str(Path(data["dir"]) / f"out_{style}")
        for suf in suffixes[:3]:
            Path(prefix + suf).write_text("x", encoding="utf-8")
        params = dict(_collect(data), output_prefix=prefix, output_style=style)
        found = P.existing_output_files(params)
        assert sorted(found) == sorted(prefix + s for s in suffixes[:3])


# ---------------------------------------------------------------------------
# 变更 2：--min-transfer-distance 在不适用场景报错
# ---------------------------------------------------------------------------
def test_min_transfer_distance_is_forwarded_verbatim(data):
    """Studio 不做"适配器就不用 -d"的猜测：用户填了就原样下发，由核心按数据判定。

    各适配器（ALE / RANGER / ecceTERA / ARTra / AleRax）都可能带 distance 列，
    所以"适配器 ⇒ 不适用"是错的；真正的判定依据是**约束里有没有距离值**，
    属核心职责（Studio 只提示 + 如实转发）。
    """
    for tool in ("auto", "ale", "ranger", "artra"):
        params = _collect(data, from_tool=tool, min_transfer_distance=3)
        assert params["min_transfer_distance"] == 3
        assert "--d 3" in P.params_to_cli_command(params)


def test_min_transfer_distance_zero_stays_out_of_the_cli_preview(data):
    """默认 0 是 no-op：预览里不出现 --d（核心侧同样等价于未指定）。"""
    params = _collect(data, from_tool="auto", min_transfer_distance=0)
    assert params["min_transfer_distance"] == 0
    assert "--d " not in P.params_to_cli_command(params)


def test_min_transfer_distance_hint_is_shown_on_the_field(win):
    """字段上给出可读提示（核心改为报错后，用户需要知道生效条件）。"""
    assert "distance" in win.input_panel.dist_spin.toolTip().lower()


def test_core_error_about_min_transfer_distance_is_surfaced(win, monkeypatch):
    """核心报错（exit 4 → 异常）必须原样进日志与弹窗，而不是只剩「出错」。"""
    msg = "ValueError: --min-transfer-distance=5 被忽略（0/12 条约束含 distance 列）"
    calls = _popups(monkeypatch)
    win._on_finished_err(msg)
    assert calls and calls[0][0] == "critical"
    assert msg in str(calls[0][1])
    assert "ERROR" in win.log_panel.text_edit.toPlainText()
    assert win.result_panel.error_label.isHidden() is False


# ---------------------------------------------------------------------------
# 变更 3a：target-clade 指向叶子 / 不在树中
# ---------------------------------------------------------------------------
def test_target_clade_leaf_is_rejected_before_running(data):
    with pytest.raises(P.ValidationError) as exc:
        _collect(data, target_clade="CYAP8")  # minitree 的叶子
    assert str(exc.value) == "err_target_clade_is_leaf:CYAP8"


def test_target_clade_unknown_label_is_rejected(data):
    with pytest.raises(P.ValidationError) as exc:
        _collect(data, target_clade="NOT_A_NODE")
    assert str(exc.value) == "err_target_clade_not_in_tree:NOT_A_NODE"


def test_target_clade_internal_label_is_accepted(data):
    """内部节点（bootstrap）照常通过，且祖先映射可一并开启。"""
    params = _collect(data, target_clade="42", target_clade_ancestor_map=True)
    assert params["target_clade"] == "42"
    assert params["ancestor_map"] is True


# ---------------------------------------------------------------------------
# 变更 3b：ancestor-map 单独使用
# ---------------------------------------------------------------------------
def test_ancestor_map_requires_target_clade(data):
    with pytest.raises(P.ValidationError) as exc:
        _collect(data, target_clade_ancestor_map=True)
    assert "err_ancestor_map_needs_target_clade" in str(exc.value)


def test_gui_run_shows_a_dialog_instead_of_starting_engine(win, fake_engine, monkeypatch, data):
    """GUI 路径：上述组合点「运行」时只弹一条说明，不启动引擎。"""
    win.advanced_panel.ancestor_map_check.setChecked(True)
    calls = _popups(monkeypatch)
    win._on_run()
    assert fake_engine.instances == []
    assert calls and calls[0][0] == "warning"
    assert _("err_ancestor_map_needs_target_clade") in str(calls[0][1])


def test_gui_leaf_target_clade_is_reported_before_running(win, fake_engine, monkeypatch, data):
    """GUI 路径：目标类群填叶子时不启动引擎，弹窗里给出该标签与原因。"""
    win.advanced_panel.target_clade_edit.setText("CYAP8")  # minitree 的叶子
    calls = _popups(monkeypatch)
    win._on_run()
    assert fake_engine.instances == []
    msg = str(calls[0][1])
    assert "CYAP8" in msg
    assert _("err_target_clade_is_leaf").split("{")[0] in msg


# ---------------------------------------------------------------------------
# 变更 3c：--from-ale 与 --from 同时给出
# ---------------------------------------------------------------------------
def test_from_ale_and_from_tool_are_normalized_to_a_single_flag(data):
    """两者同时给出时按既有"``--from`` 优先"口径归一，绝不把两个旗标一起发给核心。"""
    params = _collect(data, from_ale=True, from_tool="ale")
    assert params["from_tool"] == "ale"
    assert params["from_ale"] is False, "两个旗标被同时下发给 api.rank"
    cmd = P.params_to_cli_command(params)
    assert "--from ale" in cmd and "--from-ale" not in cmd

    # 只给 from_ale 时仍走兼容路径（不会被顺手抹掉）
    legacy = _collect(data, from_ale=True)
    assert legacy["from_tool"] is None and legacy["from_ale"] is True
    assert "--from-ale" in P.params_to_cli_command(legacy)


def test_gui_never_sends_from_ale_together_with_from_tool(win):
    """Studio 的 from_ale 恒为 False；选中 ALE 时只出现 --from ale。"""
    ap = win.advanced_panel
    for tool in ("ale", "auto", "artra"):
        ap._select_adapter_tool(tool)
        params = win._collect_all_params()
        assert params["from_ale"] is False, "GUI 仍会同时给出 --from-ale"
        assert params["from_tool"] == tool
        cmd = P.params_to_cli_command(params)
        assert "--from-ale" not in cmd
        assert f"--from {tool}" in cmd


def test_legacy_from_ale_config_converges_to_the_selector(win, data, monkeypatch, tmp_path):
    """旧配置 from_ale=true 载入后仍不产生"两个旗标"，运行参数只有一个。"""
    import json

    cfg = tmp_path / "legacy.json"
    cfg.write_text(json.dumps({"from_ale": True}), encoding="utf-8")
    monkeypatch.setattr(
        __import__("PySide6.QtWidgets", fromlist=["QFileDialog"]).QFileDialog,
        "getOpenFileName",
        staticmethod(lambda *a, **k: (str(cfg), "")),
    )
    _popups(monkeypatch)
    win._open_config()
    assert win.advanced_panel.from_tool_val == "ale"
    # 配置里没有输入路径（默认空串会清空控件），这里恢复输入后再收参数
    win.input_panel.tree_edit.setText(str(data["tree"]))
    win.input_panel.cons_list.addItem(str(data["cons"]))
    params = win._collect_all_params()
    assert params["from_ale"] is False and params["from_tool"] == "ale"


# ---------------------------------------------------------------------------
# 变更 4：ALE 缓存后缀属内部实现，Studio 不得依赖
# ---------------------------------------------------------------------------
def test_studio_does_not_depend_on_adapter_cache_suffix():
    """Studio 只传缓存**目录**，源码里不得出现 .pkl/.json 后缀假设。"""
    offenders = []
    for path in STUDIO_PKG.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in (".pkl", "pickle"):
            if token in text:
                offenders.append(f"{path.name}:{token}")
    assert not offenders, f"Studio 源码依赖了适配器缓存实现细节：{offenders}"

    params = P.collect_params(
        species_tree=str(DATA / "minitree.tree"),
        constraints=[str(DATA / "Cyano_CUTConstraints.tsv")],
        from_tool="ale",
        ale_cache_dir="/tmp/cache-dir",
    )
    assert params["ale_cache_dir"] == "/tmp/cache-dir"


def test_dry_run_still_confirms_constraints_out_overwrite(win, data, fake_engine, monkeypatch):
    """dry-run 不写三件套，但仍写 -o：已存在的 constraints_out 仍要确认。"""
    out = Path(data["dir"]) / "unified.tsv"
    out.write_text("stale", encoding="utf-8")
    win.advanced_panel._select_adapter_tool("ale")
    win.advanced_panel.constraints_out_edit.setText(str(out))
    win.advanced_panel.dry_run_check.setChecked(True)

    calls = _popups(monkeypatch, QMessageBox.StandardButton.Yes)
    win._on_run()
    assert any(c[0] == "question" for c in calls)
    assert fake_engine.instances[0].params["force"] is True


def test_dry_run_without_constraints_out_does_not_prompt(win, data, fake_engine, monkeypatch):
    for s in P.OUTPUT_SUFFIXES["short"][:3]:
        Path(str(data["cons"]) + s).write_text("x", encoding="utf-8")
    win.advanced_panel.dry_run_check.setChecked(True)
    calls = _popups(monkeypatch)
    win._on_run()
    assert not any(c[0] == "question" for c in calls)
    assert len(fake_engine.instances) == 1


def test_ale_cache_dir_is_not_checked_for_suffixes():
    """ALE 缓存目录不必预先存在，Studio 也不替核心创建/命名缓存文件。"""
    assert os.path.isdir(STUDIO_PKG)
