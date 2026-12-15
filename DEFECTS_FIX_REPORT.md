# MaxTiC-Next-Studio 缺陷修复报告（S-01 … S-22）

- 仓库：`MaxTiC-Next-Studio`（工作区 `/workspace/MaxTiC-Next-Studio-gi979gvf`）
- 分支：`trae/agent-646bdfc82769a314`（基于 `91aff0a`，**未提交、未推送、未改版本号**）
- 核心仓：`MaxTiC-Next`（`/workspace/MaxTiC-Next-9avmrg5d`，以 editable 方式安装，版本 0.3.0）
- 边界遵守：算法与数据格式未改动；Studio 仍只经 `maxtic_next.api.rank` 调用核心；
  `packaging/`、`.github/workflows`（含 `CORE_REF: v0.2.0`）零改动。
- 交付物：
  - 补丁：`maxtic-studio-defects-fix.patch`
    （9 个文件：8 个源码修改 518 增 / 86 删 + 新增测试文件 661 行，合计 1179 增 / 86 删）
  - 本报告：`DEFECTS_FIX_REPORT.md`

---

## 1. 结论速览

| 编号 | 级别 | 状态 | 一句话 |
|---|---|---|---|
| S-01 | 高 | 已修复（原描述部分成立，见 §4） | 补齐 `--force` 开关 + 运行前覆盖确认，跨进程/重启后的第二次运行不再必然失败 |
| S-02 | 高 | 已修复 | `_on_run` 重入保护 + 切语言不再重建菜单，运行中无法并发第二个 `RunEngine` |
| S-03 | 中 | 已修复 | 畸形配置先校验后应用，一律弹窗，界面不再半加载/抛 `TypeError` |
| S-04 | 中 | 已修复 | matplotlib 不可用时 PNG/PDF 按钮禁用，强制点击也会提示而不是静默失败 |
| S-05 | 中 | 已修复 | 初始「增量 scoring」按 CLI/API 默认勾选，`--no-incremental` 不再凭空出现 |
| S-06 | 中 | 已修复 | 「自动检测」下 ARTra 转移类别进入 CLI 预览，预览可复现实际参数 |
| S-07 | 中 | 已修复 | 切语言只刷新菜单文案，QAction 不再累积（Ctrl+R/S/O/Q 保持唯一） |
| S-08 | 低 | 已修复 | 物种树缺失提示显示真实路径，不再打印内部键名 `species_tree` |
| S-09 | 低 | 已修复 | 隐藏日志后切语言，菜单勾选态仍与真实可见性一致 |
| S-10 | 低 | 已修复 | 切语言不再把「完成/出错/已取消」重置为「就绪」 |
| S-11 | 低 | 已修复 | 用户拖过的列宽不再被视口 resize 的 auto-fit 覆盖 |
| S-12 | 低 | 已修复 | 日志保存失败弹提示，不再抛未捕获 `OSError` |
| S-13 | 低 | 已修复 | dry-run 用过的等宽 10pt 会恢复为空状态设计字号 |
| S-14 | 低 | 已修复 | 约束文件过滤器补齐 `.uml_rec / .xml / .tgz`（含 `.tar.gz / .gz`） |
| S-15 | 低 | 已修复 | 目录输入提示改为「路径不是文件（可能是个目录）」，不再说「文件不存在」 |
| S-16 | 低 | 已修复 | 保存配置不再写入当前工具不消费的适配器参数（与手册一致） |
| S-17 | 低 | 已修复 | 半成品配置不再写出 `maxtic-next ""` |
| S-18 | 低 | 已修复 | 拖入非文件被明确拒绝（`ignore()` + 提示），不再"接受却静默忽略" |
| S-19 | 低 | 已修复 | 越界配置报错并拒绝应用，不再静默钳制/`OverflowError` |
| S-20 | 低 | 已修复 | 深色主题选中文字改用 `on_primary`：2.23:1 → 8.01:1 |
| S-21 | 低 | 已修复 | 原生模式填了 `constraints_out` 在 GUI 前置拒绝（含 i18n 文案） |
| S-22 | 低 | 已修复 | 删除 `stage_loading_tree` / `stage_ranking` 两条死文案 |

**无「无法复现」项**；**无阻塞性「需决策」项**，仅 S-01 / S-19 存在实现取舍，见 §5。

---

## 2. 环境与验证方式

```bash
# 隔离虚拟环境（不新建 conda 环境）
python3 -m venv /tmp/mtv
/tmp/mtv/bin/pip install -e /workspace/MaxTiC-Next-9avmrg5d          # 核心仓（editable，0.3.0）
/tmp/mtv/bin/pip install -e "/workspace/MaxTiC-Next-Studio-gi979gvf[dev]"
# => PySide6 6.11.3 / matplotlib 3.11.0 / pytest 9.1.1 / ruff / mypy
```

本机原本缺 `libEGL.so.1`（`import PySide6.QtWidgets` 直接 `ImportError`）。按此前排查方式补齐 Qt 系统库：

```bash
sudo apt-get -o Acquire::https::Proxy=$https_proxy ... \
  -o Dir::Etc::sourcelist=/tmp/alt.sources install -y \
  libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1
# 注：默认 apt 源 mirrors.volces.com 在本机不可达，改用 https://deb.debian.org + 代理索引
```

全部 GUI 用例与复现脚本均以 `QT_QPA_PLATFORM=offscreen` 运行。

---

## 3. 逐条详情（复现 → 根因 → 修改 → 验证）

> 复现脚本在 `/tmp/repro_all.py`、`/tmp/repro2.py`、`/tmp/e2e_studio.py`、`/tmp/e2e_s02.py`
> （中间产物，未放入仓库）。下文的「复现输出」均为实跑摘录。

### S-01（高）输出前缀默认取约束文件名 + 无 `--force` 控件

**复现**（核心仓 0.3.0，`--force` 默认 False）：

```
# 同一进程内连续两次（run-token = pid|constraint_file|prefix，第二次被视为"自己写出的"）
0 OK /tmp/xxx/out.html
1 OK /tmp/xxx/out.html

# 两个进程、同一前缀（等价于"重启 Studio 后再点运行"或"先跑过 CLI"）
OK  /tmp/tmp.hIYw5jXZSp/out.html
ERR FileExistsError 输出文件已存在：/tmp/tmp.hYw5jXZSp/out.mt.informative.tsv
   为避免静默覆盖既有结果，已中止。请改用 -p/--output-prefix 指定其它前缀，或加 --force …
```

Studio 侧无任何 `force` 入口（`grep -rn force src/maxtic_studio` 修复前为 0 命中），
用户第二次运行只能拿到错误弹窗（状态「出错」、表格 0 行）。

**根因**：GUI 从未把 `api.rank(force=…)` 暴露出来，也没有在运行前告知"产物已存在"。

**修改**

- `src/maxtic_studio/params.py`
  - `collect_params(..., force: bool = False)` → `params["force"]`（默认值保持与 CLI 一致）；
  - 新增 `resolved_output_prefix()` / `existing_output_files()`：按核心口径
    （`output_prefix` 或**第一个**约束文件 + `OUTPUT_SUFFIXES`）列出已存在的三件套；
  - `params_to_cli_command()` 在 `force` 为真时输出 `--force`；
  - `_default_params()` 增加 `force`。
- `src/maxtic_studio/widgets/advanced_panel.py`：运行模式页新增
  「覆盖既有产物（--force）」复选框（`force_check` / `force_val`，默认不勾选），并接入 `set_values`。
- `src/maxtic_studio/main_window.py`
  - `_on_run`：启动前调用 `existing_output_files()`，命中且未勾选 `force` 时弹
    「以下产物文件已存在…是否覆盖（等价 CLI --force）？」，选「是」→ 本次 `force=True` 并回写复选框；
    选「否」→ 不启动。dry-run 不写三件套，跳过确认。
  - 两个参数收集函数都带上 `force`。

**验证**

- `tests/test_confirmed_defects.py::test_s01_*`（5 例）：前缀解析、存在检测、确认→`force=True`、
  拒绝→不启动、dry-run 不打扰、`force=True` 真的越过核心 `FileExistsError`。
- 端到端（真 `RunEngine` + 真 `api.rank`，临时目录）：

```
第一次 status= 完成 rows= 13 asked= 0   产物: [True, True, True]
第二次(已存在) status= 完成 rows= 13 asked= 1
第三次(force 勾选) status= 完成 rows= 13 asked= 1   force 勾选: True
```

### S-02（高）运行中切语言可并发两个 RunEngine

**复现**（假引擎计数，修复前）：

```
运行中：btn_run=False 切语言后 action_start=True btn_run=False，共启动 2 个引擎，
_engine 指向最后一个=True
取消只作用于新引擎：旧引擎仍在跑=True
```

**根因**：`_apply_language()` 用 `menuBar().clear()` + `_build_menus()` 重建菜单，
新 `QAction` 默认 enabled，把「开始」重新打开；`_on_run` 没有重入保护，
`self._engine` 被第二个引擎覆盖（取消/关窗都只作用于新引擎，旧 `QThread` 析构 → SIGABRT 风险）。

**修改**

- `main_window._on_run`：入口处 `if self._is_running(): 状态栏提示 + return`（新增 `_is_running()`）。
- `main_window._apply_language`：不再重建菜单（改调 `_retranslate_menus()`），并按真实运行态
  重新设置 `btn_run` / `btn_cancel` / `action_start` 的可用性。

**验证**

- `test_s02_run_is_not_reentrant_and_language_switch_keeps_it_locked`、
  `test_s02_state_restored_after_finish`。
- 真线程验证（`local_search=5s`）：运行中切语言 → `action_start=False btn_run=False`；
  再次 `_on_run()` → `same_engine=True`；`win.close()` → 取消并 join，
  `引擎 still running=False`，进程正常退出（无 `QThread: Destroyed while thread is still running`）。

### S-03（中）「打开配置」对畸形 JSON 无兜底

**复现**（修复前，三类都崩）：

```
{"seed": "abc"}          -> TypeError: QSpinBox.setValue(str)
{"constraints_path": 5}  -> TypeError: 'int' object is not iterable
[1, 2, 3]                -> TypeError: pop expected at most 1 argument, got 2
```

**修改**

- `params.validate_config_params()`（新增）：按 GUI 控件可承载的类型/范围逐项校验
  （int 区间、float 区间、bool、str、枚举、`constraints_path` 为 str 或 list[str]），
  不合法抛 `ValidationError("key=value")`。
- `main_window._open_config()`：顶层非 dict → `err_config_not_object` 弹窗；
  否则**先** `json_to_params` + `validate_config_params`，**通过后**才写入控件
  （避免"半加载"）；控件写入另加 `TypeError/ValueError/OverflowError` 兜底。

**验证**：`test_s03_malformed_config_is_reported_without_partial_load`（5 组参数化，断言有弹窗且
物种树/约束列表保持原值）+ `test_s03_valid_config_still_loads`（合法配置仍能加载）。

### S-04（中）matplotlib 不可用时 PNG/PDF 仍可点且静默失败

**复现**（修复前，注入 `_ensure_matplotlib` 抛 `ImportError`）：

```
图表不可用=True，PNG/PDF 按钮可用=(True, True)，产出文件=False，弹窗=0
```

**修改**

- `widgets/result_panel.py`：`_ChartWidget.available` 属性；`_set_buttons()` 用
  `enabled and chart` 控制 PNG/PDF；`_export_png/_export_pdf` 在 `save_figure()` 返回
  `False` 时弹 `chart_unavailable` 提示。

**验证**：`test_s04_chart_export_disabled_when_matplotlib_unavailable`
（按钮禁用 + 强制点击有 warning 且不产文件）。

### S-05（中）初始「增量 scoring」与默认值相反

**复现**：新窗口 `incremental_check.isChecked() == False`，`_collect_all_params()["incremental"] is False`，
CLI 预览含 `--no-incremental`；点「重置默认」后又变勾选。

**修改**：`advanced_panel._build_checkpoint_tab` 建控件后 `setChecked(True)`（与
`collect_params` / `_default_params()` / `api.rank` / `Ranker` 一致）。

**验证**：`test_s05_incremental_default_matches_cli`（初始勾选、参数为 True、无 `--no-incremental`、
重置后仍勾选）。

### S-06（中）「自动检测」下 ARTra 转移类别不进 CLI 预览

**复现**：选「自动检测」+ 转移类别 `replacing` → 传给 `api.rank` 的
`artra_transfer_kind='replacing'`，但预览无 `--artra-transfer-kind`。

**修改**：`params_to_cli_command()` 的转移类别条件由 `tool == "artra"` 改为
`tool in ("artra", "auto")`（`ADAPTER_FIELDS["auto"]` 本就含 `transfer_kind`）。

**验证**：`test_s06_auto_tool_emits_artra_kind_in_cli_preview`（含"选『无』时仍不输出"的反向断言）。

### S-07（中）每次切语言重建菜单、不销毁旧 QAction

**复现**（修复前）：`QAction 28 -> 50`（两次切换后），`Ctrl+R` 出现 `2` 份；
按"每次切换都重建"的口径即用户观察到的 73 个 / 各 3 份，根因相同。

**修改**：`_build_menus()` 把所有菜单与动作存为成员（`_menu_file/_menu_run/_menu_view/
_menu_settings/_lang_menu/_menu_help`、`action_exit/action_reset_layout/action_about/
action_cli_docs/action_check_update/_lang_menu_actions`），新增 `_retranslate_menus()`
只改文案与勾选态；`_apply_language()` 改用它，不再 `clear()` + 重建。

**验证**：`test_s07_language_switch_does_not_rebuild_menus`（4 次切换后 QAction 数量不变，`Ctrl+R` 唯一）。

### S-08（低）物种树缺失提示显示内部键名

**复现**：`File not found: species_tree`。

**修改**：`collect_params` 改为 `ValidationError(f"err_file_not_found:{species_tree}")`，
把用户选的路径带进消息（`main_window` 的 `key:arg` 解析逻辑不变）。

**验证**：`test_s08_missing_tree_message_shows_the_path`（含路径、不含 `species_tree`）。

### S-09（低）隐藏日志后切语言，菜单勾选态失同步

**复现**：`日志可见=False, 菜单勾选=True`。

**修改**：根因同 S-07（菜单重建把 `action_toggle_log` 重新 `setChecked(True)`）；
`_retranslate_menus()` 里用 `not self.log_panel.isHidden()` 同步勾选态
（用 `isHidden()` 而非 `isVisible()`：窗口自身未显示时 `isVisible()` 恒假）。

**验证**：`test_s09_hidden_log_stays_unchecked_after_language_switch`（隐藏/显示两次往返）。

### S-10（低）切语言把状态标签重置为「就绪」

**复现**：状态 `完成` → 切语言 → `Ready`。

**修改**：新增 `_status_keys` + `_set_status(*keys)`，所有状态写入点（就绪/取消中/完成/出错/已取消/
示例数据）统一走它；`_apply_language()` 用 `_set_status(*self._status_keys)` 重渲染。

**验证**：`test_s10_status_label_keeps_its_meaning_across_languages`（done/error 跨两种语言往返）。

### S-11（低）手动拖拽的列宽被 resize 覆盖

**复现**：手动设 `列宽 (150, 200)` → 一次视口 resize → `(80, 200)`。

**修改**：`ResultPanel._manual_columns` 标记；表头安装事件过滤器，收到
`MouseButtonPress`（用户开始拖列宽）即置真；`_fit_node_column()` 在标记为真时直接返回；
`_fit_columns()`（仅新结果时调用）复位标记，保证新数据仍会重新分配列宽。

**验证**：`test_s11_manual_column_widths_survive_viewport_resize`（拖过后 resize 不变；
新结果到来时复位）。

### S-12（低）保存日志写失败抛未捕获异常

**复现**：`FileNotFoundError: '/nonexistent-dir-xyz/a.log'` 直接冒到事件循环。

**修改**：`log_panel._save_log()` 加 `try/except OSError` → 弹 `err_log_write`。

**验证**：`test_s12_log_save_failure_is_reported`。

### S-13（低）dry-run 后空状态被永久改成等宽 10pt

**复现**：`新窗口 14pt（设计令牌）→ dry-run 10pt → 清空后仍 10pt`。

**修改**：`ResultPanel._set_empty_guide()` 显式 `setFont(M.font(M.FONT_PRIMARY_PT))`
（清空/空状态/切语言都会经过它）。

**验证**：`test_s13_empty_state_font_restored_after_dry_run`。

### S-14（低）约束文件过滤器不含上游格式

**复现**：`约束文件 (*.tsv *.txt *.csv);;所有文件 (*)`。

**修改**：`i18n.constraints_filter`（zh/en）→
`*.tsv *.txt *.csv *.uml_rec *.xml *.tgz *.tar.gz *.gz`。

**验证**：`test_s14_constraints_filter_covers_adapter_formats[zh|en]`。

### S-15（低）目录输入被 `isfile` 拒绝且提示「文件不存在」

**复现**：`文件不存在: /tmp/tmpXXXX`（该路径实际存在，只是不是文件）。

**修改**：`input_panel._validate_tree()` 与 `params.collect_params()` 区分
"不存在"（`err_file_not_found`）与"不是文件"（新增 `err_not_a_file`）。

**验证**：`test_s15_directory_input_says_it_is_not_a_file`（tooltip 含"目录"、错误码为
`err_not_a_file:<path>`）。

### S-16（低）保存配置仍带无消费方的适配器参数

**复现**：未启用适配器时配置仍写出 `ale_min_support / ale_min_family_size / artra_transfer_kind /
adapter_min_endpoint_hit_rate / adapter_quiet / ale_parallel` 共 6 个键
（手册 docs/studio.md §高级参数：选「无」时这些参数"不会进入实时 CLI 预览，也不会写进保存的配置"）。

**修改**：新增 `_ADAPTER_PARAM_KEYS` / `consumed_adapter_param_keys()`；
`params_to_json()` 按 `adapter_tool_of(params)` 实际消费的字段裁剪（`from_tool`、`from_ale` 保留）。

**验证**：`test_s16_saved_config_drops_unconsumed_adapter_params`
（none：8 个键全不写；ale：写通用项 + `ale_source`，不写 ALE 不读的端点命中率与转移类别）。

### S-17（低）半成品配置写出 `maxtic-next ""`

**复现**：未选物种树时保存 → `_cli_command = 'maxtic-next "" --no-incremental'`。

**修改**：`_save_config()` 仅在 `species_tree_path` 非空时写 `_cli_command`
（与实时预览已有的空态守卫同一口径）。

**验证**：`test_s17_half_baked_config_has_no_broken_cli_command`（空态无该键；有输入时命令以
`maxtic-next "` 开头且不含空占位）。

### S-18（低）拖入非文件被接受但静默忽略

**复现**：`拖入目录：事件被接受=True，字段值=''`。

**修改**：`_DropLineEdit` 的 `dragEnterEvent/dropEvent` 都先判断路径类型，
匹配才 `acceptProposedAction()`，否则 `ignore()` 并给出 `err_drop_not_file` / `err_drop_not_dir` 提示。

**验证**：`test_s18_dropping_a_directory_is_rejected_not_silently_ignored`（拒绝且不改值、有提示；
拖入合法文件仍生效）。

### S-19（低）越界配置被静默钳制

**复现**：

```
{'temperature': 1e9}            → 钳制为 1000000.0
{'threshold_constraints': 5}    → 钳制为 1.0
{'seed': 999999999999}          → 未捕获 OverflowError
{'random_type': 9}              → 钳制为 2
（全程无提示）
```

**修改**：同 S-03 的 `validate_config_params()`——越界/类型不符一律弹
`err_config_bad_value` 并**拒绝应用**（不再钳制、不再 `OverflowError`）。

**验证**：`test_s19_out_of_range_config_is_reported_not_clamped`（5 组参数化；断言有 critical 弹窗
且温度/阈值保持不变）。

### S-20（低）深色主题选中文字对比度 2.23:1

**复现**：`#FFFFFF` on `primary(#34C39A)` = **2.23:1**（浅色主题同款写法是 6.20:1，故只在深色下坏）。

**修改**：`theme._qss()` 的 4 处 `selection-color: #FFFFFF` 改为 `{t["on_primary"]}`；
`build_palette()` 的 `HighlightedText` 改用 `c("on_primary")`。
浅色主题 `on_primary = #FFFFFF`（不变），深色主题 `#06281F on #34C39A` → **8.01:1**。

**验证**：`test_s20_dark_selection_text_contrast`（两套主题均 ≥4.5:1；QSS 无写死白色；QPalette 同源）。

### S-21（低）两阶段 `constraints_out` 无前置校验

**复现**：原生模式（`from_tool=None`）填了 `constraints_out`，Studio 校验直接放行，
核心在运行期才抛 `ValueError: constraints_out/-o 仅在适配器模式（--from <tool> / --from-ale）下有效…`。

**修改**：`validate_params()` 增加「`constraints_out` 需要适配器」规则（新 i18n key
`err_constraints_out_needs_adapter`）；同时把 `collect_params()` 里的 `validate_params()` 调用
移到**所有字段补齐之后**（顺带修好 `output_style` 之前从未被校验的问题）。

**验证**：`test_s21_constraints_out_requires_an_adapter`（原生模式抛错、ALE 模式通过）。

### S-22（低）`stage_loading_tree` / `stage_ranking` 死文案

**复现**：全仓 `grep` 仅剩 i18n 词条与 `_STAGE_KEYS` 白名单，`run_engine` 从不发出这两个 key。

**修改**：从 `i18n._ZH/_EN` 与 `main_window._STAGE_KEYS` 删除（`_STAGE_KEYS` 现为
`{"stage_running", "stage_render"}`）。

**验证**：`test_s22_unused_stage_copy_is_gone`（词条不存在；`_STAGE_KEYS ⊆ i18n` 键集）。

---

## 4. 关于 S-01「必然失败」的说明（不虚构）

原描述「同一输入第二次点『运行』**必然**失败」在本环境（核心 0.3.0）**部分成立**：

- **同进程内**第二次运行**不会**失败——核心产物覆盖登记已改为 run-scoped
  （`ranker.py:459` 的 token 为 `pid|constraint_file|output_prefix`，同值即视为"自己写出的"）；
  实测同进程两次 `api.rank` 均成功（见 §3 S-01 复现输出）。
- **跨进程**（关闭 Studio 后重开、或先跑过 CLI）第二次运行**必然** `FileExistsError`，
  而 Studio 既无 `--force` 入口也无任何提示——这部分与描述完全一致，已修复。

因此本条按「缺 `--force` 控件 + 无覆盖提示」修复，而不是去改核心的覆盖策略（也符合
"算法与数据格式不得在 Studio 仓改动"的边界）。

---

## 5. 实现取舍（供复核）

1. **S-01 默认不覆盖**：`force` 复选框默认**不勾选**，与 CLI `--force` 默认关闭一致；
   代价是每次命中既有产物都会弹一次确认。若更希望"默认静默覆盖"，只需把
   `advanced_panel` 里 `force_check.setChecked(True)`（一处改动），但那样与 CLI 默认分叉，
   故未采用。
2. **S-19 拒绝而非钳制**：配置里 `temperature < 1e-4`、`local_search > 1e9` 等超出 GUI 控件范围的
   值会被**拒绝加载**并给出提示，而不是像以前那样静默改数。理由：静默改数会让"配置可复现"失效；
   如希望照样加载，需先扩大对应 spin 控件范围（属产品决策，未擅自改动）。
3. **S-11 复位时机**：手动列宽只在**新结果**到来时重新初始化，其它 resize 一律保留用户选择。

---

## 6. 测试与验证结果

新增回归用例：`tests/test_confirmed_defects.py`（28 个函数 / 37 个用例，S-01…S-22 全覆盖；
未修改也未放松任何既有断言）。

```bash
cd /workspace/MaxTiC-Next-Studio-gi979gvf
QT_QPA_PLATFORM=offscreen /tmp/mtv/bin/python -m pytest -q
# => 145 passed, 2 skipped, 1 warning in 115.86s
#    （修复前基线：108 passed, 2 skipped；新增 37 例全部通过）
```

新用例的"防回退"能力（把补丁 **去掉**、只在原始 HEAD 上跑新文件）：

```bash
git archive HEAD | tar -x -C /tmp/studio-orig
cp tests/test_confirmed_defects.py /tmp/studio-orig/tests/
cd /tmp/studio-orig && QT_QPA_PLATFORM=offscreen /tmp/mtv/bin/python -m pytest tests/test_confirmed_defects.py -q
# => 33 failed, 3 passed  （3 个通过的是"合法配置仍可加载/状态恢复/纯核心 force"这类守卫用例）
```

补丁自洽性（在干净 HEAD 上应用后再跑全量测试）：

```bash
git archive HEAD | tar -x -C /tmp/studio-check && cd /tmp/studio-check && git init -q && git add -A
git -c user.email=a@b -c user.name=c commit -qm base
git apply --check /workspace/.../maxtic-studio-defects-fix.patch   # => 通过
git apply /workspace/.../maxtic-studio-defects-fix.patch
QT_QPA_PLATFORM=offscreen /tmp/mtv/bin/python -m pytest -q          # => 145 passed, 2 skipped
```

静态检查：

```bash
/tmp/mtv/bin/ruff check src tests        # => All checks passed!
/tmp/mtv/bin/ruff format --check src/maxtic_studio tests/test_confirmed_defects.py  # => 已格式化
/tmp/mtv/bin/mypy                        # => Success: no issues found in 18 source files
```

---

## 7. 修改文件清单

| 文件 | 涉及缺陷 |
|---|---|
| `src/maxtic_studio/params.py` | S-01、S-06、S-08、S-15、S-16、S-19、S-21（新增 `validate_config_params`、`existing_output_files`、`force` 贯通） |
| `src/maxtic_studio/main_window.py` | S-01、S-02、S-03、S-07、S-08、S-10、S-17、S-19、S-21、S-22 |
| `src/maxtic_studio/widgets/advanced_panel.py` | S-01（force 控件）、S-05 |
| `src/maxtic_studio/widgets/result_panel.py` | S-04、S-11、S-13 |
| `src/maxtic_studio/widgets/input_panel.py` | S-15、S-18 |
| `src/maxtic_studio/widgets/log_panel.py` | S-12 |
| `src/maxtic_studio/i18n.py` | S-09、S-14、S-22 + 新增文案（force / 错误提示 / 覆盖确认） |
| `src/maxtic_studio/theme.py` | S-20（QSS `selection-color` + QPalette `HighlightedText`） |
| `tests/test_confirmed_defects.py`（新增） | S-01…S-22 全部回归用例 |

未改动：`packaging/`、`.github/workflows/`、`pyproject.toml`（版本号）、核心仓全部文件、示例数据。
