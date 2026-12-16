# fix(studio): 修复 22 条已确认缺陷并对齐核心仓接口契约

> Branch: `fix/defect-studio-22` → `main`（基准提交 `91aff0a`，单提交 `5682076`）

## 摘要

Studio 侧 22 条已确认缺陷（S-01…S-22）全部修复，并对齐核心仓 14 条修复带来的 4 类接口行为变化。
**不改算法与数据格式**：Studio 仍只经 `maxtic_next.api.rank` 调用核心；`packaging/` 与
`.github/workflows`（`CORE_REF: v0.2.0`）零改动；版本号未变。

## 高危

- **S-01 输出前缀/覆盖**：产物前缀默认取约束文件名，核心的覆盖守卫是 `--force` 语义，而 Studio
  既无该开关也不提示 —— 同前缀的第二次运行（尤其是重启 Studio 或先跑过 CLI 之后）必然
  `FileExistsError`、状态「出错」、表格 0 行。新增「覆盖既有产物（--force）」开关 + 运行前覆盖确认；
  确认范围含三件套**与** `-o/--constraints-out`（dry-run 不写三件套但仍写 `-o`，故单独处理）。
- **S-02 运行中切语言并发引擎**：切语言会重建菜单把「开始」重新启用，`_on_run` 又无重入保护 →
  可启动第二个 `RunEngine`，`self._engine` 被覆盖（取消只作用于新引擎、关窗只等新引擎、旧
  `QThread` 析构时进程 SIGABRT）。新增 `_is_running()` 重入保护，切语言只刷新菜单文案并重同步可用态。

## 中危

- **S-03** 「打开配置」对畸形 JSON 无兜底（`{"seed":"abc"}` / `{"constraints_path":5}` / 顶层数组）：
  新增 `validate_config_params()`，**先校验后应用**，一律弹窗，不再抛未捕获 `TypeError` 或半加载。
- **S-04** matplotlib 不可用时 PNG/PDF 仍可点、点击静默无产物：按 `_ChartWidget.available` 禁用按钮，
  强制导出失败也给出提示。
- **S-05** 初始「增量 scoring」未勾选，与 CLI / API / `_default_params()` 相反：改为默认勾选。
- **S-06** 适配器选「自动检测」时 ARTra 转移类别可见且确实传给 `api.rank`，但 CLI 预览丢旗标：
  预览对 `auto` 也输出 `--artra-transfer-kind`，预览可复现。
- **S-07** 每次切语言重建菜单且不销毁旧 QAction（2 次后 73 个 QAction、Ctrl+R/S/O/Q 各 3 份）：
  改为 `_retranslate_menus()` 原地刷新，QAction 数量恒定、快捷键唯一。

## 低危

| 编号 | 修复 |
|---|---|
| S-08 | 物种树缺失提示显示真实路径，不再是内部键名 `species_tree` |
| S-09 | 隐藏日志后切语言，菜单勾选态与真实可见性一致 |
| S-10 | 切语言不再把「完成/出错/已取消」重置为「就绪」（状态按语义键重渲染） |
| S-11 | 用户拖拽的列宽不再被视口 resize 的 auto-fit 覆盖 |
| S-12 | 保存日志写失败弹提示，不再抛未捕获异常 |
| S-13 | dry-run 用过的等宽 10pt 会恢复为空状态设计字号 |
| S-14 | 约束文件过滤器补齐 `.uml_rec / .xml / .tgz / .tar.gz / .gz` |
| S-15 | 目录输入提示「路径不是文件（可能是个目录）」，不再说「文件不存在」 |
| S-16 | 保存配置不再写入当前工具不消费的适配器参数（与手册一致） |
| S-17 | 未选物种树时不写 `maxtic-next ""` 的半成品命令 |
| S-18 | 拖入非文件被明确拒绝（`ignore()` + 提示），不再"接受却静默忽略" |
| S-19 | 越界配置报错并拒绝应用，不再静默钳制或 `OverflowError` |
| S-20 | 深色主题选中文字对比度 2.23:1 → 8.01:1（`selection-color`/`HighlightedText` 改用令牌 `on_primary`） |
| S-21 | 原生模式下填了 `constraints_out` 在 GUI 前置拒绝 |
| S-22 | 删除 `stage_loading_tree` / `stage_ranking` 两条死文案 |

## 核心契约适配（静态核对核心 14 条修复）

| 核心变更 | Studio 处理 |
|---|---|
| `-o/--constraints-out` 覆盖需 `--force`（exit 3）；三件套检查统一到运行前 | 把 `constraints_out` 并入运行前覆盖确认；确认后同一次 `force` 同时作用于三件套与 `-o` |
| `--min-transfer-distance` 不适场景报错（exit 4） | **不按模式硬拦**（ALE/RANGER/ecceTERA/ARTra/AleRax 的约束都可能带 `distance`）；字段加提示、值如实转发、核心报错原样进日志+弹窗+错误卡 |
| `--target-clade` 传叶子 / `ancestor-map` 单独使用 / `--from-ale` 与 `--from` 同时 | 前两者前置拦截（叶子判定复用核心 `Tree.is_leaf`，不复刻规则）；后者归一为单旗标（`--from` 优先，保持既有预览语义） |
| ALE 缓存后缀 `.pkl → .json` | 无依赖：Studio 只传缓存目录，并加静态守卫用例 |

## 验证结果

```
QT_QPA_PLATFORM=offscreen pytest -q
165 passed, 2 skipped, 1 warning in 176.41s
```

- 新增回归用例：`tests/test_confirmed_defects.py`（37 例，S-01…S-22）、
  `tests/test_core_contract_sync.py`（20 例，核心契约核对）；**未修改也未放松任何既有断言**。
- `ruff check src tests` → All checks passed；`ruff format --check` → 无差异；
  `mypy`（18 个源文件）→ no issues。
- 补丁自洽复跑：把同一补丁应用到干净 `91aff0a` 后重跑，结果一致（165 passed / 2 skipped）。
- 防回退：新用例在未打补丁的原始 `91aff0a` 上运行 → 33 failed / 3 passed（S-01…S-22 的 37 例）。

## 未改动

- `packaging/`、`.github/workflows/`（`CORE_REF: v0.2.0`）零改动；`pyproject.toml` 版本号未变。
- 核心仓（MaxTiC-Next）零改动；本 PR 只含 Studio 仓的 `src/maxtic_studio/**` 与两个测试文件（10 个文件，+1637 / −87）。
