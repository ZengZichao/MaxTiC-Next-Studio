# MaxTiC-Next-Studio 缺陷排查报告

- 排查对象：`/workspace/MaxTiC-Next-Studio-87f7fg7j`（桌面端），核心仓 `/workspace/MaxTiC-Next-pkr48np6` 仅作为依赖与契约参照，**未改动任何一仓的文件**。
- 环境：Python 3.13.5；隔离 venv `/tmp/stuwork/venv`（核心仓可编辑安装 0.3.0、PySide6 6.11.3、matplotlib 3.11.0、pytest）；`QT_QPA_PLATFORM=offscreen`；Linux 侧补装 `libegl1` 等（apt 走本机代理）。
- 基线：`QT_QPA_PLATFORM=offscreen python -m pytest tests -q` → **108 passed, 2 skipped**（现有 9 个测试模块全绿，说明下列缺陷都被现有测试漏掉）。
- 探索脚本全部放在仓库外：`/tmp/stuwork/explore/e01…e14*.py`。

严重程度：高＝阻断主流程/崩溃；中＝功能错误或默认值错误；低＝文案、健壮性、视觉与一致性。

---

## 一、已确认缺陷

### S-01【高】同一输入第二次运行必然失败，且 GUI 没有覆盖选项

- 涉及：`params.py::collect_params`（`output_prefix` 留空 → `None`，由核心取"约束文件名"作前缀）、`main_window.py::_on_run`、`widgets/advanced_panel.py`（无 `--force` / 覆盖开关）
- 复现：启动 → 菜单「运行 → 用示例数据演示」→ 点「运行 ▶」（成功）→ 再点一次「运行 ▶」
- 期望：可再次运行（覆盖或弹窗询问是否覆盖）
- 实际：第二次运行直接失败——状态「出错」、结果面板错误卡、表格 0 行；弹窗内容
  `FileExistsError: 输出文件已存在：…/Cyano_CUTConstraints.tsv.mt.informative.tsv`。
  核心三件套有覆盖保护（CLI 用 `-f/--force` 绕过），Studio 既没有 force 控件也没有清空/换前缀的提示。
- 证据（e11_repeat_force.py）：
  ```
  默认前缀（= 约束文件路径）: …/examples/Cyano_CUTConstraints.tsv
  三件套是否存在: [True, True, True]
  第 1 次: finished=True status=Error rows=0 mode=error dialogs=['FileExistsError: 输出文件已存在：…']
  第 2 次: finished=True status=Error rows=0 mode=error dialogs=['FileExistsError: 输出文件已存在：…']
  ```
- 已确认：是

### S-02【高】运行中切语言会让「开始」重新可用 → 可并发两个运行线程 → 关窗时进程 abort

- 涉及：`main_window.py::_apply_language`（`self.menuBar().clear()` + `_build_menus()` 重建即可用的 `action_start`）、`main_window.py::_on_run`（**没有** `if self._engine.isRunning(): return` 重入保护）、`_set_running`、`closeEvent`
- 复现：载入示例 → 把「局部搜索时长」设为 8 秒 → 运行 → 运行中点工具条「语言」切到另一种语言 → 菜单「运行 → 开始」（此时变回可用）→ 观察；随后点「取消 ■」→ 关闭窗口
- 期望：运行期间不能再起第二个任务；取消/关闭能覆盖到正在跑的线程
- 实际：
  1. 运行中 `btn_run=False / action_start=False`；切语言后 `action_start=True`，且状态标签被重置为「就绪」，进度条仍在转；
  2. 触发「开始」后真的创建了第二个 `RunEngine`，`self._engine` 被替换，第一个引擎不再被任何引用持有；
  3. 「取消」只作用于新引擎：旧引擎继续跑，而 UI 已回到「已取消 + 运行按钮可用」；
  4. 关闭窗口时 `closeEvent` 只 `cancel()`/`wait()` `self._engine`（已结束的那个），窗口销毁时旧 QThread 仍在运行 → **进程 abort**。
- 证据：`e03d_concurrent_run.py`
  ```
  运行中  : btn_run=False  action_start=False
  切语言后: btn_run=False  action_start=True
  切语言后状态标签 = 就绪 | 进度条可见 = True
  第二个引擎已创建并替换 self._engine: True
  引擎1 仍在跑: True | 引擎2 在跑: True
  取消引擎1 后 status = 已取消
  ```
  `e14_exit_crash.py`（子进程）
  ```
  first running: True
  engine replaced: True
  after cancel: old running: True new finished: True
  UI buttons: run=True cancel=False
  window closed, old thread still running: True
  QThread: Destroyed while thread '' is still running
  returncode: -6      ← SIGABRT
  ```
- 已确认：是（崩溃可稳定复现）

### S-03【中】「打开配置」对畸形 JSON 无兜底：TypeError 逃出 Qt 槽，界面停在一半状态

- 涉及：`main_window.py::_open_config`（第 742 行 `data.pop("_cli_command", None)` 与第 748–749 行 `set_values(...)` 都在 try 之外）
- 复现：构造下列 JSON 后用「文件 → 打开配置」载入
- 期望：弹「配置文件读取失败」并保持当前界面不变
- 实际：抛未捕获异常（Qt 只把回溯打到 stderr，桌面启动时用户完全看不到），部分字段已被改写（物种树被清空、前缀被改），界面进入半加载状态：

  | 配置内容 | 结果 |
  |---|---|
  | `{"seed": "abc"}` | 未捕获 `TypeError: QSpinBox.setValue(str)`，无弹窗 |
  | `{"constraints_path": 5}` | 未捕获 `TypeError: 'int' object is not iterable` |
  | `{"constraints_path": ["/tmp/a.tsv", 3]}` | 未捕获 `TypeError: addItem(...)` |
  | `{"mcmc_iters": "many"}` | 未捕获 `TypeError: QSpinBox.setValue(str)` |
  | `[1,2,3]`（顶层为数组） | 未捕获 `TypeError: pop expected at most 1 argument, got 2` |

  只有"文件不存在/是目录/JSON 语法错误"这几种会被正确兜底并弹窗。
- 证据：`e12_config_e2e.py` 输出（弹窗列表均为 `[]`，异常类型见上表）
- 已确认：是

### S-04【中】matplotlib 不可用时，「导出 PNG / 导出 PDF」仍可点，点了静默无产物

- 涉及：`widgets/result_panel.py::_ChartWidget.save_figure`（第 242–247 行：`self._canvas is None` 时 `return False`）、`_export_png` / `_export_pdf`（第 614–633 行忽略了返回值）、`update_result` 的 `_set_buttons(True)`
- 复现：在没有 matplotlib 的环境（或让 `_ensure_matplotlib()` 失败）启动 → 跑一次 → 结果区提示"图表组件不可用" → 点「导出 PNG」
- 期望：按钮禁用，或点了给出"图表不可用"的提示
- 实际：按钮可用；选择保存路径后**不生成文件、不报错、无任何提示**（文件不存在）
- 证据：`e08_chart_theme_export.py`
  ```
  chart 不可用: True | canvas: None
  导出按钮状态: csv=True png=True pdf=True
  点击导出 PNG 后: 文件存在=False | 弹窗=[]
  点击导出 PDF 后: 文件存在=False | 弹窗=[]
  ```
- 已确认：是

### S-05【中】GUI 初始状态 `增量 scoring` 未勾选，与 CLI / API / 自身默认值相反

- 涉及：`widgets/advanced_panel.py` 第 299 行 `self.incremental_check = self._checkbox("incremental")`（从未 `setChecked(True)`）；`params.py::_default_params()["incremental"] = True`；`collect_params(incremental=True)`
- 复现：全新启动 → 「运行 → 用示例数据演示」→ 看实时 CLI 预览
- 期望：默认与 CLI 一致（`incremental=True`，预览不带 `--no-incremental`）
- 实际：初始预览为
  `maxtic-next "…/minitree.tree" "…/Cyano_CUTConstraints.tsv" --no-incremental`
  即 GUI 默认关闭增量 scoring；而点一次「重置默认」后复选框变成勾选（预览里 `--no-incremental` 消失）——初始态与"默认值"自相矛盾，且与测试 `test_api_and_ranker_defaults_match_cli` 主张的四处一致相违背。
- 证据：`e01_defaults_and_cli.py`
  ```
  incremental   default=True   gui=False
  preview: … --no-incremental
  incremental(checkbox) = False
  点「重置默认」后 incremental 复选框 = True
  ```
- 已确认：是

### S-06【中】适配器选「自动检测」时，ARTra 转移类别（界面可见可改）不会出现在 CLI 预览里

- 涉及：`params.py::params_to_cli_command` 第 364 行 `if "transfer_kind" in fields and tool == "artra"`（`ADAPTER_FIELDS["auto"]` 含 `transfer_kind`，但条件额外要求 `tool == "artra"`）；`ADAPTER_FIELDS["auto"]` 不含 `source`，而 `ale_source` 对 ALE 输入仍被 `convert_auto` 消费
- 复现：高级参数 → 上游工具适配器选「自动检测」→ ARTra 转移类别改 `replacing` → 看实时 CLI 预览
- 期望：预览包含 `--artra-transfer-kind replacing`（否则本地跑出的结果无法用预览命令复现）
- 实际：预览只有 `--from auto`；但 `api.rank` 实际收到 `artra_transfer_kind="replacing"`。同理，`auto` 模式下界面隐藏了「约束来源口径」，但从配置载入 `ale_source=rec` 时同样会静默生效而预览不体现。
- 证据：`e02b_adapter_visibility.py`
  ```
  auto  隐藏字段=source  预览中缺失的已改字段=transfer_kind(--artra-transfer-kind)
  artra_transfer_kind 行在 auto 下是否可见: True
  预览 = maxtic-next "…" "…" --from auto --no-incremental
  ```
- 已确认：是（预览与实际入参不一致已实测）

### S-07【中】每次切换语言都会泄漏一批 QAction，Ctrl+R/S/O/Q 出现多份

- 涉及：`main_window.py::_apply_language` 第 829–830 行 `self.menuBar().clear()` + `_build_menus()`（`clear()` 只摘除不销毁菜单/动作，新动作又挂在 `self` 上）
- 复现：连续切 2–3 次语言后统计 `win.findChildren(QAction)`
- 期望：动作被复用或释放，快捷键唯一
- 实际：切换 2 次后窗口内共 73 个 QAction，`Ctrl+R / Ctrl+O / Ctrl+S / Ctrl+Q` 各 3 份（初始 1 份），共 4 份出现在 E04 的三次切换后；旧菜单对象继续存活，只有第一份被 Qt 命中（实测按一次 Ctrl+R 只触发 1 次），属持续内存增长 + 潜在歧义快捷键。
- 证据：`e04_language.py` / `e05b_duplicate_shortcuts.py`
  ```
  初始: 无重复
  切换 3 次后: {'Ctrl+O': 4, 'Ctrl+S': 4, 'Ctrl+Q': 4, 'Ctrl+R': 4}
  切语言 2 次后 QAction 总数: 73 | Ctrl+R 动作数: 3
  ```
- 已确认：是

### S-08【低】物种树文件不存在时，提示的是内部键名而不是路径

- 涉及：`params.py` 第 154–155 行 `raise ValidationError("err_file_not_found:species_tree")` + `main_window.py::_on_run` 第 596–604 行的 `key:arg` 拆分
- 复现：物种树填 `/tmp/definitely-missing.tree`，约束填正常文件，点运行
- 期望：`文件不存在: /tmp/definitely-missing.tree`
- 实际：弹窗 `文件不存在: species_tree`（约束文件那条路径分支是正确的，会显示真实路径；输入框 tooltip 也正确，只有弹窗错）
- 证据：`e07_dnd_config.py`
  ```
  弹窗: [('warning', '文件不存在: species_tree')]
  输入框 tooltip: 文件不存在: /tmp/definitely-missing.tree
  ```
- 已确认：是

### S-09【低】隐藏日志后切语言，视图菜单「切换日志可见」勾选态与实际状态不一致

- 涉及：`main_window.py::_build_menus`（`action_toggle_log` 每次新建并 `setChecked(True)`）＋ `_apply_language` 重建
- 复现：视图 → 取消「切换日志可见」（日志隐藏）→ 切一次语言
- 期望：菜单仍不勾选
- 实际：日志仍隐藏，但新菜单项显示为勾选（`可见 False / 勾选 True`），再点一次会把日志"打开"（其实是隐藏）
- 证据：`e04_language.py` E04-B
- 已确认：是

### S-10【低】运行中切语言把状态标签重置为「就绪」

- 涉及：`main_window.py::_apply_language` 第 812 行 `self.status_label.setText(_("status_ready"))`
- 复现：运行中切语言；期望仍显示「运行中…」；实际显示「就绪」，而进度条仍在转、任务仍在跑
- 证据：`e03d_concurrent_run.py`（`切语言后状态标签 = 就绪 | 进度条可见 = True`）
- 已确认：是

### S-11【低】手动拖拽调整的列宽会在窗口尺寸变化后被自动列宽覆盖

- 涉及：`widgets/result_panel.py` 第 395–419 行（`eventFilter` 在视口 Resize 时调用 `_fit_node_column()` 无条件重设第 1 列宽度）
- 复现：结果出来后把「节点标签」列拖窄到 123px → 改变窗口大小
- 期望：保留用户拖拽的宽度
- 实际：列宽被改回 380px（占满剩余宽度），用户每次改窗口都要重拖（代码注释声称"拖拽始终可用"，实际是"拖了会被复位"）
- 证据：`e06_results_export.py` E06-I（`用户设定列宽: 123 → resize 后: 380`）
- 已确认：是

### S-12【低】日志面板「保存」写入失败时抛未捕获异常

- 涉及：`widgets/log_panel.py` 第 139–145 行 `_save_log`（无 try/except）
- 复现：日志保存对话框选不可写路径（如 `/proc/nope/x.log`）
- 期望：弹错误提示
- 实际：未捕获 `FileNotFoundError`（Qt 槽内异常，桌面启动时无可见提示）
- 证据：`e09b_settings_log.py` E09b-C
- 已确认：是

### S-13【低】看完 dry-run 预检后，空状态引导被永久改成等宽 10pt 小字

- 涉及：`widgets/result_panel.py` 第 519–528 行 `update_result` 里 `self.placeholder.setFont(_mono_font())`，而 `show_empty()`/`_set_empty_guide()`（第 435–436、476–484 行）不复位字体
- 复现：勾「仅预检不运行」跑一次 → 再点运行（清空结果）
- 期望：空状态引导恢复默认字号
- 实际：仍是 `Monospace 10pt`（明显偏小），直到重启
- 证据：`e06_results_export.py` E06-F
  ```
  回到空态后 —— 模式: empty | 字体 pointSize: 10 | 等宽: StyleHint.Monospace
  ```
- 已确认：是

### S-14【低】约束文件对话框的过滤器看不到适配器输入文件

- 涉及：`i18n.py` `constraints_filter` = `约束文件 (*.tsv *.txt *.csv);;所有文件 (*)`；`widgets/input_panel.py::_add_constraints`
- 复现：上游工具适配器选 ALE/ecceTERA，点约束区「+ 添加」
- 期望：能看到 `.uml_rec` / `.xml` / `.tgz` 等适配器输入
- 实际：默认过滤器把这些扩展名全部隐藏，必须手动切到「所有文件 (*)」才能选（GUI 明确宣传支持 5 个上游工具）
- 已确认：是（静态可见，过滤器字符串与适配器输入扩展名不交集）

### S-15【低】目录型输入被 GUI 拒绝，且报"文件不存在"（AleRax 支持目录输入）

- 涉及：`params.py` 第 158–160 行 `if not os.path.isfile(c)`；`widgets/input_panel.py` 只能用文件对话框
- 复现：`collect_params(constraints=["/tmp"])`，或通过界面尝试选目录（无法选）
- 期望：核心 `convert_from_alerax` / `convert_auto` 明确支持目录输入（`inputs` 为文件/目录），GUI 应允许
- 实际：`ValidationError: err_file_not_found:/tmp` → 界面显示"文件不存在: /tmp"（目录其实存在，提示误导）；目录根本无法通过 GUI 加入约束列表
- 证据：直接调用 `collect_params(species_tree=…, constraints=["/tmp"])` → `目录被拒绝: err_file_not_found:/tmp`
- 已确认：是

### S-16【低】保存的配置文件仍带有"当前工具不消费"的适配器参数（与文档相反）

- 涉及：`main_window.py::_collect_all_params_unsafe`（无条件写全部字段）、`params.py::params_to_json`；`docs/studio.md`「上游适配器」小节
- 复现：适配器选「无」→ 文件 → 保存配置
- 期望（文档）：`--ale-*` 等参数不会写进保存的配置
- 实际：配置文件里仍有
  `ale_min_support / ale_min_family_size / ale_source / ale_parallel / adapter_min_endpoint_hit_rate / adapter_quiet / artra_transfer_kind`
- 证据：`e12b_config_content.py` E12b-A
- 已确认：是（实现与文档不一致，以文档为准即缺陷）

### S-17【低】半成品配置写出的等效命令是 `maxtic-next ""`

- 涉及：`main_window.py::_save_config`（第 683 行 `data["_cli_command"] = params_to_cli_command(params)`，未检查 `species_tree_path`）
- 复现：点「重置默认」（清空输入）→ 保存配置
- 实际：JSON 里 `_cli_command: "maxtic-next \"\""`，分享出去是一条不可运行、还会被 CLI 当作空路径的命令
- 证据：`e12b_config_content.py` E12b-B
- 已确认：是

### S-18【低】把目录/非本地文件拖到「物种树」输入框：drop 被接受但静默忽略

- 涉及：`widgets/input_panel.py` `_DropLineEdit.dropEvent`（只处理 `urls[0]`，非文件时不改值但仍 `acceptProposedAction()`）
- 复现：把任意目录拖到物种树输入框（或拖多个文件，只取第一个）
- 期望：拒绝该拖拽（光标不给"可放下"反馈），或给出提示
- 实际：`dragEnter/drop` 都显示可接受，但内容不变、无提示
- 证据：`e07_dnd_config.py` E07-D（`文本未变: True | drop 事件被接受: True`）
- 已确认：是

### S-19【低】打开配置时越界/异型数值被静默钳制，无任何提示

- 涉及：`widgets/input_panel.py::set_values`、`widgets/advanced_panel.py::set_values`（依赖 QSpinBox 的 setRange 钳制）
- 复现：配置里 `random_type: 9`、`threshold_constraints: 5.0`、`mcmc_iters: 3.7`
- 实际：分别变成 `2`、`1.0`、`3`，界面无提示；`unknown_key` 直接忽略。用户的配置被悄悄改写
- 证据：`e07_dnd_config.py` E07-G
- 已确认：是

### S-20【低】深色主题下文本选中态对比度仅 2.23:1

- 涉及：`theme.py` 第 243/252/375/383 行 `selection-color: #FFFFFF` 等硬编码白色，而深色主题 `primary` 为 `#34C39A`（浅绿）；同一文件第 68 行已定义深色下应为深色文字的 `on_primary: #06281F`
- 复现：切深色主题 → 在物种树输入框/CLI 预览里选中文字
- 实际：白字压浅绿底，对比度 **2.23:1**（WCAG AA 正文要求 4.5:1；用 `#06281F` 则为 7.08:1）
- 证据：按 WCAG 相对亮度公式计算（`#34C39A` vs `#FFFFFF` = 2.23，vs `#06281F` = 7.08）
- 已确认：是（静态 + 计算；未做像素级截图比对）

### S-21【低】「约束输出路径（两阶段）」在未启用适配器时仍可填写，运行后才由核心报错

- 涉及：`widgets/advanced_panel.py::_build_output_tab`（该字段不受 `ADAPTER_FIELDS` 约束）、`params.py::collect_params` 无交叉校验
- 复现：适配器保持「无」→ 输出页填任意路径 → 运行
- 实际：核心抛 `ValueError: constraints_out/-o 仅在适配器模式（--from <tool> / --from-ale）下有效…`，以"运行失败"呈现；GUI 本可在运行前禁用或校验
- 证据：`e13_param_combos.py`
- 已确认：是（行为确认；是否算缺陷取决于产品取舍，归为低）

### S-22【低】阶段文案 `stage_loading_tree` / `stage_ranking` 永远不会显示

- 涉及：`run_engine.py` 只发 `stage_changed("stage_running")`（第 151 行）与 `("stage_render")`（第 175 行）；`main_window.py` `_STAGE_KEYS` 与 `i18n.py` 里的另外两条文案是死代码
- 复现：运行任意任务，观察顶部阶段标签
- 实际：只出现「运行中… / 渲染结果…」，另外两条永不出现（文案与用户对进度的预期不符，属遗留死代码）
- 已确认：是（静态）

---

## 二、待确认（有迹象但未坐实，不虚构结论）

### U-01 核心抛 `BaseException` 时界面会永久停在「运行中」

`run_engine.py::run` 只 `except Exception`；若下层抛 `SystemExit` / `KeyboardInterrupt` 等 `BaseException`，`cancelled` / `finished_ok` / `finished_err` 都不会发，`_set_running(False)` 永不执行，运行按钮保持禁用、取消按钮保持可用。未实测（需人为注入 `BaseException`，属构造场景）。

### U-02 `closeEvent` 的 `terminate()` 兜底存在数据损坏风险

`main_window.py` 第 902–903 行在 5 秒等不到线程结束时调用 `QThread.terminate()` 强杀正在跑 `api.rank` 的线程。Python 线程被强杀可能留下半写出的 TSV/HTML、锁未释放（`STDOUT_LOCK`）。为避免制造不可复现的死锁，本次未实测，仅作静态风险提示。

### U-03 `auto` 模式下 `ale_source` 在界面隐藏却仍影响结果

已确认「值会传给 `api.rank` 且 `convert_auto` 会把它用于 ALE 分组」，但"从配置文件载入非默认 `ale_source` 后，auto 模式的最终约束集是否真的改变"未做端到端比对（需要真实 ALE 输入样本），故只确认了 S-06 的预览缺失部分。

---

## 三、复核方式（不留痕）

```bash
# 隔离环境（本次实际使用）
python3 -m venv /tmp/stuwork/venv
/tmp/stuwork/venv/bin/pip install -e /workspace/MaxTiC-Next-pkr48np6
/tmp/stuwork/venv/bin/pip install "PySide6>=6.5" "matplotlib>=3.7" pytest
/tmp/stuwork/venv/bin/pip install --no-deps -e /workspace/MaxTiC-Next-Studio-87f7fg7j

# 现有测试（基线全绿）
cd /workspace/MaxTiC-Next-Studio-87f7fg7j
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python -m pytest tests -q   # 108 passed, 2 skipped

# 探索脚本（仓库外）
cd /tmp/stuwork/explore
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python e11_repeat_force.py      # S-01
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python e14_exit_crash.py        # S-02（子进程 abort）
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python e12_config_e2e.py        # S-03
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python e08_chart_theme_export.py # S-04
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python e01_defaults_and_cli.py   # S-05
QT_QPA_PLATFORM=offscreen /tmp/stuwork/venv/bin/python e02b_adapter_visibility.py # S-06
```

注意：GUI 的默认输出前缀取约束文件名，直接跑示例会在 `examples/` 下生成三件套与 HTML。本次排查生成的文件已全部删除，两个仓库 `git status` 均为干净；探索脚本一律显式把 `output_prefix` 指到 `/tmp`。
