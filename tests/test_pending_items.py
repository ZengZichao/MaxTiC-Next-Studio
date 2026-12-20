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
* **U-02（决策项，不改行为）**：``closeEvent`` 在 ``wait(5000)`` 超时后调用
  ``QThread.terminate()`` 强杀线程。线程若停在 ``guard_global_stdout`` 的 ``with``
  块内（持有进程级 ``STDOUT_LOCK`` 且做过 ``redirect_stdout``），``finally`` 不会执行：
  锁永久不释放（``threading.Lock`` 不能跨线程释放）、``sys.stdout`` 仍指向已死任务的
  流，后续运行会失去 stdout 捕获；此外还可能截断检查点/缓存写入。属线程模型取舍，
  本 PR 不修改行为，只在 PR 正文列为决策项。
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
# U-02：不改行为的说明（决策项）
# =========================================================================
def test_u02_terminate_is_still_a_documented_decision():
    """U-02 未修改：closeEvent 仍只在 wait 超时后 terminate，但风险已记录。

    本用例只钉住"这件事仍是决策项"——若将来改成不 terminate（或改用子进程），
    需要同时更新 PR 说明与这里，避免"悄悄改行为"。
    """
    import inspect

    from maxtic_studio.main_window import MainWindow

    src = inspect.getsource(MainWindow.closeEvent)
    assert "terminate()" in src
    assert "wait(" in src
