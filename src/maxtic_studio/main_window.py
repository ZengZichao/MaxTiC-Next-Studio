"""主窗口：整合所有面板 + 菜单栏 + 运行控制 + QSettings。

布局：
```
┌──────────────────────────────────────────────────────────┐
│ 菜单：文件 | 运行 | 视图 | 设置 | 帮助                     │
├──────────────────────────────┬───────────────────────────┤
│  左侧：输入 + 核心参数        │  右侧：结果                │
│  [输入区]                     │  [排名表格]                │
│  [核心参数]                   │  [排名条形图]              │
│  [高级 ▸]（标签页折叠）       │  [报告按钮]                │
│  [输出前缀]                   │                           │
├──────────────────────────────┴───────────────────────────┤
│  [运行 ▶] [取消 ■]   状态：就绪                           │
│  ── 日志面板 ────────────────────────────────────────────│
└──────────────────────────────────────────────────────────┘
```
"""

from __future__ import annotations

import json
import os
import sys
from typing import Optional

from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QTabWidget,
)

from . import metrics as M
from .i18n import _, get_language, set_language, available_languages
from maxtic_next.config import MCMC_TEMPERATURE_AUTO
from .params import (
    collect_params,
    params_to_json,
    json_to_params,
    params_to_cli_command,
    existing_output_files,
    validate_config_params,
    ValidationError,
)
from .run_engine import RunEngine
from .widgets.input_panel import InputPanel
from .widgets.advanced_panel import AdvancedPanel
from .widgets.log_panel import LogPanel
from .widgets.result_panel import ResultPanel


# 示例数据路径：源码运行时相对本文件向上 3 级到仓库根；
# 冻结为 .app（PyInstaller）时取随包内置的 examples/ 资源目录（见 packaging/maxtic_studio.spec）。
# PyInstaller 6.x 的 macOS bundle 里 _MEIPASS 指向 Contents/Frameworks，
# 而 datas 落在 Contents/Resources（实测 6.22），故两处连同可执行目录一起探测。
if getattr(sys, "frozen", False):
    _exe_dir = os.path.dirname(sys.executable)
    _frozen_bases = [
        getattr(sys, "_MEIPASS", ""),  # PyInstaller toplevel
        os.path.join(_exe_dir, os.pardir, "Resources"),  # .app 的 Contents/Resources
        _exe_dir,  # 无 bundle 的 onedir 兜底
    ]
    _PROJECT_ROOT = next(
        (
            os.path.normpath(base)
            for base in _frozen_bases
            if base and os.path.isdir(os.path.join(base, "examples"))
        ),
        os.path.normpath(getattr(sys, "_MEIPASS", "") or _exe_dir),
    )
else:
    # 源码运行：…/src/maxtic_studio/main_window.py → 上两级即仓库根
    _PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_EXAMPLE_TREE = os.path.join(_PROJECT_ROOT, "examples", "minitree.tree")
_EXAMPLE_CONSTRAINTS = os.path.join(_PROJECT_ROOT, "examples", "Cyano_CUTConstraints.tsv")

# 高级面板独占参数（预设注入时避免脏写输入面板键）
_ADV_ONLY_KEYS = {"mcmc", "mcmc_iters", "mcmc_temperature", "html_report"}

# 运行阶段文案 key（用于 i18n 即时刷新阶段标签）
# ：只保留**真的会被发出**的阶段。旧版还留着 stage_loading_tree /
# stage_ranking 两条文案，但 run_engine 从不发出这两个 key，界面上永远看不到它们。
_STAGE_KEYS = {"stage_running", "stage_render"}


def _language_label(code: str) -> str:
    """语言代码 → 按钮/菜单上显示的母语自称（不随界面语言变化）。"""
    return {"zh": "中文", "en": "English"}.get(code, code.upper())


def _scroll_area(inner: QWidget) -> QScrollArea:
    """把面板包进滚动区：内容高于视口时出滚动条，而不是让控件互相压字。"""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    area.setWidget(inner)
    return area


# 一键填充预设。
# 预设里的 mcmc_temperature 统一取 0.0 = auto（按实例能量尺度推导，与 CLI 默认一致）：
# 0.01 / 0.001 正是链冻结、样本不构成后验采样的温度区间。
# 需要手动指定时，用户仍可在高级面板里填数值。
_PRESETS = {
    "quick": {
        "seed": 1,
        "local_search": 0.0,
        "temperature": 0.01,
        "random_type": 0,
        "min_transfer_distance": 0,
        "threshold_constraints": 0.0,
        "random_trees": 0,
        "mcmc": False,
        "mcmc_iters": 1000,
        "mcmc_temperature": MCMC_TEMPERATURE_AUTO,
        "html_report": True,
    },
    "standard": {
        "seed": 42,
        "local_search": 60.0,
        "temperature": 0.001,
        "random_type": 0,
        "min_transfer_distance": 0,
        "threshold_constraints": 0.0,
        "random_trees": 0,
        "mcmc": False,
        "mcmc_iters": 100000,
        "mcmc_temperature": MCMC_TEMPERATURE_AUTO,
        "html_report": True,
    },
    "strict": {
        "seed": 12345,
        "local_search": 300.0,
        "temperature": 0.0001,
        "random_type": 0,
        "min_transfer_distance": 1,
        "threshold_constraints": 0.1,
        "random_trees": 0,
        "mcmc": True,
        "mcmc_iters": 1000000,
        "mcmc_temperature": MCMC_TEMPERATURE_AUTO,
        "html_report": True,
    },
}


class MainWindow(QMainWindow):
    """MaxTiC-Next Studio 主窗口。"""

    def __init__(self):
        super().__init__()
        self._engine: Optional[RunEngine] = None
        # 用户已请求关窗、但子线程还没结束：等终态信号到达后再真正 close()（U-02）
        self._close_when_finished = False

        self._load_settings()
        self._build_ui()
        self._build_menus()
        self._build_statusbar()
        self._refresh_pref_buttons()
        self._build_shortcuts()
        self._restore_geometry()

    def _build_shortcuts(self):
        """全局快捷键：Ctrl+Shift+L 切语言，Ctrl+Shift+D 切亮暗。"""
        from PySide6.QtGui import QShortcut

        QShortcut(QKeySequence("Ctrl+Shift+L"), self, self._toggle_language)
        QShortcut(
            QKeySequence("Ctrl+Shift+D"),
            self,
            lambda: self._set_dark_theme(not bool(QApplication.instance().property("maxTic-dark"))),
        )

    # ------------------------------------------------------------------
    # 设置
    # ------------------------------------------------------------------
    def _load_settings(self):
        self._settings = QSettings("MaxTiC", "MaxTiC-Next-Studio")
        lang = self._settings.value("language", "zh", type=str)
        set_language(lang)

    def _save_settings(self):
        self._settings.setValue("language", get_language())
        self._settings.setValue("geometry", self.saveGeometry())
        self._settings.setValue("windowState", self.saveState())

    def _restore_geometry(self):
        geom = self._settings.value("geometry")
        if geom:
            self.restoreGeometry(geom)
        state = self._settings.value("windowState")
        if state:
            self.restoreState(state)

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.setWindowTitle(_("app_title"))
        # 左右两栏内容都包在 QScrollArea 里，窗口再矮也只会出滚动条，
        # 不会把控件压到彼此重叠，所以最小尺寸只需保证三层结构可交互。
        self.setMinimumSize(960, 620)

        central = QWidget()
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # ---- 顶部：主操作 + 预设 + 语言 / 主题 + 进度/阶段 ----
        main_layout.addWidget(self._build_toolbar())

        # 上下分割：上面板区 + 日志区
        self.main_splitter = QSplitter(Qt.Orientation.Vertical)

        # 上半部分：左右分割
        top_splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧：单层 QTabWidget「基本设置 | 高级参数」，消除 Tab 套 Tab
        self.left_tabs = QTabWidget()
        self.left_tabs.setObjectName("leftTabs")
        self.left_tabs.setMinimumHeight(280)
        self.left_tabs.setMinimumWidth(420)

        # 基本设置页 = 输入面板 + CLI 实时预览
        basic_page = QWidget()
        basic_layout = QVBoxLayout(basic_page)
        basic_layout.setContentsMargins(8, 8, 8, 8)
        basic_layout.setSpacing(M.GROUP_SPACING)
        self.input_panel = InputPanel()
        basic_layout.addWidget(self.input_panel)
        basic_layout.addWidget(self._build_cli_preview())
        basic_layout.addStretch(1)
        self.left_tabs.addTab(_scroll_area(basic_page), _("tab_basic"))

        # 高级参数页（内部 7 个语义 tab 正常展开）
        self.advanced_panel = AdvancedPanel()
        self.left_tabs.addTab(_scroll_area(self.advanced_panel), _("group_advanced"))
        self._left_tab_keys = {0: "tab_basic", 1: "group_advanced"}

        top_splitter.addWidget(self.left_tabs)

        # 右侧：结果面板
        self.result_panel = ResultPanel()
        self.result_panel.setMinimumHeight(280)
        self.result_panel.setMinimumWidth(470)
        top_splitter.addWidget(self.result_panel)

        top_splitter.setStretchFactor(0, 2)
        top_splitter.setStretchFactor(1, 3)
        top_splitter.setSizes([480, 720])
        self.top_splitter = top_splitter
        self.main_splitter.addWidget(top_splitter)

        # 下半部分：日志（保留在底部，宽度回收给结果区）
        self.log_panel = LogPanel()
        self.log_panel.setMinimumHeight(120)
        self.main_splitter.addWidget(self.log_panel)

        # 按比例分配而非写死像素值，Qt 会按 stretch 归一化
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([600, 200])

        main_layout.addWidget(self.main_splitter)
        self.setCentralWidget(central)

        # 把 QSS 的绘制高度同步写成布局最小高度，避免"画得比预留的高"而重叠
        M.enforce_metrics(self)
        self._sync_minimum_width()

        # 参数变更 → CLI 即时预览
        self.input_panel.data_changed.connect(self._update_cli_preview)
        self.advanced_panel.data_changed.connect(self._update_cli_preview)
        self._update_cli_preview()
        # 示例数据入口在左侧输入面板（输入动作就近放输入区）
        self.input_panel.demo_requested.connect(self._load_demo)

    def _build_toolbar(self) -> QWidget:
        """顶部工具条：运行 / 取消 / 预设 / 语言 / 主题 / 进度 / 状态。"""
        tool = QWidget()
        tl = QHBoxLayout(tool)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(M.FIELD_SPACING)

        self.btn_run = QPushButton(_("button_run"))
        self.btn_run.setObjectName("btn_run")
        self.btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run.clicked.connect(self._on_run)
        self.btn_cancel = QPushButton(_("button_cancel_run"))
        self.btn_cancel.setObjectName("btn_cancel")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._on_cancel)

        # 预设
        self.lbl_preset = QLabel(_("preset") + ":")
        self.preset_combo = QComboBox()
        self.preset_combo.addItem(_("preset_placeholder"))
        self.preset_combo.addItem(_("preset_quick"))
        self.preset_combo.addItem(_("preset_standard"))
        self.preset_combo.addItem(_("preset_strict"))
        self.preset_combo.currentIndexChanged.connect(self._apply_preset)
        self.btn_reset = QPushButton(_("button_reset_default"))
        self.btn_reset.setObjectName("btn_small")
        self.btn_reset.clicked.connect(self._reset_defaults)

        # 语言 / 主题：常驻工具条的可见切换入口（菜单里同时保留，快捷键也在这里）
        self.btn_language = self._build_language_button()
        self.btn_theme = self._build_theme_button()

        # 阶段 / 进度 / 状态
        self.stage_label = QLabel("")
        self.stage_label.setObjectName("stageLabel")
        self.stage_label.setVisible(False)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(180)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setVisible(False)
        self.status_label = QLabel(_("status_ready"))
        self.status_label.setObjectName("statusLabel")
        # 状态文案只放短词；长消息（示例数据路径等）走底部状态栏，
        # 否则它会把整条工具条挤成一团
        self.status_label.setMaximumWidth(160)
        # 记录状态的**语义键**（而不是已翻译的文本），切语言时据此重渲染
        self._status_keys: tuple = ("status_ready",)

        tl.addWidget(self.btn_run)
        tl.addWidget(self.btn_cancel)
        tl.addSpacing(12)
        tl.addWidget(self.lbl_preset)
        tl.addWidget(self.preset_combo)
        tl.addWidget(self.btn_reset)
        tl.addStretch()
        tl.addWidget(self.btn_language)
        tl.addWidget(self.btn_theme)
        tl.addSpacing(12)
        tl.addWidget(self.stage_label)
        tl.addWidget(self.progress_bar)
        tl.addWidget(self.status_label)
        return tool

    def _build_language_button(self) -> QToolButton:
        btn = QToolButton()
        btn.setObjectName("btn_pref")
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        btn.setToolTip(_("tooltip_language"))
        menu = QMenu(btn)
        self._lang_actions = {}
        for lang in available_languages():
            act = QAction(_language_label(lang), self)
            act.setCheckable(True)
            act.triggered.connect(lambda checked, lang_=lang: self._switch_language(lang_))
            menu.addAction(act)
            self._lang_actions[lang] = act
        btn.setMenu(menu)
        return btn

    def _build_theme_button(self) -> QToolButton:
        btn = QToolButton()
        btn.setObjectName("btn_pref")
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        btn.setToolTip(_("tooltip_theme"))
        menu = QMenu(btn)
        self._theme_actions = {
            False: menu.addAction(_("theme_mode_light")),
            True: menu.addAction(_("theme_mode_dark")),
        }
        for is_dark, act in self._theme_actions.items():
            act.setCheckable(True)
            act.triggered.connect(lambda checked, dark_=is_dark: self._set_dark_theme(dark_))
        btn.setMenu(menu)
        return btn

    def _refresh_pref_buttons(self):
        """同步语言 / 主题按钮的文案与勾选态。"""
        lang = get_language()
        self.btn_language.setText(_language_label(lang))
        for code, act in self._lang_actions.items():
            act.setText(_language_label(code))
            act.setChecked(code == lang)

        app = QApplication.instance()
        dark = bool(app.property("maxTic-dark")) if app is not None else False
        self.btn_theme.setText(
            ("☾ " if dark else "☀ ") + (_("theme_mode_dark") if dark else _("theme_mode_light"))
        )
        for is_dark, act in self._theme_actions.items():
            act.setChecked(is_dark == dark)

    def _build_cli_preview(self) -> QWidget:
        """CLI 命令实时预览框（只读，便于复现）。"""
        box = QGroupBox(_("cli_preview"))
        bl = QVBoxLayout(box)
        bl.setContentsMargins(8, 8, 8, 8)
        self.cli_preview_edit = QPlainTextEdit()
        self.cli_preview_edit.setObjectName("cliPreview")
        self.cli_preview_edit.setReadOnly(True)
        self.cli_preview_edit.setMinimumHeight(M.CLI_PREVIEW_H)
        self.cli_preview_edit.setMaximumHeight(M.CLI_PREVIEW_H)
        self.cli_preview_edit.setPlaceholderText(_("cli_preview_hint"))
        self.cli_preview_edit.setFont(M.font(M.FONT_MONO_PT, mono=True))
        bl.addWidget(self.cli_preview_edit)
        return box

    def _update_cli_preview(self):
        params = self._collect_all_params_unsafe()
        # 尚未选择物种树时显示占位提示，避免出现 maxtic-next "" 的半成品命令
        if not params.get("species_tree_path"):
            self.cli_preview_edit.setPlainText("")
            return
        try:
            cmd = params_to_cli_command(params)
        except Exception:
            cmd = ""
        self.cli_preview_edit.setPlainText(cmd)

    # ------------------------------------------------------------------
    # 预设 / 重置默认
    # ------------------------------------------------------------------
    def _apply_preset(self, idx: int):
        if idx < 1 or idx > 3:
            return
        # 按索引映射，避免依赖随语言变化的下拉项文案
        key = {1: "quick", 2: "standard", 3: "strict"}[idx]
        vals = _PRESETS[key]
        self.input_panel.set_values(vals)
        self.advanced_panel.set_values({k: v for k, v in vals.items() if k in _ADV_ONLY_KEYS})
        self._update_cli_preview()
        # 回到占位，避免二次误触
        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentIndex(0)
        self.preset_combo.blockSignals(False)

    def _reset_defaults(self):
        from .params import _default_params

        d = _default_params()
        self.input_panel.set_values(d)
        self.advanced_panel.set_values(d)
        self._update_cli_preview()

    def _build_menus(self):
        menubar = self.menuBar()

        # ---- 文件 ----
        self._menu_file = menubar.addMenu(_("menu_file"))
        self.action_open_config = QAction(_("action_open_config"), self)
        self.action_open_config.setShortcut(QKeySequence("Ctrl+O"))
        self.action_open_config.triggered.connect(self._open_config)
        self._menu_file.addAction(self.action_open_config)

        self.action_save_config = QAction(_("action_save_config"), self)
        self.action_save_config.setShortcut(QKeySequence("Ctrl+S"))
        self.action_save_config.triggered.connect(self._save_config)
        self._menu_file.addAction(self.action_save_config)

        self._menu_file.addSeparator()
        self.action_exit = QAction(_("action_exit"), self)
        self.action_exit.setShortcut(QKeySequence("Ctrl+Q"))
        self.action_exit.triggered.connect(self.close)
        self._menu_file.addAction(self.action_exit)

        # ---- 运行 ----
        self._menu_run = menubar.addMenu(_("menu_run"))
        self.action_start = QAction(_("action_start"), self)
        self.action_start.setShortcut(QKeySequence("Ctrl+R"))
        self.action_start.triggered.connect(self._on_run)
        self._menu_run.addAction(self.action_start)

        self.action_cancel = QAction(_("action_cancel"), self)
        self.action_cancel.triggered.connect(self._on_cancel)
        self._menu_run.addAction(self.action_cancel)

        self._menu_run.addSeparator()
        self.action_demo = QAction(_("action_demo"), self)
        self.action_demo.triggered.connect(self._load_demo)
        self._menu_run.addAction(self.action_demo)

        # ---- 视图 ----
        self._menu_view = menubar.addMenu(_("menu_view"))
        self.action_toggle_log = QAction(_("action_toggle_log"), self)
        self.action_toggle_log.setCheckable(True)
        self.action_toggle_log.setChecked(True)
        self.action_toggle_log.toggled.connect(self._toggle_log)
        self._menu_view.addAction(self.action_toggle_log)

        self.action_reset_layout = QAction(_("action_reset_layout"), self)
        self.action_reset_layout.triggered.connect(self._reset_layout)
        self._menu_view.addAction(self.action_reset_layout)

        # ---- 设置 ----
        self._menu_settings = menubar.addMenu(_("menu_settings"))
        self._lang_menu = self._menu_settings.addMenu(_("action_language"))
        self._lang_menu_actions = {}
        for lang in available_languages():
            action = QAction(_language_label(lang), self)
            action.setCheckable(True)
            action.setChecked(get_language() == lang)
            action.triggered.connect(lambda checked, lang_=lang: self._switch_language(lang_))
            self._lang_menu.addAction(action)
            self._lang_menu_actions[lang] = action

        # 深色主题切换
        theme_action = QAction(_("action_dark_theme"), self)
        theme_action.setCheckable(True)
        app = QApplication.instance()
        theme_action.setChecked(bool(app.property("maxTic-dark")) if app else False)
        theme_action.toggled.connect(self._toggle_dark_theme)
        self._menu_settings.addAction(theme_action)
        self.theme_action = theme_action

        # ---- 帮助 ----
        self._menu_help = menubar.addMenu(_("menu_help"))
        self.action_about = QAction(_("action_about"), self)
        self.action_about.triggered.connect(self._show_about)
        self._menu_help.addAction(self.action_about)

        self.action_cli_docs = QAction(_("action_cli_docs"), self)
        self.action_cli_docs.triggered.connect(self._open_cli_docs)
        self._menu_help.addAction(self.action_cli_docs)

        self.action_check_update = QAction(_("action_check_update"), self)
        self.action_check_update.triggered.connect(self._check_update)
        self._menu_help.addAction(self.action_check_update)

    def _retranslate_menus(self):
        """只刷新文案与勾选态，**不重建**菜单。

        ：旧实现每次切语言都 ``menuBar().clear()`` + ``_build_menus()``：
        (1) 旧 QAction 以 ``self`` 为父对象继续存活 → 两次切换后 73 个 QAction、
        ``Ctrl+R/S/O/Q`` 各 3 份，内存只增不减；(2) 新建的「开始」默认可用，
        运行中切语言就把入口重新打开（见 :meth:`_on_run` 的重入保护）。
        """
        self._menu_file.setTitle(_("menu_file"))
        self._menu_run.setTitle(_("menu_run"))
        self._menu_view.setTitle(_("menu_view"))
        self._menu_settings.setTitle(_("menu_settings"))
        self._menu_help.setTitle(_("menu_help"))
        self._lang_menu.setTitle(_("action_language"))

        self.action_open_config.setText(_("action_open_config"))
        self.action_save_config.setText(_("action_save_config"))
        self.action_exit.setText(_("action_exit"))
        self.action_start.setText(_("action_start"))
        self.action_cancel.setText(_("action_cancel"))
        self.action_demo.setText(_("action_demo"))
        self.action_toggle_log.setText(_("action_toggle_log"))
        self.action_reset_layout.setText(_("action_reset_layout"))
        self.theme_action.setText(_("action_dark_theme"))
        self.action_about.setText(_("action_about"))
        self.action_cli_docs.setText(_("action_cli_docs"))
        self.action_check_update.setText(_("action_check_update"))

        for code, act in self._lang_menu_actions.items():
            act.setText(_language_label(code))
            act.setChecked(code == get_language())
        # 勾选态跟着真实可见性走，避免"日志已隐藏、菜单却打勾"。
        # 用 isHidden() 而不是 isVisible()：窗口本身没显示时 isVisible() 恒为假，
        # 会把"用户没有隐藏日志"误判成隐藏。
        self.action_toggle_log.blockSignals(True)
        self.action_toggle_log.setChecked(not self.log_panel.isHidden())
        self.action_toggle_log.blockSignals(False)
        app = QApplication.instance()
        self.theme_action.blockSignals(True)
        self.theme_action.setChecked(bool(app.property("maxTic-dark")) if app else False)
        self.theme_action.blockSignals(False)

    def _build_statusbar(self):
        self.setStatusBar(QStatusBar())

    # ------------------------------------------------------------------
    # 运行控制
    # ------------------------------------------------------------------
    def _collect_all_params(self) -> dict:
        """从所有面板收集参数。"""
        ip = self.input_panel
        ap = self.advanced_panel
        return collect_params(
            species_tree=ip.species_tree,
            constraints=ip.constraints,
            seed=ip.seed,
            local_search=ip.local_search,
            temperature=ip.temperature,
            random_type=ip.random_type,
            min_transfer_distance=ip.min_transfer_distance,
            threshold_constraints=ip.threshold_constraints,
            random_trees=ip.random_trees,
            output_prefix=ip.output_prefix,
            # ALE
            from_ale=ap.from_ale,
            ale_min_support=ap.ale_min_support_val,
            ale_min_family_size=ap.ale_min_family_size_val,
            ale_cache_dir=ap.ale_cache_dir_val,
            ale_source=ap.ale_source_val,
            ale_parallel=ap.ale_parallel_val,
            # 上游适配器（工具选择 + 诊断阈值）
            from_tool=ap.from_tool_val,
            artra_transfer_kind=ap.artra_transfer_kind_val,
            adapter_min_endpoint_hit_rate=ap.adapter_min_endpoint_hit_rate_val,
            adapter_quiet=ap.adapter_quiet_val,
            # pruning
            target_clade=ap.target_clade_val,
            target_clade_ancestor_map=ap.ancestor_map_val,
            # run mode
            dry_run=ap.dry_run_val,
            generate_html_report=ap.generate_html_report_val,
            # mcmc
            mcmc=ap.mcmc_val,
            mcmc_iters=ap.mcmc_iters_val,
            mcmc_temperature=ap.mcmc_temperature_val,
            # performance
            incremental=ap.incremental_val,
            checkpoint_path=ap.checkpoint_path_val,
            checkpoint_interval=ap.checkpoint_interval_val,
            # two-phase
            constraints_out=ap.constraints_out_val,
            # output
            output_style=ap.output_style_val,
            # 覆盖既有产物（核心 --force）
            force=ap.force_val,
        )

    def _on_run(self):
        """点击运行。"""
        # ：重入保护。运行中再次触发（工具栏「运行」、菜单「开始」、Ctrl+R）必须
        # 被忽略。旧实现没有这道闸，运行中切一次语言（菜单被重建、「开始」重新
        # 可用）就能启动第二个 RunEngine：self._engine 被覆盖 → 取消只作用于新
        # 引擎，关窗只等新引擎 → 旧 QThread 析构时进程 SIGABRT。
        if self._is_running():
            self.statusBar().showMessage(_("run_already_running"), 5000)
            return
        # 先刷新红框态，让错误输入在弹窗之外也有视觉定位
        self.input_panel.validate()
        try:
            params = self._collect_all_params()
        except ValidationError as e:
            # 错误消息可能是 i18n key（如 "err_no_species_tree"）或 "key:arg" 格式
            parts = str(e).split(":", 1)
            if len(parts) == 2:
                msg = _(parts[0]).format(parts[1])
            else:
                msg = _(parts[0])
            QMessageBox.warning(self, _("app_title"), msg)
            return

        # ：产物覆盖确认。核心的覆盖守卫是 --force 语义，Studio 过去既没有
        # 该开关也不提示，于是"同前缀第二次运行"（尤其是重启 Studio 之后）
        # 只会拿到 FileExistsError。dry-run 不写三件套产物，但仍会写
        # -o/--constraints-out，故该路径照旧参与确认。
        existing = existing_output_files(params, include_products=not params.get("dry_run"))
        if existing and not params.get("force"):
            reply = QMessageBox.question(
                self,
                _("app_title"),
                _("confirm_overwrite_outputs").format("\n".join(existing)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            params["force"] = True
            # 同步控件：本次运行参数与 CLI 预览必须与实际调用一致
            self.advanced_panel.set_values({"force": True})

        # 切换 UI 状态
        self._set_running(True)
        self.log_panel.clear_log()
        self.result_panel.clear_results()

        # 启动线程
        self._engine = RunEngine(params, parent=self)
        self._engine.log_message.connect(self.log_panel.append_line)
        self._engine.stage_changed.connect(self._update_stage)
        self._engine.finished_ok.connect(self._on_finished_ok)
        self._engine.finished_err.connect(self._on_finished_err)
        self._engine.cancelled.connect(self._on_cancelled)
        # ：QThread.finished 在 run() 返回后发出（此时 isRunning() 必为 False），
        # 用它兜底"挂起的关窗请求"，避免终态信号与线程结束的时序差异导致窗口不关。
        self._engine.finished.connect(self._on_engine_finished)
        self._engine.start()

    def _is_running(self) -> bool:
        """当前是否有引擎在跑（取消/重入/关窗判定共用同一份事实）。"""
        return bool(self._engine is not None and self._engine.isRunning())

    def _set_status(self, *keys: str):
        """按 i18n key 记状态，切语言时可原样重渲染（不丢「完成/出错」）。"""
        self._status_keys = tuple(keys)
        self.status_label.setText(" → ".join(_(k) for k in keys))

    def _update_stage(self, key: str):
        text = _(key) if key in _STAGE_KEYS else key
        self.stage_label.setText(text)
        self.stage_label.setVisible(bool(key))

    def _on_cancel(self):
        if self._engine and self._engine.isRunning():
            reply = QMessageBox.question(
                self,
                _("app_title"),
                _("confirm_cancel"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                self._engine.cancel()
                self._set_status("status_running", "status_cancelled")

    def _on_finished_ok(self, result, elapsed: float):
        self._set_running(False)
        self._set_status("status_done")
        self.result_panel.update_result(result, elapsed=elapsed)
        self._close_if_pending()

    def _on_finished_err(self, msg):
        self._set_running(False)
        self._set_status("status_error")
        self.result_panel.show_error(_("error_card_text"))
        self.log_panel.append_line(f"ERROR: {msg}")
        QMessageBox.critical(self, _("app_title"), msg)
        self._close_if_pending()

    def _on_cancelled(self):
        self._set_running(False)
        self._set_status("status_cancelled")
        self._close_if_pending()

    def _set_running(self, running: bool):
        self.btn_run.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        self.action_start.setEnabled(not running)
        # 无确定进度 → 用 indeterminate 动画（进度条转圈）
        self.progress_bar.setRange(0, 0 if running else 100)
        self.progress_bar.setVisible(running)
        if not running:
            self.progress_bar.setValue(0)
            self.stage_label.setVisible(False)
            self._set_status("status_ready")

    # ------------------------------------------------------------------
    # 配置导入导出
    # ------------------------------------------------------------------
    def _save_config(self):
        try:
            params = self._collect_all_params()
        except ValidationError:
            params = self._collect_all_params_unsafe()

        path, _selected_filter = QFileDialog.getSaveFileName(
            self, _("dialog_save_config_title"), "maxtic-config.json", "JSON (*.json)"
        )
        if not path:
            return
        # 配置文件写入加异常兜底
        try:
            data = params_to_json(params)
            # ：还没选物种树时不写 _cli_command —— 否则会落下一行
            # `maxtic-next ""` 的半成品命令（与实时预览的空态守卫同一口径）。
            if params.get("species_tree_path"):
                data["_cli_command"] = params_to_cli_command(params)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except (OSError, TypeError, ValueError) as exc:
            QMessageBox.critical(self, _("app_title"), _("err_config_write").format(exc))

    def _collect_all_params_unsafe(self) -> dict:
        """与 ``_collect_all_params`` 类似但不校验（用于保存半成品配置）。"""
        ip = self.input_panel
        ap = self.advanced_panel
        params = {
            "species_tree_path": ip.species_tree,
            "constraints_path": ip.constraints if ip.constraints else [],
            "seed": ip.seed,
            "local_search": ip.local_search,
            "temperature": ip.temperature,
            "random_type": ip.random_type,
            "min_transfer_distance": ip.min_transfer_distance,
            "threshold_constraints": ip.threshold_constraints,
            "random_trees": ip.random_trees,
            "output_prefix": ip.output_prefix.strip() or None,
            "from_ale": ap.from_ale,
            "ale_min_support": ap.ale_min_support_val,
            "ale_min_family_size": ap.ale_min_family_size_val,
            "ale_cache_dir": ap.ale_cache_dir_val.strip() or None,
            "ale_source": ap.ale_source_val,
            "ale_parallel": ap.ale_parallel_val,
            "from_tool": ap.from_tool_val,
            "artra_transfer_kind": ap.artra_transfer_kind_val,
            "adapter_min_endpoint_hit_rate": ap.adapter_min_endpoint_hit_rate_val,
            "adapter_quiet": ap.adapter_quiet_val,
            "target_clade": ap.target_clade_val.strip() or None,
            "ancestor_map": ap.ancestor_map_val,
            "dry_run": ap.dry_run_val,
            "html_report": ap.generate_html_report_val,
            "mcmc": ap.mcmc_val,
            "mcmc_iters": ap.mcmc_iters_val,
            "mcmc_temperature": ap.mcmc_temperature_val,
            "incremental": ap.incremental_val,
            "checkpoint_path": ap.checkpoint_path_val.strip() or None,
            "checkpoint_interval": ap.checkpoint_interval_val,
            "constraints_out": ap.constraints_out_val.strip() or None,
            "output_style": ap.output_style_val,
            "force": ap.force_val,
        }
        return params

    def _open_config(self):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self, _("dialog_open_config_title"), "", "JSON (*.json)"
        )
        if not path:
            return
        # 配置文件读取加异常兜底
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            QMessageBox.critical(self, _("app_title"), _("err_config_read").format(exc))
            return
        # ：顶层必须是对象。旧实现直接 data.pop(...)，顶层是数组时抛
        # AttributeError，弹不出任何提示。
        if not isinstance(data, dict):
            QMessageBox.critical(self, _("app_title"), _("err_config_not_object"))
            return
        data.pop("_cli_command", None)
        # ：先校验、后应用。旧实现把 JSON 值直接塞进 QSpinBox：
        # {"seed": "abc"} 抛未捕获 TypeError、{"seed": 999999999999} 抛
        # OverflowError、{"threshold_constraints": 5} 被静默钳制成 1.0，
        # 三种都是"界面半加载 + 没有任何提示"。
        try:
            params = json_to_params(data)
            validate_config_params(params)
        except ValidationError as exc:
            QMessageBox.critical(self, _("app_title"), _("err_config_bad_value").format(exc))
            return
        except (TypeError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, _("app_title"), _("err_config_read").format(exc))
            return
        try:
            self.input_panel.set_values(params)
            self.advanced_panel.set_values(params)
        except (TypeError, ValueError, OverflowError) as exc:
            QMessageBox.critical(self, _("app_title"), _("err_config_read").format(exc))

    # ------------------------------------------------------------------
    # 演示数据
    # ------------------------------------------------------------------
    def _load_demo(self):
        """加载 examples/ 示例数据。"""
        tree = _EXAMPLE_TREE
        cons = _EXAMPLE_CONSTRAINTS
        if not os.path.isfile(tree) or not os.path.isfile(cons):
            # 使用 i18n key 替代硬编码英文
            QMessageBox.warning(self, _("app_title"), _("err_demo_missing").format(tree, cons))
            return
        self.input_panel.tree_edit.setText(tree)
        self.input_panel.cons_list.clear()
        self.input_panel.cons_list.addItem(cons)
        # 长文案进底部状态栏：工具条状态标签只放短词，避免把工具条挤变形
        self.statusBar().showMessage(_("demo_loaded").format(tree, cons), 10000)
        self._set_status("status_ready")

    # ------------------------------------------------------------------
    # 视图
    # ------------------------------------------------------------------
    def _toggle_log(self, visible: bool):
        self.log_panel.setVisible(visible)

    def _reset_layout(self):
        # 与初始分割比例保持一致（上面板区 / 日志区，左栏 / 右栏）
        self.main_splitter.setSizes([600, 200])
        self.top_splitter.setSizes([480, 720])

    # ------------------------------------------------------------------
    # 语言切换（即时刷新）
    # ------------------------------------------------------------------
    def _switch_language(self, lang: str):
        if lang == get_language():
            return
        set_language(lang)
        self._settings.setValue("language", lang)
        self._apply_language()

    def _toggle_language(self):
        """在已支持的语言间循环（快捷键用）。"""
        langs = available_languages()
        if len(langs) < 2:
            return
        nxt = langs[(langs.index(get_language()) + 1) % len(langs)]
        self._switch_language(nxt)

    def _apply_language(self):
        """切语言后即时刷新全部控件与菜单，不弹「请重启」对话框。"""
        self.setWindowTitle(_("app_title"))
        # 工具条
        self.btn_run.setText(_("button_run"))
        self.btn_cancel.setText(_("button_cancel_run"))
        self.lbl_preset.setText(_("preset") + ":")
        for i, key in enumerate(
            ["preset_placeholder", "preset_quick", "preset_standard", "preset_strict"]
        ):
            self.preset_combo.setItemText(i, _(key))
        self.btn_reset.setText(_("button_reset_default"))
        self.btn_language.setToolTip(_("tooltip_language"))
        self.btn_theme.setToolTip(_("tooltip_theme"))
        # ：状态标签按记录的语义键重渲染，而不是一律重置为「就绪」——
        # 旧实现在「完成 / 出错 / 已取消」之后切语言会把结论抹掉。
        self._set_status(*self._status_keys)
        # CLI 预览组标题
        box = self.cli_preview_edit.parentWidget()
        while box is not None and not isinstance(box, QGroupBox):
            box = box.parentWidget()
        if box is not None:
            box.setTitle(_("cli_preview"))
            self.cli_preview_edit.setPlaceholderText(_("cli_preview_hint"))
        # 左侧单 Tab 标题
        for idx, key in self._left_tab_keys.items():
            self.left_tabs.setTabText(idx, _(key))
        # 各面板
        self.input_panel.retranslate()
        self.advanced_panel.retranslate()
        self.log_panel.retranslate()
        self.result_panel.retranslate()
        # 菜单只刷新文案（不重建，见 _retranslate_menus 的说明）
        self._retranslate_menus()
        self._refresh_pref_buttons()
        # 菜单不再重建，但按钮/动作的**可用态**必须跟着真实运行态走：
        # 运行中切语言不得把「开始」重新打开（否则可并发两个 RunEngine）
        running = self._is_running()
        self.btn_run.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        self.action_start.setEnabled(not running)
        # 文案长度随语言变化，重新量一次最小高度，避免换语言后又挤上
        M.enforce_metrics(self)
        self._sync_minimum_width()
        self._update_cli_preview()

    def _sync_minimum_width(self):
        """让窗口最小宽度跟随当前字体与语言下的布局最小宽度。

        字体宽度因平台而异（Windows 的 Segoe UI 明显偏宽），英文文案也更长；
        若窗口仍被拖窄，Qt 会把超出可用宽度的控件压到重叠。把布局的最小需求
        明确设为窗口最小宽度后，空间不足时窗口拒绝缩窄，而不是裁字/压字。
        """
        central = self.centralWidget()
        if central is None:
            return
        self.setMinimumWidth(central.minimumSizeHint().width())

    # ------------------------------------------------------------------
    # 亮 / 暗主题切换
    # ------------------------------------------------------------------
    def _set_dark_theme(self, dark: bool):
        from .theme import apply_theme

        app = QApplication.instance()
        if app is None:
            return
        if bool(app.property("maxTic-dark")) == dark:
            return
        apply_theme(app, dark)
        self._settings.setValue("theme_dark", dark)
        if getattr(self, "theme_action", None) is not None:
            self.theme_action.setChecked(dark)
        self._refresh_pref_buttons()
        # 图表配色取自主题令牌，切换后需重绘才能跟上新主题
        self.result_panel.on_theme_changed()

    def _toggle_dark_theme(self, dark: bool):
        """菜单项（checkable）入口。"""
        self._set_dark_theme(dark)

    # ------------------------------------------------------------------
    # 帮助
    # ------------------------------------------------------------------
    def _show_about(self):
        from maxtic_next import __version__ as core_version
        from . import __version__ as studio_version

        msg = _("dialog_about_text").format(studio_version, core_version)
        QMessageBox.about(self, _("dialog_about_title"), msg)

    def _open_cli_docs(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl("https://github.com/ZengZichao/MaxTiC-Next"))

    def _check_update(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl("https://github.com/ZengZichao/MaxTiC-Next/releases"))

    # ------------------------------------------------------------------
    # 关闭事件
    # ------------------------------------------------------------------
    # 关窗等待子线程收尾的时长（毫秒）。超时后**只允许继续等待**，绝不强杀。
    _CLOSE_WAIT_MS = 5000

    def closeEvent(self, event):
        self._save_settings()
        if not self._is_running():
            event.accept()
            return
        # ：U-02 方案 A。旧实现在 ``wait`` 超时后调用 ``QThread.terminate()``：
        # 线程若停在 ``guard_global_stdout`` 的 ``with`` 块里被强杀，``finally``
        # 不会执行 → 进程级 ``STDOUT_LOCK`` 永久不释放（``threading.Lock`` 不能跨线程
        # 释放）、``sys.stdout`` 仍指向已死任务的流；检查点/缓存写入也可能被截断。
        # 现在只做**协作式**取消 + 有限等待，超时也不强杀：窗口保持打开，
        # 任务结束（正常/出错/取消）后由 :meth:`_close_if_pending` 自动关闭。
        self._engine.requestInterruption()
        self._engine.cancel()
        if self._engine.wait(self._CLOSE_WAIT_MS):
            event.accept()
            return
        # 仍未结束：对话框只提供「继续等待」，不提供任何会终止线程的选项
        box = QMessageBox(self)
        box.setWindowTitle(_("app_title"))
        box.setText(_("task_still_running"))
        box.setInformativeText(_("task_still_running_hint"))
        keep = box.addButton(_("button_keep_waiting"), QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(keep)
        box.setEscapeButton(keep)
        box.exec()
        event.ignore()
        self._close_when_finished = True
        # 对话框期间任务可能已经结束（终态信号经事件循环送达），直接收尾
        if not self._is_running():
            self._close_when_finished = False
            self.close()

    def _close_if_pending(self):
        """已请求关窗且线程已结束 → 现在真正关闭（U-02 方案 A 的收尾步骤）。"""
        if self._close_when_finished and not self._is_running():
            self._close_when_finished = False
            self.close()

    def _on_engine_finished(self):
        """``QThread.finished``：线程真正退出后的兜底收尾（见 :meth:`_on_run`）。"""
        self._close_if_pending()
