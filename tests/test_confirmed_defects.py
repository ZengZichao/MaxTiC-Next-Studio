#!/usr/bin/env python3
"""22 个已确认缺陷（S-01 … S-22）的回归测试。

每条缺陷都先在修复前实际复现过，这里把「复现条件」固化成断言，防止回退：

* 高危：S-01 覆盖既有产物（--force）、S-02 运行期切语言并发两个引擎；
* 中危：S-03 畸形配置兜底、S-04 图表导出、S-05 incremental 默认、
  S-06 自动检测的 ARTra 类别、S-07 菜单重建泄漏 QAction；
* 低危：S-08 路径文案、S-09 日志勾选态、S-10 状态标签、S-11 手动列宽、
  S-12 日志保存、S-13 空状态字体、S-14 约束文件过滤器、S-15 目录输入提示、
  S-16 配置文件里的无消费方参数、S-17 半成品 CLI 命令、S-18 非文件拖拽、
  S-19 越界配置钳制、S-20 深色选中文字对比度、S-21 两阶段输出前置校验、
  S-22 死文案。

所有 GUI 用例跑在 Qt offscreen 平台上；示例数据先复制到 ``tmp_path``，
以免把产物写进仓库的 ``examples/``（旧实现默认前缀取约束文件名）。
"""

import json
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

from PySide6.QtCore import QEvent, QMimeData, QObject, QPointF, QUrl, Qt, Signal  # noqa: E402
from PySide6.QtGui import QDropEvent  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFileDialog,
    QMessageBox,
)

from maxtic_studio import params as P  # noqa: E402
from maxtic_studio import theme  # noqa: E402
from maxtic_studio.i18n import _, get_language, set_language  # noqa: E402
from maxtic_studio.main_window import MainWindow  # noqa: E402

DATA = ROOT / "tests" / "data"
TREE_SRC = DATA / "minitree.tree"
CONS_SRC = DATA / "Cyano_CUTConstraints.tsv"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication(sys.argv)


@pytest.fixture()
def data(tmp_path):
    """把示例数据复制到临时目录（产物默认写在约束文件旁边）。"""
    tree = tmp_path / "minitree.tree"
    cons = tmp_path / "Cyano_CUTConstraints.tsv"
    shutil.copyfile(TREE_SRC, tree)
    shutil.copyfile(CONS_SRC, cons)
    return {"tree": tree, "cons": cons, "dir": tmp_path}


@pytest.fixture()
def win(qapp, data):
    set_language("zh")
    w = MainWindow()
    set_language("zh")  # QSettings 里可能存着上次的语言
    w.input_panel.tree_edit.setText(str(data["tree"]))
    w.input_panel.cons_list.addItem(str(data["cons"]))
    yield w
    w.close()
    set_language("zh")


class _FakeEngine(QObject):
    """替身引擎：只记录被启动的参数，不真的跑 api.rank。"""

    log_message = Signal(str)
    finished_ok = Signal(object, float)
    finished_err = Signal(str)
    cancelled = Signal()
    stage_changed = Signal(str)
    finished = Signal()  # QThread.finished：U-02 方案 A 的关窗兜底依赖它

    instances = []

    def __init__(self, params, parent=None):
        super().__init__(parent)
        self.params = params
        self.running = True
        self.cancelled_called = False
        _FakeEngine.instances.append(self)

    def start(self):
        pass

    def isRunning(self):
        return self.running

    def cancel(self):
        self.cancelled_called = True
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


def _patch_file_dialog(monkeypatch, method, value):
    monkeypatch.setattr(QFileDialog, method, staticmethod(lambda *a, **k: value))


def _record_popups(monkeypatch, answer=QMessageBox.StandardButton.Yes):
    """把所有 QMessageBox 静态入口替换成记录器（默认回答 Yes）。"""
    calls = []
    for name in ("warning", "critical", "information", "question"):

        def make(kind):
            def f(*args, **kwargs):
                calls.append(
                    (kind, args[1] if len(args) > 1 else "", args[2] if len(args) > 2 else "")
                )
                return answer

            return staticmethod(f)

        monkeypatch.setattr(QMessageBox, name, make(name))
    return calls


# =========================================================================
# 高危
# =========================================================================
def test_s01_existing_outputs_are_detected_and_force_is_exposed(win, data):
    """S-01：产物已存在时要能被发现，并且有 --force 这个出口。

    产物前缀默认取**第一个约束文件路径**，核心的覆盖守卫是 --force 语义：
    跨进程（重启 Studio / 先跑过 CLI）的第二次运行只会拿到 FileExistsError。
    """
    params = win._collect_all_params()
    assert P.resolved_output_prefix(params) == str(data["cons"])
    assert P.existing_output_files(params) == []

    # GUI 里必须有该开关（修复前完全不存在）
    assert hasattr(win.advanced_panel, "force_check")
    assert win.advanced_panel.force_val is False  # 默认与 CLI 一致：不覆盖

    for suffix in ("short",):
        for s in P.OUTPUT_SUFFIXES[suffix][:3]:
            Path(str(data["cons"]) + s).write_text("x", encoding="utf-8")
    found = P.existing_output_files(params)
    assert len(found) == 3

    cmd = P.params_to_cli_command(params)
    assert "--force" not in cmd
    assert "--force" in P.params_to_cli_command(dict(params, force=True))


def test_s01_second_run_asks_to_overwrite_then_passes_force(win, data, fake_engine, monkeypatch):
    """S-01：第二次运行弹出覆盖确认，确认后本次运行带 force=True。"""
    for s in P.OUTPUT_SUFFIXES["short"][:3]:
        Path(str(data["cons"]) + s).write_text("x", encoding="utf-8")

    calls = _record_popups(monkeypatch, QMessageBox.StandardButton.Yes)
    win._on_run()
    assert len(fake_engine.instances) == 1, "覆盖确认后应启动一个引擎"
    assert fake_engine.instances[0].params["force"] is True
    assert any(c[0] == "question" for c in calls)
    # 控件同步：CLI 预览与本次实际参数一致
    assert win.advanced_panel.force_val is True


def test_s01_overwrite_can_be_declined(win, data, fake_engine, monkeypatch):
    """S-01：拒绝覆盖时不启动引擎（等价 CLI 不加 --force）。"""
    for s in P.OUTPUT_SUFFIXES["short"][:3]:
        Path(str(data["cons"]) + s).write_text("x", encoding="utf-8")
    _record_popups(monkeypatch, QMessageBox.StandardButton.No)
    win._on_run()
    assert fake_engine.instances == []


def test_s01_overwrite_prompt_skipped_for_dry_run(win, data, fake_engine, monkeypatch):
    """S-01：dry-run 不写三件套产物，不应弹覆盖确认。"""
    for s in P.OUTPUT_SUFFIXES["short"][:3]:
        Path(str(data["cons"]) + s).write_text("x", encoding="utf-8")
    win.advanced_panel.dry_run_check.setChecked(True)
    calls = _record_popups(monkeypatch)
    win._on_run()
    assert len(fake_engine.instances) == 1
    assert not any(c[0] == "question" for c in calls)


def test_s01_force_really_unblocks_the_core_guard(win, data):
    """S-01：force 参数确实能越过核心的 FileExistsError（而不是只加个控件）。"""
    from maxtic_next import api

    params = win._collect_all_params()
    params.update(html_report=False, print_summary=False)
    prefix = str(data["cons"])
    for s in P.OUTPUT_SUFFIXES["short"][:3]:
        Path(prefix + s).write_text("stale", encoding="utf-8")

    with pytest.raises(FileExistsError):
        api.rank(**params)
    api.rank(**dict(params, force=True))  # 不抛即通过


def test_s02_run_is_not_reentrant_and_language_switch_keeps_it_locked(
    win, fake_engine, monkeypatch
):
    """S-02：运行中切语言后「开始」必须仍然不可用，且不允许并发引擎。"""
    _record_popups(monkeypatch)
    win._on_run()
    assert len(fake_engine.instances) == 1

    win._switch_language("en")
    assert win.action_start.isEnabled() is False, "切语言后菜单「开始」被重新启用"
    assert win.btn_run.isEnabled() is False

    win._on_run()  # 菜单/快捷键路径
    win.btn_run.click()  # 工具条路径（即使被强制触发）
    assert len(fake_engine.instances) == 1, "运行中又启动了第二个 RunEngine"
    assert win._engine is fake_engine.instances[0]

    # 取消只作用于唯一的那个引擎
    win._on_cancel()
    assert fake_engine.instances[0].cancelled_called is True


def test_s02_state_restored_after_finish(win, fake_engine, monkeypatch):
    """S-02：运行结束（或取消）后入口恢复可用。"""
    _record_popups(monkeypatch)
    win._on_run()
    engine = fake_engine.instances[0]
    engine.running = False
    win._on_cancelled()
    assert win.btn_run.isEnabled() is True
    assert win.action_start.isEnabled() is True
    win._switch_language("en")
    assert win.action_start.isEnabled() is True


# =========================================================================
# 中危
# =========================================================================
@pytest.mark.parametrize(
    "body",
    [
        '{"seed": "abc"}',
        '{"constraints_path": 5}',
        "[1, 2, 3]",
        '{"from_tool": 5}',
        '{"mcmc_iters": "many"}',
    ],
)
def test_s03_malformed_config_is_reported_without_partial_load(win, monkeypatch, tmp_path, body):
    """S-03：畸形配置必须弹窗、且界面不被半加载（旧实现抛未捕获 TypeError）。"""
    cfg = tmp_path / "bad.json"
    cfg.write_text(body, encoding="utf-8")
    _patch_file_dialog(monkeypatch, "getOpenFileName", (str(cfg), ""))
    calls = _record_popups(monkeypatch)

    before = (win.input_panel.species_tree, win.input_panel.constraints)
    win._open_config()  # 不得抛异常
    assert calls and calls[0][0] == "critical"
    assert (win.input_panel.species_tree, win.input_panel.constraints) == before


def test_s03_valid_config_still_loads(win, monkeypatch, tmp_path, data):
    """S-03 反例守卫：合法配置仍要能正常加载。"""
    cfg = tmp_path / "ok.json"
    cfg.write_text(
        json.dumps({"species_tree_path": str(data["tree"]), "seed": 7, "temperature": 0.01}),
        encoding="utf-8",
    )
    _patch_file_dialog(monkeypatch, "getOpenFileName", (str(cfg), ""))
    calls = _record_popups(monkeypatch)
    win._open_config()
    assert calls == []
    assert win.input_panel.species_tree == str(data["tree"])
    assert win.input_panel.seed == 7


def test_s04_chart_export_disabled_when_matplotlib_unavailable(win, monkeypatch, tmp_path):
    """S-04：matplotlib 不可用时 PNG/PDF 不得可点，点击也不能静默失败。"""
    import maxtic_studio.widgets.result_panel as RP

    monkeypatch.setattr(
        RP, "_ensure_matplotlib", lambda: (_ for _ in ()).throw(ImportError("no matplotlib"))
    )

    class _R:
        best_order = ["a", "b"]
        values = {"input": 1.0, "greedy": 1.0, "mixing": 1.0}
        informative_lines = []
        conflicting_lines = []
        dry_run_report = ""
        html_report_file = ""
        html_report_file_en = ""

    win.result_panel.update_result(_R())
    assert win.result_panel.chart_widget.available is False
    assert win.result_panel.btn_png.isEnabled() is False
    assert win.result_panel.btn_pdf.isEnabled() is False

    target = tmp_path / "chart.png"
    _patch_file_dialog(monkeypatch, "getSaveFileName", (str(target), ""))
    calls = _record_popups(monkeypatch)
    win.result_panel._export_png()
    assert not target.exists()
    assert calls and calls[0][0] == "warning", "导出失败必须给出提示"


def test_s05_incremental_default_matches_cli(win):
    """S-05：初始「增量 scoring」必须勾选，与 CLI/API/_default_params 一致。"""
    assert win.advanced_panel.incremental_check.isChecked() is True
    params = win._collect_all_params()
    assert params["incremental"] is True
    assert "--no-incremental" not in P.params_to_cli_command(params)

    win._reset_defaults()
    assert win.advanced_panel.incremental_check.isChecked() is True


def test_s06_auto_tool_emits_artra_kind_in_cli_preview(win):
    """S-06：适配器选「自动检测」时，ARTra 转移类别也要出现在可复现命令里。"""
    win.advanced_panel._select_adapter_tool("auto")
    win.advanced_panel.artra_kind_combo.setCurrentText("replacing")
    params = win._collect_all_params()
    assert params["artra_transfer_kind"] == "replacing"
    cmd = P.params_to_cli_command(params)
    assert "--from auto" in cmd
    assert "--artra-transfer-kind replacing" in cmd
    # 未启用适配器时照样不输出（避免回退成"无处不输出"）
    win.advanced_panel._select_adapter_tool("none")
    assert "--artra-transfer-kind" not in P.params_to_cli_command(win._collect_all_params())


def test_s07_language_switch_does_not_rebuild_menus(win):
    """S-07：切语言不得累积 QAction（旧实现两次切换后 73 个、Ctrl+R 三份）。"""
    from PySide6.QtGui import QAction

    base = len(win.findChildren(QAction))
    for lang in ("en", "zh", "en", "zh"):
        win._switch_language(lang)
    after = len(win.findChildren(QAction))
    assert after == base, f"QAction 数量从 {base} 涨到 {after}"

    ctrl_r = [a for a in win.findChildren(QAction) if a.shortcut().toString() == "Ctrl+R"]
    assert len(ctrl_r) == 1


# =========================================================================
# 低危
# =========================================================================
def test_s08_missing_tree_message_shows_the_path(win, monkeypatch):
    """S-08：缺失物种树的提示要显示路径，而不是内部键名 species_tree。"""
    win.input_panel.tree_edit.setText("/tmp/definitely-missing-tree.nwk")
    calls = _record_popups(monkeypatch)
    win._on_run()
    assert calls and calls[0][0] == "warning"
    msg = str(calls[0][2])
    assert "species_tree" not in msg
    assert "/tmp/definitely-missing-tree.nwk" in msg


def test_s09_hidden_log_stays_unchecked_after_language_switch(win):
    """S-09：日志隐藏后切语言，菜单勾选态必须仍然反映真实可见性。"""
    win.action_toggle_log.setChecked(False)
    win._switch_language("en")
    assert win.log_panel.isVisible() is False
    assert win.action_toggle_log.isChecked() is False
    win.action_toggle_log.setChecked(True)
    win._switch_language("zh")
    assert win.action_toggle_log.isChecked() is True


def test_s10_status_label_keeps_its_meaning_across_languages(win):
    """S-10：切语言不得把「完成 / 出错」重置为「就绪」。"""
    win._set_status("status_done")
    win._switch_language("en")
    assert win.status_label.text() == _("status_done")
    win._switch_language("zh")
    assert win.status_label.text() == _("status_done")

    win._set_status("status_error")
    win._switch_language("en")
    assert win.status_label.text() == _("status_error")


def test_s11_manual_column_widths_survive_viewport_resize(win):
    """S-11：用户拖过的列宽不得被 resize 的 auto-fit 覆盖。"""
    rp = win.result_panel

    class _R:
        best_order = ["a", "b", "c"]
        values = {"input": 1.0, "greedy": 1.0, "mixing": 1.0}
        informative_lines = []
        conflicting_lines = []
        dry_run_report = ""
        html_report_file = ""
        html_report_file_en = ""

    win.show()
    QApplication.instance().processEvents()
    rp.update_result(_R())
    QApplication.instance().processEvents()

    # 用户按下表头（开始拖列宽）
    rp.eventFilter(rp.table_view.horizontalHeader(), QEvent(QEvent.Type.MouseButtonPress))
    rp.table_view.setColumnWidth(1, 150)
    rp.table_view.setColumnWidth(0, 200)

    rp.eventFilter(rp.table_view.viewport(), QEvent(QEvent.Type.Resize))
    assert rp.table_view.columnWidth(1) == 150
    assert rp.table_view.columnWidth(0) == 200

    # 新结果到来时重新初始化一次（这是合理的）
    rp.update_result(_R())
    assert rp._manual_columns is False


def test_s12_log_save_failure_is_reported(win, monkeypatch):
    """S-12：日志写失败要弹提示，不得抛未捕获异常。"""
    _patch_file_dialog(monkeypatch, "getSaveFileName", ("/nonexistent-dir-xyz/a.log", ""))
    calls = _record_popups(monkeypatch)
    win.log_panel._save_log()
    assert calls and calls[0][0] == "critical"


def test_s13_empty_state_font_restored_after_dry_run(win):
    """S-13：dry-run 用过等宽 10pt 后，空状态要回到设计字号。"""
    from maxtic_studio import metrics as M

    rp = win.result_panel

    class _Dry:
        best_order = []
        values = {}
        informative_lines = []
        conflicting_lines = []
        dry_run_report = "dry ok"
        html_report_file = ""
        html_report_file_en = ""

    fresh = rp.placeholder.font().pointSize()
    rp.update_result(_Dry())
    assert rp.placeholder.font().pointSize() == M.FONT_MONO_PT
    rp.show_empty()
    assert rp.placeholder.font().pointSize() == max(fresh, M.FONT_PRIMARY_PT)


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_s14_constraints_filter_covers_adapter_formats(lang):
    """S-14：约束文件过滤器要包含上游输出格式（.uml_rec / .xml / .tgz）。"""
    set_language(lang)
    try:
        filt = _("constraints_filter")
    finally:
        set_language("zh")
    for ext in (".tsv", ".uml_rec", ".xml", ".tgz"):
        assert ext in filt, f"{lang}: 过滤器缺少 {ext}"


def test_s15_directory_input_says_it_is_not_a_file(win, data):
    """S-15：拖入目录时不能说「文件不存在」（路径其实存在）。"""
    win.input_panel.tree_edit.setText(str(data["dir"]))
    tip = win.input_panel.tree_edit.toolTip()
    assert "文件不存在" not in tip
    assert "目录" in tip

    with pytest.raises(P.ValidationError) as exc:
        P.collect_params(species_tree=str(data["dir"]), constraints=[str(data["cons"])])
    assert str(exc.value).startswith("err_not_a_file:")


def test_s16_saved_config_drops_unconsumed_adapter_params(win, monkeypatch, tmp_path):
    """S-16：没有消费方的适配器参数不得写进配置文件（与手册一致）。"""
    target = tmp_path / "cfg.json"
    _patch_file_dialog(monkeypatch, "getSaveFileName", (str(target), ""))
    _record_popups(monkeypatch)

    win.advanced_panel._select_adapter_tool("none")
    win._save_config()
    saved = json.loads(target.read_text(encoding="utf-8"))
    for key in (
        "ale_min_support",
        "ale_min_family_size",
        "ale_cache_dir",
        "ale_source",
        "ale_parallel",
        "artra_transfer_kind",
        "adapter_min_endpoint_hit_rate",
        "adapter_quiet",
    ):
        assert key not in saved, f"未启用适配器却写入了 {key}"

    # 启用 ALE 时：通用 5 项 + 来源口径写入，端点命中率（ALE 不读）仍不写
    win.advanced_panel._select_adapter_tool("ale")
    win._save_config()
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert saved["from_tool"] == "ale"
    assert "ale_min_support" in saved and "ale_source" in saved
    assert "adapter_min_endpoint_hit_rate" not in saved
    assert "artra_transfer_kind" not in saved


def test_s17_half_baked_config_has_no_broken_cli_command(win, monkeypatch, tmp_path):
    """S-17：还没选物种树时不得写出 `maxtic-next ""` 这种半成品命令。"""
    target = tmp_path / "empty.json"
    _patch_file_dialog(monkeypatch, "getSaveFileName", (str(target), ""))
    _record_popups(monkeypatch)
    win.input_panel.tree_edit.setText("")
    win.input_panel.cons_list.clear()
    win._save_config()
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert "_cli_command" not in saved

    # 有输入时照常写命令，且命令里没有空字符串占位
    win.input_panel.tree_edit.setText(str(ROOT / "examples" / "minitree.tree"))
    win.input_panel.cons_list.addItem(str(ROOT / "examples" / "Cyano_CUTConstraints.tsv"))
    win._save_config()
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert saved["_cli_command"].startswith('maxtic-next "')
    assert '""' not in saved["_cli_command"]


def test_s18_dropping_a_directory_is_rejected_not_silently_ignored(win, data):
    """S-18：拖入非文件必须被拒绝（旧实现接受动作但什么都不做）。"""
    before = win.input_panel.tree_edit.text()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(data["dir"]))])
    event = QDropEvent(
        QPointF(5, 5),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    win.input_panel.tree_edit.dropEvent(event)
    assert event.isAccepted() is False
    assert win.input_panel.tree_edit.text() == before, "被拒绝的拖拽不得改动字段"
    assert win.input_panel.tree_edit.toolTip()

    # 拖入文件仍然要生效
    mime2 = QMimeData()
    mime2.setUrls([QUrl.fromLocalFile(str(data["tree"]))])
    event2 = QDropEvent(
        QPointF(5, 5),
        Qt.DropAction.CopyAction,
        mime2,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    win.input_panel.tree_edit.dropEvent(event2)
    assert event2.isAccepted() is True
    assert win.input_panel.tree_edit.text() == str(data["tree"])


@pytest.mark.parametrize(
    "payload",
    [
        {"temperature": 1e9},
        {"threshold_constraints": 5},
        {"seed": 999999999999},
        {"random_type": 9},
        {"incremental": "yes"},
    ],
)
def test_s19_out_of_range_config_is_reported_not_clamped(win, monkeypatch, tmp_path, payload):
    """S-19：越界配置必须报错，不得静默钳制（或直接 OverflowError）。"""
    cfg = tmp_path / "range.json"
    cfg.write_text(json.dumps(payload), encoding="utf-8")
    _patch_file_dialog(monkeypatch, "getOpenFileName", (str(cfg), ""))
    calls = _record_popups(monkeypatch)

    before = (win.input_panel.temperature, win.input_panel.threshold_constraints)
    win._open_config()
    assert calls and calls[0][0] == "critical"
    assert (win.input_panel.temperature, win.input_panel.threshold_constraints) == before


def test_s20_dark_selection_text_contrast():
    """S-20：深色主题的高亮文字必须达到可读对比度（旧值 2.23:1）。"""

    def _lum(hexcolor):
        c = hexcolor.lstrip("#")
        rgb = [int(c[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        rgb = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb]
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

    def _ratio(a, b):
        la, lb = _lum(a), _lum(b)
        return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

    for dark in (False, True):
        tokens = theme.theme_tokens(dark)
        assert _ratio(tokens["on_primary"], tokens["primary"]) >= 4.5
        qss = theme._qss(tokens)
        # 选中文字必须取自令牌，而不是写死白色
        assert "selection-color: " + tokens["on_primary"] in qss
        if tokens["on_primary"].upper() != "#FFFFFF":
            assert "selection-color: #FFFFFF" not in qss

    # QPalette 里的 HighlightedText 也必须同源（否则原生绘制的控件仍是低对比）
    from PySide6.QtGui import QPalette

    pal = theme.build_palette(theme.theme_tokens(True))
    assert pal.color(QPalette.ColorRole.HighlightedText).name().lower() == (
        theme.theme_tokens(True)["on_primary"].lower()
    )


def test_s21_constraints_out_requires_an_adapter(tmp_path, data):
    """S-21：两阶段约束输出在原生模式下必须被 GUI 前置拒绝。"""
    with pytest.raises(P.ValidationError) as exc:
        P.collect_params(
            species_tree=str(data["tree"]),
            constraints=[str(data["cons"])],
            from_tool=None,
            constraints_out=str(tmp_path / "out.tsv"),
        )
    assert "err_constraints_out_needs_adapter" in str(exc.value)

    # 适配器模式下照常通过
    ok = P.collect_params(
        species_tree=str(data["tree"]),
        constraints=[str(data["cons"])],
        from_tool="ale",
        constraints_out=str(tmp_path / "out.tsv"),
    )
    assert ok["constraints_out"] == str(tmp_path / "out.tsv")


def test_s22_unused_stage_copy_is_gone():
    """S-22：stage_loading_tree / stage_ranking 从来没有发出点。"""
    from maxtic_studio import i18n
    from maxtic_studio.main_window import _STAGE_KEYS

    for key in ("stage_loading_tree", "stage_ranking"):
        assert key not in i18n._ZH
        assert key not in i18n._EN
        assert key not in _STAGE_KEYS
    assert _STAGE_KEYS <= set(i18n._ZH)
    assert get_language() in ("zh", "en")
