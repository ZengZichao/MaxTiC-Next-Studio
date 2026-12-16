"""结果面板：指标卡概览层 + 排名表 + matplotlib 条形图 + 空/错误态 + 报告按钮。

面板结构：
- 顶部 4 张指标卡（排名数 / 信息性 / 冲突 / 用时）——概览层；
- 四态：空状态引导 / 加载 / 成功 / 错误卡；
- 图表主题化（rcParams）+ 色盲友好（深青绿=信息性 / 浅青绿=非信息性）+ 图例 + 排名标注；
- 表↔图联动：点击表行高亮图中对应条。

排名表优先用内存 ``Result.best_order`` + informative 信息；报告走系统浏览器。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
    QGroupBox,
    QHeaderView,
)

from ..i18n import _
from .. import metrics as M
from ..results_view import RankingTableModel

# matplotlib QtAgg 后端（延迟 import 避免无 matplotlib 时 GUI 无法启动）
_MplCanvas = None
_FigureCanvas = None


def _mono_font() -> QFont:
    """跨平台等宽字体（dry-run 预检文本用）。"""
    return M.font(M.FONT_MONO_PT, mono=True)


def _ensure_matplotlib():
    """延迟初始化 matplotlib QtAgg 后端。"""
    global _MplCanvas, _FigureCanvas
    if _MplCanvas is not None:
        return
    import matplotlib

    matplotlib.use("QtAgg")
    import matplotlib as mpl

    # 图表字体对齐 UI 字体且具备 CJK 能力。
    mpl.rcParams["font.family"] = "sans-serif"
    mpl.rcParams["font.sans-serif"] = [
        "PingFang SC",
        "Microsoft YaHei",
        "Noto Sans CJK SC",
        "Hiragino Sans GB",
        "Arial Unicode MS",
        "Heiti SC",
        "DejaVu Sans",
    ]
    mpl.rcParams["axes.unicode_minus"] = False
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure

    _FigureCanvas = FigureCanvas
    _MplCanvas = Figure


def _chart_theme():
    """从主题令牌取图表配色，避免图与主体"两张皮"。"""
    app = QApplication.instance()
    tokens = app.property("maxTic-tokens") if app is not None else None
    if not isinstance(tokens, dict):
        tokens = {}
    return {
        "info": tokens.get("primary", "#0F6E56"),
        "plain": tokens.get("primary_100", "#9FE1CB"),
        "surface": tokens.get("surface", "#FFFFFF"),
        "text": tokens.get("text_1", "#2C2C2A"),
        "muted": tokens.get("text_2", "#6B7280"),
        "border": tokens.get("border", "#E5E7EB"),
        "bg": tokens.get("bg", "#F7F8FA"),
    }


class _MetricCard(QFrame):
    """单张指标卡：大数值 + 小标题（配色统一走 QSS #metricCard/#metricTitle）。"""

    def __init__(self, title_key: str, value: QLabel, parent=None):
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.title_key = title_key
        self.value_label = value
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(2)
        self.title_label = QLabel(_(title_key))
        self.title_label.setObjectName("metricTitle")
        lay.addWidget(self.value_label, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.title_label, 0, Qt.AlignmentFlag.AlignCenter)

    def retranslate(self):
        self.title_label.setText(_(self.title_key))


class _ChartWidget(QWidget):
    """matplotlib 条形图容器（延迟初始化 + 主题化 + 表图联动点亮）。

    matplotlib 缺失时优雅降级为文字提示，不影响表格查看与导出。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._canvas = None
        self._unavailable = False

    def ensure_canvas(self) -> bool:
        """初始化画布；matplotlib 不可用时返回 False 并显示提示。"""
        if self._unavailable:
            return False
        if self._canvas is not None:
            return True
        try:
            _ensure_matplotlib()
        except Exception as exc:  # ImportError 或后端初始化失败
            self._unavailable = True
            hint = QLabel(_("chart_unavailable") + f"\n({type(exc).__name__})")
            hint.setObjectName("emptyGuide")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setWordWrap(True)
            layout = self.layout()
            if layout is not None:  # 未装布局时不该在渲染图表的路上崩掉
                layout.addWidget(hint)
            return False
        # _ensure_matplotlib() 成功即注入两个类；这里显式取局部变量让类型收窄可见
        canvas_cls, figure_cls = _MplCanvas, _FigureCanvas
        if canvas_cls is None or figure_cls is None:  # 理论不可达，防御式处理
            self._unavailable = True
            return False
        fig = canvas_cls(figsize=(6, 4))
        self._canvas = figure_cls(fig)
        layout = self.layout()
        if layout is not None:
            layout.addWidget(self._canvas)
        return True

    def update_chart(self, node_scores=None, highlight_label: Optional[str] = None):
        """更新条形图。

        Args:
            node_scores: ``(node_label, score, is_informative)`` 列表，按排名顺序。
            highlight_label: 需要点亮的节点标签（来自表格当前选中行）。
        """
        if not self.ensure_canvas():
            return
        fig = self._canvas.figure
        fig.clear()
        ax = fig.add_subplot(111)
        theme = _chart_theme()
        fig.set_facecolor(theme["surface"])

        if not node_scores:
            ax.text(0.5, 0.5, _("no_results"), ha="center", va="center", transform=ax.transAxes)
            self._canvas.draw()
            return

        labels = []
        scores = []
        infos = []
        for i, (label, score, info) in enumerate(node_scores):
            labels.append(f"{i + 1}  {label}")  # 排名标注
            scores.append(score)
            infos.append(info)

        colors = [theme["info"] if info else theme["plain"] for info in infos]
        alphas = [
            0.35 if (highlight_label is not None and node_scores[i][0] != highlight_label) else 1.0
            for i in range(len(node_scores))
        ]
        bars = ax.barh(range(len(labels)), scores, color=colors, edgecolor="none")

        # 联动：选中条加粗描边
        for i, bar in enumerate(bars):
            bar.set_alpha(alphas[i])
            if highlight_label is not None and node_scores[i][0] == highlight_label:
                bar.set_edgecolor(theme["info"])
                bar.set_linewidth(2.0)

        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels)
        ax.invert_yaxis()  # 第 0 位在顶部
        ax.set_xlabel(_("chart_axis_score"))
        ax.set_title(_("chart_title"))
        ax.set_facecolor(theme["bg"])
        ax.tick_params(colors=theme["muted"])
        for spine in ax.spines.values():
            spine.set_color(theme["border"])
        ax.title.set_color(theme["text"])
        ax.xaxis.label.set_color(theme["text"])

        # 竖向参考网格 + 条端数值标注：不看坐标轴也能直接读出每个节点的幅度，
        # 这是旧图"只有条形没有数字"导致难读的主因
        ax.xaxis.grid(True, color=theme["border"], linestyle=":", linewidth=0.6)
        ax.set_axisbelow(True)
        # 0 值节点也标 "0"，避免"没有条的节点"被误读成缺数据
        ax.bar_label(
            bars,
            fmt="%.4g",
            padding=3,
            fontsize=8,
            color=theme["muted"],
        )
        # 右侧留出数值标注的空间
        xmax = max(scores) if scores else 1.0
        ax.set_xlim(0, max(xmax * 1.12, xmax + 1e-9))

        # 色盲友好图例（深青绿 / 浅青绿 + 文字）
        from matplotlib.patches import Patch

        handles = [
            Patch(facecolor=theme["info"], label=_("legend_informative")),
            Patch(facecolor=theme["plain"], label=_("legend_non_informative")),
        ]
        ax.legend(
            handles=handles, loc="lower right", frameon=False, fontsize=9, labelcolor=theme["muted"]
        )

        fig.tight_layout()
        self._canvas.draw()

    def save_figure(self, path: str) -> bool:
        """保存图表到文件（PNG / PDF 等，按扩展名）。

        返回 ``False`` 表示**没有可保存的图表**（matplotlib 不可用 / 画布未建立），
        调用方必须据此提示用户，而不是静默不产出文件。
        """
        if self._canvas is None:
            return False
        self._canvas.figure.savefig(path, dpi=150)
        return True

    @property
    def available(self) -> bool:
        """图表是否可用（matplotlib 导入与后端初始化都成功）。"""
        return not self._unavailable


class ResultPanel(QWidget):
    """结果面板：指标卡 + 表格 + 图 + 报告按钮 + 空/错误态。"""

    # 面板状态：empty（运行前引导）/ results（结果）/ dry（预检报告）/ error（错误卡）
    _MODE_EMPTY, _MODE_RESULTS, _MODE_DRY, _MODE_ERROR = "empty", "results", "dry", "error"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._result = None
        self._elapsed = None
        self._mode = self._MODE_EMPTY
        self._error_text = ""
        # 用户是否亲手调过列宽：调过之后 auto-fit 必须让位，否则下一次视口
        # resize（或任何间接触发的 _fit_node_column）会把拖出来的宽度改回去
        self._manual_columns = False
        self._build_ui()
        self._wire_links()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        group = QGroupBox(_("group_results"))
        glayout = QVBoxLayout(group)
        glayout.setSpacing(6)

        # ---- 概览层：4 张指标卡 ----
        self._metric_cards = {}
        metrics_row = QHBoxLayout()
        self.metrics_row = metrics_row
        metrics_row.setSpacing(8)
        for key in ("metric_ranked", "metric_informative", "metric_conflicts", "metric_time"):
            value = QLabel("–")
            value.setObjectName("metricValue")
            card = _MetricCard(key, value)
            card.setMinimumHeight(M.METRIC_CARD_H)
            self._metric_cards[key] = card
            metrics_row.addWidget(card, 1)
        metrics_w = QWidget()
        metrics_w.setLayout(metrics_row)
        glayout.addWidget(metrics_w)

        # ---- 空状态引导 ----
        self.placeholder = QLabel("")
        self.placeholder.setObjectName("emptyGuide")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setWordWrap(True)
        self._set_empty_guide()
        glayout.addWidget(self.placeholder, 1)

        # ---- 错误卡 ----
        self.error_label = QLabel("")
        self.error_label.setObjectName("errorBanner")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        glayout.addWidget(self.error_label)

        # ---- 标签页：表格 + 图 ----
        self.tabs = QTabWidget()
        self.table_view = QTableView()
        self.table_model = RankingTableModel()
        self.table_view.setModel(self.table_model)
        self.table_view.setSortingEnabled(False)  # 保持模型顺序与图一致
        self.table_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table_view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table_view.setAlternatingRowColors(True)
        # 行号表头与「排名」列重复；行高自适应并让节点标签列吃掉剩余宽度，
        # 消除表格右侧的整段空白
        self.table_view.verticalHeader().setVisible(False)
        header = self.table_view.horizontalHeader()
        # 全部列 Interactive：用户可以拖拽任意列的分隔线调整相对宽度。
        # 旧版把「排名 / Δ / 信息性」设成 ResizeToContents、「节点标签」设成 Stretch，
        # 这两种模式下 Qt 都禁止用户拖拽 —— 结果一列都拖不动。
        # 现在初值由 _fit_columns() 按内容分配，「节点标签」列吃掉剩余宽度由
        # _fit_node_column() 在视口变化时补足；两处都不改变 Interactive 模式，
        # 拖拽始终可用。
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(False)
        header.setSectionsClickable(True)
        header.setToolTip(_("table_hint"))
        header.setFixedHeight(30)

        # 表格页 = 表 + 一行 Δ 含义说明（列名本身只能给短语，语义放这里讲透）
        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(4)
        table_layout.addWidget(self.table_view, 1)
        self.table_hint_label = QLabel(_("table_hint"))
        self.table_hint_label.setObjectName("fieldHint")
        self.table_hint_label.setWordWrap(True)
        table_layout.addWidget(self.table_hint_label)
        self.tabs.addTab(table_page, _("tab_table"))

        self.chart_widget = _ChartWidget()
        # 图表页 = 图 + 一行读图说明
        chart_page = QWidget()
        chart_layout = QVBoxLayout(chart_page)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        chart_layout.setSpacing(4)
        chart_layout.addWidget(self.chart_widget, 1)
        self.chart_hint_label = QLabel(_("chart_hint"))
        self.chart_hint_label.setObjectName("fieldHint")
        self.chart_hint_label.setWordWrap(True)
        chart_layout.addWidget(self.chart_hint_label)
        self.tabs.addTab(chart_page, _("tab_chart"))
        self.tabs.setVisible(False)
        glayout.addWidget(self.tabs, 1)

        # ---- 按钮行：报告 一行，导出 一行 ----
        # 单行排 5 个按钮时，窄窗口下这一行的最小宽度超过结果区可用宽度，
        # 按钮会互相压字；拆两行后每行都能在自己的空间里放下。
        # 「用示例数据演示」不属于结果区动作，已移到左侧输入面板（见 input_panel）。
        self.btn_report = QPushButton(_("button_open_report"))
        self.btn_report.setEnabled(False)
        self.btn_report.clicked.connect(self._open_report)
        self.btn_csv = QPushButton(_("button_export_csv"))
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self._export_csv)
        self.btn_png = QPushButton(_("button_export_png"))
        self.btn_png.setEnabled(False)
        self.btn_png.clicked.connect(self._export_png)
        self.btn_pdf = QPushButton(_("button_export_pdf"))
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.clicked.connect(self._export_pdf)

        primary_row = QHBoxLayout()
        primary_row.setSpacing(M.FIELD_SPACING)
        primary_row.addWidget(self.btn_report)
        primary_row.addStretch()
        export_row = QHBoxLayout()
        export_row.setSpacing(M.FIELD_SPACING)
        export_row.addWidget(self.btn_csv)
        export_row.addWidget(self.btn_png)
        export_row.addWidget(self.btn_pdf)
        export_row.addStretch()
        for row in (primary_row, export_row):
            holder = QWidget()
            holder.setLayout(row)
            glayout.addWidget(holder)

        layout.addWidget(group)

        # 视口尺寸变化时把剩余宽度分给节点标签列（不影响手动拖拽的 Interactive 语义）
        self.table_view.viewport().installEventFilter(self)
        # 表头上的鼠标按下 = 用户开始拖列宽：此后停止 auto-fit
        self.table_view.horizontalHeader().installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self.table_view.viewport() and event.type() == QEvent.Type.Resize:
            self._fit_node_column()
        elif (
            obj is self.table_view.horizontalHeader()
            and event.type() == QEvent.Type.MouseButtonPress
        ):
            # 用户接手列宽控制权：不再被 resize / 新行数据自动改回
            self._manual_columns = True
        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------
    # 列宽
    # ------------------------------------------------------------------
    def _fit_columns(self) -> None:
        """按内容初始化各列宽度：内容列自适应，「节点标签」列吃掉剩余宽度。

        只在**新结果**到来时调用，因此顺带把"用户手动调过列宽"的标记复位
        （新数据 → 重新初始化一次列宽是合理的）。
        """
        self._manual_columns = False
        tv = self.table_view
        for col in (0, 2, 3, 4):
            tv.resizeColumnToContents(col)
        # 排名 / 信息性两列内容极窄，加一点内边距避免表头文字被裁
        tv.setColumnWidth(0, max(tv.columnWidth(0), 56))
        tv.setColumnWidth(4, max(tv.columnWidth(4), 64))
        self._fit_node_column()

    def _fit_node_column(self) -> None:
        """把表格视口的剩余宽度分给「节点标签」列（保持可拖拽）。"""
        if self._manual_columns:
            # 用户拖过列宽后，视口 resize 不得再改写它
            return
        tv = self.table_view
        fixed = sum(tv.columnWidth(c) for c in (0, 2, 3, 4))
        avail = tv.viewport().width() - fixed
        if avail >= 80:
            tv.setColumnWidth(1, avail)

    def _wire_links(self):
        # 表↔图联动：选中行 → 高亮图中对应条
        self.table_view.selectionModel().selectionChanged.connect(self._on_table_selected)

    def _on_table_selected(self, *_):
        selection = self.table_view.selectionModel().selectedRows()
        if not selection:
            return
        row = selection[0].row()
        label = self.table_model.label_at(row)
        # 只更新图表数据，不强制切换到图表页
        # 用户可用键盘方向键在表格中自由浏览，不会被弹到图表页
        self.chart_widget.update_chart(self.table_model.get_node_scores(), highlight_label=label)

    def _set_empty_guide(self):
        # ：空状态的字号/字体是设计令牌的一部分；dry-run 会把 placeholder
        # 临时改成 10pt 等宽用于显示预检报告，清空结果时必须恢复，否则「还没有
        # 结果」会永久停在等宽 10pt（旧实现只靠下一次切语言顺手改回来）。
        self.placeholder.setFont(M.font(M.FONT_PRIMARY_PT))
        self.placeholder.setText(_("empty_guide_title") + " " + _("empty_guide_steps"))

    def retranslate(self):
        group = self.placeholder.parentWidget()
        while group is not None and not isinstance(group, QGroupBox):
            group = group.parentWidget()
        if isinstance(group, QGroupBox):
            group.setTitle(_("group_results"))
        for card in self._metric_cards.values():
            card.retranslate()
        self.tabs.setTabText(0, _("tab_table"))
        self.tabs.setTabText(1, _("tab_chart"))
        self.table_hint_label.setText(_("table_hint"))
        self.chart_hint_label.setText(_("chart_hint"))
        self.table_view.horizontalHeader().setToolTip(_("table_hint"))
        # 列头文案随模型 headerData 变化，显式通知表头重取
        self.table_model.headerDataChanged.emit(
            Qt.Orientation.Horizontal, 0, self.table_model.columnCount() - 1
        )
        self.btn_report.setText(_("button_open_report"))
        self.btn_csv.setText(_("button_export_csv"))
        self.btn_png.setText(_("button_export_png"))
        self.btn_pdf.setText(_("button_export_pdf"))
        # 图表标题/图例语言刷新
        if self._mode == self._MODE_RESULTS:
            self.chart_widget.update_chart(self.table_model.get_node_scores())
        elif self._mode == self._MODE_EMPTY:
            self._set_empty_guide()
        elif self._mode == self._MODE_ERROR:
            self.error_label.setText(self._error_text + "\n" + _("error_card_hint"))
        # dry 模式下占位区显示的是预检报告原文，无需翻译，保持不动

    def on_theme_changed(self):
        """主题切换后重绘图表，使配色与新令牌一致。"""
        if self._mode == self._MODE_RESULTS:
            self.chart_widget.update_chart(self.table_model.get_node_scores())

    # ------------------------------------------------------------------
    # 状态切换
    # ------------------------------------------------------------------
    def show_empty(self):
        self._result = None
        self._mode = self._MODE_EMPTY
        self.tabs.setVisible(False)
        self.error_label.setVisible(False)
        self._set_empty_guide()
        self.placeholder.setVisible(True)
        self._reset_metrics()
        self._set_buttons(False)

    def show_error(self, text: str):
        self._result = None
        self._mode = self._MODE_ERROR
        self._error_text = text
        self.tabs.setVisible(False)
        self.placeholder.setVisible(False)
        # 配色统一走 QSS #errorBanner，随主题自动切换
        self.error_label.setText(text + "\n" + _("error_card_hint"))
        self.error_label.setVisible(True)
        self._reset_metrics()
        self._set_buttons(False)

    def clear_results(self) -> None:
        """清空结果面板（回到空状态）。"""
        self.table_model.beginResetModel()
        self.table_model._rows.clear()
        self.table_model.endResetModel()
        self.chart_widget.update_chart([])
        self.show_empty()

    def update_result(self, result, elapsed: Optional[float] = None) -> None:
        """用 ``Result`` 对象更新面板。

        Args:
            result: ``api.rank`` 返回的 ``Result``；
            elapsed: 运行耗时（秒），用于「用时」指标卡。
        """
        self._result = result
        self._elapsed = elapsed
        self.error_label.setVisible(False)
        self.placeholder.setVisible(False)
        self.tabs.setVisible(True)

        # dry-run 模式：显示预检报告文本（等宽字体便于阅读对齐）
        if getattr(result, "dry_run_report", None):
            self._mode = self._MODE_DRY
            self.placeholder.setFont(_mono_font())
            self.placeholder.setText(result.dry_run_report)
            self.placeholder.setVisible(True)
            self.tabs.setVisible(False)
            self._reset_metrics()
            self._set_buttons(False, report=False)
            return

        self._mode = self._MODE_RESULTS

        # 先填充表格模型，指标卡再从模型读取统计（顺序颠倒会把 0 写进卡片）
        self.table_model.populate_from_result(result)
        self._update_metrics(result)
        self._fit_columns()

        # 表格 + 图
        self.chart_widget.update_chart(self.table_model.get_node_scores())

        # 按钮
        self._set_buttons(True)
        has_report = bool(
            getattr(result, "html_report_file", "") or getattr(result, "html_report_file_en", "")
        )
        self.btn_report.setEnabled(has_report)

    def _update_metrics(self, result):
        ranked = self.table_model.ranked_count()
        infos = self.table_model.informative_count()
        # 「冲突数」对应 Result.conflicting_lines，不是 informative_lines
        conflicts = len(getattr(result, "conflicting_lines", []) or [])
        elapsed = self._elapsed if self._elapsed is not None else 0.0
        self._metric_cards["metric_ranked"].value_label.setText(str(ranked))
        self._metric_cards["metric_informative"].value_label.setText(str(infos))
        self._metric_cards["metric_conflicts"].value_label.setText(str(conflicts))
        self._metric_cards["metric_time"].value_label.setText(f"{elapsed:.1f} s")

    def _reset_metrics(self):
        for card in self._metric_cards.values():
            card.value_label.setText("–")

    def _set_buttons(self, enabled: bool, report: bool = True):
        self.btn_csv.setEnabled(enabled)
        # ：没有图表可导出时，PNG/PDF 按钮必须禁用。旧实现无条件启用，
        # 而 save_figure 在 matplotlib 不可用时返回 False → 点击静默不产出文件。
        chart = self.chart_widget.available
        self.btn_png.setEnabled(enabled and chart)
        self.btn_pdf.setEnabled(enabled and chart)
        self.btn_report.setEnabled(enabled and report)

    # ------------------------------------------------------------------
    # 导出 / 打开
    # ------------------------------------------------------------------
    def _report_candidates(self):
        """当前结果可打开的报告 ``[(显示名, 路径), …]``（中文在前，英文在后）。

        每次运行同时产出中文（``<prefix>.html``）与英文（``<prefix>.en.html``）
        两份报告；只有一份时按钮直接打开，两份都在时弹出语言选择菜单。
        """
        if self._result is None:
            return []
        candidates = []
        if getattr(self._result, "html_report_file", ""):
            candidates.append((_("report_lang_zh"), self._result.html_report_file))
        if getattr(self._result, "html_report_file_en", ""):
            candidates.append((_("report_lang_en"), self._result.html_report_file_en))
        return candidates

    def _open_report(self):
        candidates = self._report_candidates()
        if not candidates:
            return
        if len(candidates) == 1:
            QDesktopServices.openUrl(QUrl.fromLocalFile(candidates[0][1]))
            return
        menu = QMenu(self)
        for label, path in candidates:
            act = menu.addAction(label)
            act.triggered.connect(
                lambda checked=False, p=path: QDesktopServices.openUrl(QUrl.fromLocalFile(p))
            )
        menu.exec(self.btn_report.mapToGlobal(self.btn_report.rect().bottomLeft()))

    def _export_csv(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, _("dialog_export_csv_title"), "ranking.csv", "CSV (*.csv)"
        )
        if path:
            # 使用 utf-8-sig 编码（带 BOM），Windows Excel 可正确显示中文
            try:
                csv_data = self.table_model.to_csv()
                with open(path, "w", encoding="utf-8-sig", newline="") as f:
                    f.write(csv_data)
            except OSError as exc:
                QMessageBox.critical(self, _("app_title"), str(exc))

    def _export_png(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, _("dialog_export_image_title"), "ranking_chart.png", "PNG (*.png)"
        )
        if path:
            # 导出加异常兜底
            try:
                if not self.chart_widget.save_figure(path):
                    QMessageBox.warning(self, _("app_title"), _("chart_unavailable"))
            except Exception as exc:
                QMessageBox.critical(self, _("app_title"), str(exc))

    def _export_pdf(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, _("dialog_export_image_title"), "ranking_chart.pdf", "PDF (*.pdf)"
        )
        if path:
            # 导出加异常兜底
            try:
                if not self.chart_widget.save_figure(path):
                    QMessageBox.warning(self, _("app_title"), _("chart_unavailable"))
            except Exception as exc:
                QMessageBox.critical(self, _("app_title"), str(exc))
