#!/usr/bin/env python3
"""Studio「待确认」三条（U-01 / U-02 / U-03）的核实与回归测试。

逐条结论：

* **U-01（确认缺陷，已修）**：``RunEngine.run`` 只捕获 ``Exception``，
  ``BaseException``（KeyboardInterrupt / SystemExit / 自定义 BaseException）会直接穿出
  ``QThread.run``。Qt 只打印一行 "Error calling Python override of QThread::run()"，
  ``finished_ok/finished_err/cancelled`` 一个都不发 → 主窗口永久停在「运行中」
  （「运行」保持禁用、「取消」可点但无效），只能重启应用。
  修复：``run_engine`` 增加 ``except BaseException`` 分支，与 ``Exception`` 同口径
  收敛成一条终态信号（已请求取消则按取消上报）。
* **U-02（确认风险，已按方案 A 修复）**：``closeEvent`` 曾在 ``wait(5000)`` 超时后调用
  ``QThread.terminate()`` 强杀线程。线程若停在 ``guard_global_stdout`` 的 ``with``
  块内（持有进程级 ``STDOUT_LOCK`` 且做过 ``redirect_stdout``），``finally`` 不会执行：
  锁永久不释放（``threading.Lock`` 不能跨线程释放）、``sys.stdout`` 仍指向已死任务的
  流，后续运行会失去 stdout 捕获；此外还可能截断检查点/缓存写入。
  方案 A：**彻底移除 terminate()**，超时对话框只提供「继续等待」；窗口保持打开，
  任务结束（正常/出错/取消）后由 ``_close_if_pending`` 自动关闭。
* **U-03（确认缺陷，已修）**：``auto`` 模式下 ``ale_source`` 被矩阵隐藏，但核心
  ``convert_auto`` 会把 ``ale_source`` 原样透传给 ALE 适配器，且 trf / rec 产出的
  约束集**不同**（见下 ``test_u03_...`` 的实测样例）。隐藏一个会改变结果的参数
  是缺陷。修复：把 ``source`` 加入 ``ADAPTER_FIELDS["auto"]``（界面可见、CLI 预览与
  保存配置同步带上），并更新矩阵测试与文档。

本文件同时守住修复后的行为；U-02 无代码改动，故无功能断言。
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

from PySide6.QtGui import QCloseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from maxtic_studio import params as P  # noqa: E402
from maxtic_studio.run_engine import RunEngine  # noqa: E402

DATA = ROOT / "tests" / "data"
TREE = DATA / "minitree.tree"
CONS = DATA / "Cyano_CUTConstraints.tsv"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication(sys.argv)


@pytest.fixture()
def data(tmp_path):
    tree = tmp_path / "minitree.tree"
    cons = tmp_path / "Cyano_CUTConstraints.tsv"
    shutil.copyfile(TREE, tree)
    shutil.copyfile(CONS, cons)
    return {"tree": tree, "cons": cons, "dir": tmp_path}


class Fatal(BaseException):
    """模拟从 worker 逃逸的 BaseException（非 Exception 子类）。"""


# =========================================================================
# U-01：BaseException 不再让界面卡在「运行中」
# =========================================================================
def test_u01_engine_reports_baseexception_instead_of_escaping(qapp, monkeypatch):
    """引擎必须把 BaseException 收敛成 finished_err（旧实现直接穿出线程）。"""
    import maxtic_next.api as core_api

    def boom(*args, **kwargs):
        raise Fatal("worker aborted")

    monkeypatch.setattr(core_api, "rank", boom)

    engine = RunEngine({"species_tree_path": "", "constraints_path": ""})
    seen = {}
    engine.finished_err.connect(lambda msg: seen.setdefault("err", msg))
    engine.finished_ok.connect(lambda *a: seen.setdefault("ok", a))
    engine.cancelled.connect(lambda: seen.setdefault("cancelled", True))
    engine.start()
    assert engine.wait(10000), "线程应在异常后结束"
    QApplication.instance().processEvents()

    assert "ok" not in seen
    assert "cancelled" not in seen
    assert "err" in seen, "BaseException 没有被收敛成终态信号"
    assert "Fatal" in seen["err"] and "worker aborted" in seen["err"]


def test_u01_cancelled_wins_over_baseexception(qapp, monkeypatch):
    """已请求取消时，BaseException 应按取消上报（与 Exception 分支同口径）。"""
    import maxtic_next.api as core_api

    def boom(*args, **kwargs):
        raise Fatal("late failure")

    monkeypatch.setattr(core_api, "rank", boom)

    engine = RunEngine({})
    seen = {}
    engine.cancelled.connect(lambda: seen.setdefault("cancelled", True))
    engine.finished_err.connect(lambda msg: seen.setdefault("err", msg))
    engine.cancel()
    engine.start()
    assert engine.wait(10000)
    QApplication.instance().processEvents()
    assert seen.get("cancelled") is True
    assert "err" not in seen


def test_u01_main_window_recovers_from_baseexception(qapp, data, monkeypatch):
    """界面级：BaseException 之后「运行」恢复可用、状态为「出错」、日志有 ERROR。"""
    import maxtic_next.api as core_api
    from maxtic_studio.i18n import _, set_language
    from maxtic_studio.main_window import MainWindow

    def boom(*args, **kwargs):
        raise Fatal("worker aborted")

    monkeypatch.setattr(core_api, "rank", boom)
    popups = []
    monkeypatch.setattr(
        QMessageBox,
        "critical",
        staticmethod(lambda *a, **k: popups.append(a[2] if len(a) > 2 else "")),
    )
    monkeypatch.setattr(
        QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    )

    set_language("zh")
    win = MainWindow()
    set_language("zh")
    win.input_panel.tree_edit.setText(str(data["tree"]))
    win.input_panel.cons_list.addItem(str(data["cons"]))
    try:
        win._on_run()
        engine = win._engine
        assert engine is not None
        assert engine.wait(15000)
        for _i in range(50):
            qapp.processEvents()

        assert win.btn_run.isEnabled() is True, "「运行」仍被禁用 → 界面卡在运行中"
        assert win.btn_cancel.isEnabled() is False
        assert win.status_label.text() == _("status_error")
        assert "ERROR" in win.log_panel.text_edit.toPlainText()
        assert win.result_panel.error_label.isHidden() is False
        assert popups and "Fatal" in str(popups[0])
    finally:
        win.close()
        set_language("zh")


# =========================================================================
# U-03：auto 模式下的 ale_source 必须可见（它真的改变约束集）
# =========================================================================
def test_u03_auto_mode_exposes_the_constraint_source_field(qapp):
    """矩阵与界面：auto 下 `ale_source` 与 ALE 一样可见。"""
    from maxtic_studio.widgets.advanced_panel import AdvancedPanel

    assert "source" in P.ADAPTER_FIELDS["auto"]
    assert "ale_source" in P.consumed_adapter_param_keys("auto")

    panel = AdvancedPanel()
    panel.resize(560, 620)
    panel.show()
    qapp.processEvents()
    try:
        panel._select_adapter_tool("auto")
        panel._apply_adapter_visibility()
        qapp.processEvents()
        assert panel.ale_source_combo.isVisible() is True
        panel.ale_source_combo.setCurrentText("rec")
        assert panel.ale_source_val == "rec"
    finally:
        panel.close()


def test_u03_auto_mode_emits_ale_source_in_cli_preview(data):
    """CLI 预览：auto + rec 时必须出现 --ale-source rec（旧实现被吞掉）。"""
    params = P.collect_params(
        species_tree=str(data["tree"]),
        constraints=[str(data["cons"])],
        from_tool="auto",
        ale_source="rec",
    )
    cmd = P.params_to_cli_command(params)
    assert "--from auto" in cmd
    assert "--ale-source rec" in cmd

    # 默认 trf 不输出（与 CLI 默认一致）
    default = P.collect_params(
        species_tree=str(data["tree"]), constraints=[str(data["cons"])], from_tool="auto"
    )
    assert "--ale-source" not in P.params_to_cli_command(default)


def test_u03_auto_mode_ale_source_really_changes_the_constraint_set(tmp_path):
    """实测（核心仓 tests/data/ale_example 的最小样本）：

    同一份 ALE ``.uml_rec``、同一个 ``--from auto``，仅 ``ale_source`` 不同，
    核心产出的约束边不同（trf: 65->62，rec: 65->59）——所以把这个参数藏起来
    会让"界面看不到的开关"悄悄改变结果。
    """
    from maxtic_next import api

    tree = tmp_path / "species.tree"
    tree.write_text("((CYAP8,CYAP0)59,((CYAA5,CYAP2)61,(NOSP7,ANAVT)62)65)69;\n", encoding="utf-8")
    uml = tmp_path / "fam.uml_rec"
    uml.write_text(
        "1 reconciled\nFAM1\n((CYAP8:1.0,CYAP0:1.0)59.T@61->62:1.0,CYAA5:1.0)X65:1.0;\n",
        encoding="utf-8",
    )

    def _rows(source: str):
        out = tmp_path / f"c_{source}.tsv"
        api.rank(
            str(tree),
            [str(uml)],
            from_tool="auto",
            ale_source=source,
            ale_min_family_size=1,
            ale_min_support=0.0,
            ale_parallel="thread",
            constraints_out=str(out),
            print_summary=False,
            html_report=False,
        )
        text = out.read_text(encoding="utf-8")
        return [line for line in text.splitlines() if line and not line.startswith("#")]

    trf_rows, rec_rows = _rows("trf"), _rows("rec")
    assert trf_rows and rec_rows
    assert trf_rows != rec_rows, "ale_source 在该样本下不再影响结果，需复核矩阵"
    assert any(",65,62," in row for row in trf_rows)
    assert any(",65,59," in row for row in rec_rows)


# =========================================================================
# U-02（方案 A）：关窗只做协作式取消 + 有限等待，绝不强杀；结束后自动关闭
# =========================================================================
class _StuckEngine:
    """永远 isRunning()=True 的替身：用于覆盖"等待超时"决策分支。"""

    def __init__(self):
        self.interrupted = False
        self.cancelled = False
        self.terminated = False
        self.wait_calls = []

    def isRunning(self) -> bool:
        return True

    def requestInterruption(self):
        self.interrupted = True

    def cancel(self):
        self.cancelled = True

    def wait(self, ms=0):
        self.wait_calls.append(ms)
        return False

    def terminate(self):  # 修复后不应再被调用
        self.terminated = True


class _IdleEngine:
    def isRunning(self) -> bool:
        return False


def test_u02_close_cancels_cooperatively_and_never_terminates(qapp, monkeypatch):
    """超时分支：请求中断 + 合作取消 + 只等一次，然后 keep-waiting，不强杀。"""
    from PySide6.QtGui import QCloseEvent

    from maxtic_studio.i18n import set_language
    from maxtic_studio.main_window import MainWindow

    set_language("zh")
    win = MainWindow()
    engine = _StuckEngine()
    win._engine = engine
    executed = []
    monkeypatch.setattr(QMessageBox, "exec", lambda self: executed.append(True) or 0)
    try:
        event = QCloseEvent()
        win.closeEvent(event)
        assert engine.interrupted is True, "关窗必须先请求中断"
        assert engine.cancelled is True, "关窗必须发出协作式取消"
        assert engine.wait_calls == [MainWindow._CLOSE_WAIT_MS]
        assert engine.terminated is False, "方案 A 不允许强杀线程"
        assert event.isAccepted() is False, "线程未结束前不得关闭窗口"
        assert executed == [True], "超时后必须弹出「继续等待」提示"
        assert win._close_when_finished is True
    finally:
        win.close()
        set_language("zh")


def test_u02_close_dialog_offers_only_keep_waiting():
    """决策分支的静态守卫：入口里不得再出现 terminate() / 强制关闭按钮。"""
    import inspect

    from maxtic_studio.main_window import MainWindow

    src = inspect.getsource(MainWindow.closeEvent)
    # 注释里解释历史实现时会提到 terminate()，这里只钉"没有真的去调用"
    assert "self._engine.terminate" not in src
    assert "StandardButton.Close" not in src
    assert "button_keep_waiting" in src
    assert "_CLOSE_WAIT_MS" in src
    # 收尾步骤必须存在，否则"任务结束后自动关闭"会落空
    assert "def _close_if_pending" in inspect.getsource(MainWindow)


def test_u02_window_closes_itself_after_the_task_ends(qapp, monkeypatch):
    """任务结束（此处以取消为例）后，之前挂起的关窗请求必须真正执行。"""
    from maxtic_studio.i18n import set_language
    from maxtic_studio.main_window import MainWindow

    set_language("zh")
    win = MainWindow()
    win._engine = _IdleEngine()
    win._close_when_finished = True
    closed = []
    monkeypatch.setattr(win, "close", lambda: closed.append(True))
    try:
        win._on_cancelled()
        assert closed == [True], "任务结束后没有自动关闭窗口"
        assert win._close_when_finished is False
    finally:
        set_language("zh")

    # 未挂起关窗请求时不得自己关窗
    win2 = MainWindow()
    win2._engine = _IdleEngine()
    closed2 = []
    monkeypatch.setattr(win2, "close", lambda: closed2.append(True))
    try:
        win2._on_cancelled()
        assert closed2 == []
    finally:
        win2.close()
        set_language("zh")


def test_u02_finished_signal_completes_a_pending_close(qapp, monkeypatch):
    """兜底分支：QThread.finished 到达时也要把挂起的关窗请求执行掉。"""
    from maxtic_studio.i18n import set_language
    from maxtic_studio.main_window import MainWindow

    set_language("zh")
    win = MainWindow()
    win._engine = _IdleEngine()
    win._close_when_finished = True
    closed = []
    monkeypatch.setattr(win, "close", lambda: closed.append(True))
    try:
        win._on_engine_finished()
        assert closed == [True]
        assert win._close_when_finished is False
    finally:
        set_language("zh")


def test_u02_close_leaves_no_stdout_lock_or_dangling_stream(qapp, data, monkeypatch):
    """真线程：关窗（合作取消 + 等待）后 STDOUT_LOCK 已释放、sys.stdout 已复原。"""
    import sys as _sys
    import time

    import maxtic_next.api as core_api

    from maxtic_studio import cancellation
    from maxtic_studio.i18n import set_language
    from maxtic_studio.main_window import MainWindow

    class _R:
        best_order = []
        values = {}
        informative_lines = []
        conflicting_lines = []
        dry_run_report = ""
        html_report_file = ""
        html_report_file_en = ""

    def slow(*args, **kwargs):
        time.sleep(0.3)
        return _R()

    monkeypatch.setattr(core_api, "rank", slow)
    set_language("zh")
    win = MainWindow()
    set_language("zh")
    win.input_panel.tree_edit.setText(str(data["tree"]))
    win.input_panel.cons_list.addItem(str(data["cons"]))
    try:
        win._on_run()
        event = QCloseEvent()
        win.closeEvent(event)
        assert event.isAccepted() is True, "协作取消应在等待窗口内结束线程"
        assert win._engine.wait(10000)
        assert cancellation.STDOUT_LOCK.locked() is False, "STDOUT_LOCK 被泄漏"
        assert not isinstance(_sys.stdout, cancellation.TaskStdout), "sys.stdout 悬挂在死流上"
    finally:
        win.close()
        set_language("zh")
