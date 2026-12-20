"""参数映射与校验：GUI 控件值 ↔ ``api.rank`` 参数字典。

本模块是参数的**单一事实来源**（在 GUI 侧），负责：
* 从 GUI 控件收集值，组装为 ``api.rank(**params)`` 可接受的字典；
* 从字典反向填充 GUI 控件（加载配置 / 恢复上次状态）；
* 校验参数合法性（文件存在性、数值范围等）。

：参数域校验与 CLI（由另一位同事同步加固）保持同口径 ——
``random_type ∈ {0,1,2}``、``threshold_constraints ∈ [0,1]``、``local_search ≥ 0``、
``temperature > 0``、``mcmc_iters > 0``、``ale_source ∈ {rec,trf}``、
``output_style ∈ {short,legacy}``、``top_k``（近优解收集容量）``≥ 1``。
GUI 过去只校验 ``seed`` 与 ``temperature``，
于是 ``--r 3`` 这类拼错在 GUI 路径同样会静默按"未随机化"跑完（ 传染）。

注意 ``--no-html`` 的反向语义：UI 用正向勾选框「生成 HTML 报告」，
默认选中；取消勾选 = ``html_report=False``。
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from maxtic_next.config import (
    DEFAULT_MIN_ENDPOINT_HIT_RATE,
    DEFAULT_NEAR_OPTIMAL_TOP_K,
    DEFAULT_OUTPUT_STYLE,
    MCMC_TEMPERATURE_AUTO,
    RANDOM_TYPE_CHOICES,
    THRESHOLD_CONSTRAINTS_MAX,
    THRESHOLD_CONSTRAINTS_MIN,
    OUTPUT_SUFFIXES,
)


class ValidationError(ValueError):
    """参数校验失败异常，``message`` 中含中文/英文（取决于 i18n）错误描述。"""


def validate_params(params: Dict[str, Any]) -> None:
    """校验一个 ``api.rank`` 参数字典；不合法时抛 :class:`ValidationError`。

    与 :func:`collect_params` 内联校验同口径，单独暴露以便测试与"加载配置"路径复用。
    """
    seed = params.get("seed", 42)
    if seed is None or seed < 0:
        raise ValidationError("err_seed_negative")
    temperature = params.get("temperature", 0.001)
    if temperature is None or temperature <= 0:
        raise ValidationError("err_temperature_zero")
    random_type = params.get("random_type", 0)
    if random_type not in RANDOM_TYPE_CHOICES:
        raise ValidationError("err_random_type")
    threshold = params.get("threshold_constraints", 0.0)
    if threshold is None or not (
        THRESHOLD_CONSTRAINTS_MIN <= threshold <= THRESHOLD_CONSTRAINTS_MAX
    ):
        raise ValidationError("err_threshold_constraints")
    local_search = params.get("local_search", 0.0)
    if local_search is None or local_search < 0:
        raise ValidationError("err_local_search_negative")
    # ：近优解收集容量（api.rank 的 top_k）与 CLI 同口径 —— >= 1 的整数
    top_k = params.get("top_k", DEFAULT_NEAR_OPTIMAL_TOP_K)
    if top_k is None or isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValidationError("err_near_optimal_top_k")
    if params.get("random_trees", 0) < 0:
        raise ValidationError("err_local_search_negative")
    if params.get("min_transfer_distance", 0) < 0:
        raise ValidationError("err_local_search_negative")
    if params.get("mcmc"):
        iters = params.get("mcmc_iters", 0)
        if not iters or iters <= 0:
            raise ValidationError("err_mcmc_iters")
        thin = params.get("mcmc_thin")
        if thin is not None and thin < 1:
            raise ValidationError("err_mcmc_thin")
        temp = params.get("mcmc_temperature")
        if temp is not None and temp < 0:
            raise ValidationError("err_temperature_zero")
    ale_source = params.get("ale_source")
    if ale_source is not None and ale_source not in ("rec", "trf"):
        raise ValidationError("err_ale_source")
    hit_rate = params.get("adapter_min_endpoint_hit_rate")
    if hit_rate is not None:
        if (
            isinstance(hit_rate, bool)
            or not isinstance(hit_rate, (int, float))
            or not (0.0 <= hit_rate <= 1.0)
        ):
            raise ValidationError("err_min_endpoint_hit_rate")
    style = params.get("output_style")
    if style is not None and style not in OUTPUT_SUFFIXES:
        raise ValidationError("err_output_style")
    # ：两阶段约束输出只在适配器模式下有意义 —— 核心在文本模式下会直接
    # 抛 ValueError，GUI 必须提前拦住，而不是让用户点「运行」后才看到核心报错。
    if params.get("constraints_out") and not adapter_tool_of(params):
        raise ValidationError("err_constraints_out_needs_adapter")
    # ：核心侧已把下列组合从"静默忽略/自行取舍"改为硬报错，GUI 前置拦截，
    # 免得用户点「运行」后只看到一条核心异常。
    if params.get("ancestor_map") and not params.get("target_clade"):
        raise ValidationError("err_ancestor_map_needs_target_clade")


def collect_params(
    species_tree: str,
    constraints: List[str],
    *,
    seed: int = 42,
    local_search: float = 0.0,
    temperature: float = 0.001,
    random_type: int = 0,
    min_transfer_distance: float = 0,
    threshold_constraints: float = 0.0,
    random_trees: int = 0,
    near_optimal_top_k: int = DEFAULT_NEAR_OPTIMAL_TOP_K,
    output_prefix: str = "",
    # ALE
    from_ale: bool = False,
    ale_min_support: float = 0.05,
    ale_min_family_size: int = 5,
    ale_cache_dir: str = "",
    ale_source: str = "trf",
    ale_parallel: str = "process",
    adapter_min_endpoint_hit_rate: float = DEFAULT_MIN_ENDPOINT_HIT_RATE,
    adapter_quiet: bool = False,
    # multi-tool
    from_tool: Optional[str] = None,
    artra_transfer_kind: str = "all",
    # pruning
    target_clade: str = "",
    target_clade_ancestor_map: bool = False,
    # run mode
    dry_run: bool = False,
    generate_html_report: bool = True,
    # mcmc
    mcmc: bool = False,
    mcmc_iters: int = 1000,
    mcmc_temperature: float = MCMC_TEMPERATURE_AUTO,
    mcmc_burn_in: Optional[int] = None,
    mcmc_thin: Optional[int] = None,
    # performance
    incremental: bool = True,
    checkpoint_path: str = "",
    checkpoint_interval: float = 60.0,
    # two-phase
    constraints_out: str = "",
    # output
    output_style: str = "short",
    force: bool = False,
) -> Dict[str, Any]:
    """从 GUI 控件值组装 ``api.rank`` 参数字典。

    返回的字典可直接 ``api.rank(**params)`` 调用。
    会执行校验（func:`validate_params`，与 CLI 同口径），不合法时抛
    ``ValidationError``。

    ：``mcmc_temperature`` 默认改为 ``0.0``（= auto，按总权重自适应）。
    旧默认 0.01 在能量尺度（总权重常为 1e3）下会让 MH 链实际冻结，
    产出的"样本"几乎全是同一个序。
    """
    # ---- 校验 ----
    if not species_tree:
        raise ValidationError("err_no_species_tree")
    if not os.path.exists(species_tree):
        # ：消息里必须带**用户选的那条路径**，而不是内部的 "species_tree" 键名
        raise ValidationError(f"err_file_not_found:{species_tree}")
    if not os.path.isfile(species_tree):
        # 路径存在但不是文件（例如把目录拖进了物种树输入框）：不能说"文件不存在"
        raise ValidationError(f"err_not_a_file:{species_tree}")
    if not constraints:
        raise ValidationError("err_no_constraints")
    for c in constraints:
        if not os.path.exists(c):
            raise ValidationError(f"err_file_not_found:{c}")
        if not os.path.isfile(c):
            raise ValidationError(f"err_not_a_file:{c}")

    # ---- 组装 ----
    params: Dict[str, Any] = {
        "species_tree_path": species_tree,
        "constraints_path": constraints if len(constraints) > 1 else constraints[0],
        "seed": seed,
        "local_search": local_search,
        "temperature": temperature,
        "random_type": random_type,
        "min_transfer_distance": min_transfer_distance,
        "threshold_constraints": threshold_constraints,
        "random_trees": random_trees,
        # ：近优解收集容量。**键名必须与 api.rank 的形参 top_k 一致**
        # （这个字典最终被 ``api.rank(**params)`` 直接展开）
        "top_k": near_optimal_top_k,
    }
    # ：数值域校验统一走 validate_params（与 CLI 同口径），在补齐全部
    # 字段后再做一次整体校验（见下方 MCMC 段之后）。

    # 输出前缀：空字符串 → None（让 api.rank 取约束文件名）
    params["output_prefix"] = output_prefix.strip() if output_prefix.strip() else None

    # ALE
    params["ale_min_support"] = ale_min_support
    params["ale_min_family_size"] = ale_min_family_size
    params["ale_cache_dir"] = ale_cache_dir.strip() if ale_cache_dir.strip() else None
    params["ale_source"] = ale_source
    params["ale_parallel"] = ale_parallel
    # 适配器可观测性：与 CLI 同名选项一一对应
    params["adapter_min_endpoint_hit_rate"] = adapter_min_endpoint_hit_rate
    params["adapter_quiet"] = adapter_quiet

    # 多工具：from_tool 优先于 from_ale
    effective_tool = from_tool
    if effective_tool and effective_tool != "none":
        params["from_tool"] = effective_tool
    else:
        params["from_tool"] = None
    # ：核心现在把"``--from-ale`` 与 ``--from`` 同时给出"当错误处理，
    # 而 ``api.rank(**params)`` 会原样展开这个字典。这里沿用 CLI 预览既有的
    # "``--from`` 优先"口径做归一：选了工具就不再把 from_ale 置真，
    # 保证 Studio 永远不会同时发出两个旗标。
    params["from_ale"] = bool(from_ale) and params["from_tool"] is None

    params["artra_transfer_kind"] = artra_transfer_kind

    # 剪裁
    params["target_clade"] = target_clade.strip() if target_clade.strip() else None
    params["ancestor_map"] = target_clade_ancestor_map
    # ：目标类群指向叶子 / 标签不在树中，核心现在会直接报错；GUI 先行判定，
    # 把"点运行后失败"提前成"点运行前的一条说明"。
    if params["target_clade"]:
        issue = target_clade_issue(species_tree, params["target_clade"])
        if issue == "leaf":
            raise ValidationError(f"err_target_clade_is_leaf:{params['target_clade']}")
        if issue == "missing":
            raise ValidationError(f"err_target_clade_not_in_tree:{params['target_clade']}")

    # 运行模式
    params["dry_run"] = dry_run
    params["html_report"] = generate_html_report  # 正向语义

    # MCMC
    params["mcmc"] = mcmc
    params["mcmc_iters"] = mcmc_iters
    params["mcmc_temperature"] = mcmc_temperature
    params["mcmc_burn_in"] = mcmc_burn_in
    params["mcmc_thin"] = mcmc_thin

    # 性能
    params["incremental"] = incremental
    params["checkpoint_path"] = checkpoint_path.strip() if checkpoint_path.strip() else None
    params["checkpoint_interval"] = checkpoint_interval

    # 两阶段
    params["constraints_out"] = constraints_out.strip() if constraints_out.strip() else None

    # 输出
    params["output_style"] = output_style
    # ：覆盖既有产物（对应核心 --force）。Studio 的「运行」是可重复动作，
    # 产物前缀默认取约束文件名，没有这个开关时第二次运行只能拿到 FileExistsError。
    params["force"] = force

    # ：校验统一放在**全部字段补齐之后**，否则 output_style / constraints_out
    # 这类后填的字段永远不会被 validate_params 看到。
    validate_params(params)

    return params


# ---------------------------------------------------------------------------
# 上游适配器：哪个工具真正消费哪个参数
# ---------------------------------------------------------------------------
# 依据核心层各 convert_from_* 的真实签名（registry._public_kwargs 会把适配器
# 不吃的参数直接丢掉）。界面按它决定显隐，命令生成按它决定输出，
# 二者共用一份事实，不会出现"字段看不见但值仍被写进可复现命令"的漏网。
_ADAPTER_COMMON = ("min_support", "min_family", "cache", "parallel", "quiet")
ADAPTER_FIELDS: Dict[str, Tuple[str, ...]] = {
    # ：自动检测可能把输入判成 ALE，而 ALE 适配器**真的读** ``ale_source``
    # （trf / rec 会产出不同的约束集，已用核心仓 tests/data/ale_example 实测：
    # 同一 .uml_rec 在 trf 下得到 ``65->62``、在 rec 下得到 ``65->59``）。
    # 旧矩阵把 source 藏在 auto 之外，等于让一个会影响结果的参数在界面上不可见、
    # 在 CLI 预览里也不出现 —— 现在显式展示。
    "auto": _ADAPTER_COMMON + ("hit_rate", "transfer_kind", "source"),
    "ale": _ADAPTER_COMMON + ("source",),
    "ranger": _ADAPTER_COMMON + ("hit_rate",),
    "eccetera": _ADAPTER_COMMON + ("hit_rate",),
    "artra": _ADAPTER_COMMON + ("hit_rate", "transfer_kind"),
    "alerax": _ADAPTER_COMMON + ("hit_rate",),
}


def adapter_tool_of(params: Dict[str, Any]) -> Optional[str]:
    """解析生效的上游适配器名；``from_ale`` 是 ``from_tool="ale"`` 的兼容别名。"""
    tool = params.get("from_tool")
    if tool:
        return tool
    return "ale" if params.get("from_ale") else None


def adapter_fields_for(tool: Optional[str]) -> Tuple[str, ...]:
    """该工具会消费的参数键；未启用适配器时为空。"""
    return ADAPTER_FIELDS.get(tool or "", ())


# ADAPTER_FIELDS 的字段名 → 参数字典里的键名（保存配置时按它做裁剪）
_ADAPTER_PARAM_KEYS: Dict[str, str] = {
    "min_support": "ale_min_support",
    "min_family": "ale_min_family_size",
    "cache": "ale_cache_dir",
    "source": "ale_source",
    "parallel": "ale_parallel",
    "hit_rate": "adapter_min_endpoint_hit_rate",
    "quiet": "adapter_quiet",
    "transfer_kind": "artra_transfer_kind",
}


def consumed_adapter_param_keys(tool: Optional[str]) -> set:
    """当前工具真正消费的**参数键**集合（未启用适配器时为空集）。"""
    return {_ADAPTER_PARAM_KEYS[f] for f in adapter_fields_for(tool) if f in _ADAPTER_PARAM_KEYS}


def target_clade_issue(species_tree: str, label: str) -> Optional[str]:
    """用**核心的**树读取器判断「目标类群根节点」标签的问题。

    ：核心侧已把"目标类群指向叶子"从静默接受改为硬报错。这里复用
    ``maxtic_next.io.parsing.read_newick_file`` + ``Tree.is_leaf`` / ``label_to_node_id``
    做前置判定（不在此复刻任何剪裁规则），解析失败或 API 不可用时返回 ``None``，
    由核心在运行期给出结论（GUI 不做猜测）。

    Returns:
        ``"leaf"``（叶子不能当类群根）、``"missing"``（标签不在树中）、
        ``None``（合法或无法判定）。
    """
    try:
        from maxtic_next.io.parsing import read_newick_file

        tree = read_newick_file(species_tree)
    except Exception:
        return None
    try:
        node_id = tree.label_to_node_id(label)
    except KeyError:
        return "missing"
    except Exception:
        return None
    try:
        return "leaf" if tree.is_leaf(node_id) else None
    except Exception:
        return None


def resolved_output_prefix(params: Dict[str, Any]) -> str:
    """复现核心的产物前缀口径：显式前缀优先，否则取**第一个**约束文件路径。"""
    prefix = params.get("output_prefix")
    if prefix:
        return str(prefix)
    cons = params.get("constraints_path")
    if isinstance(cons, (list, tuple)):
        cons = cons[0] if cons else ""
    return str(cons or "")


def existing_output_files(params: Dict[str, Any], include_products: bool = True) -> List[str]:
    """已存在的覆盖敏感产物路径（用于运行前的覆盖确认）。

    覆盖范围：
    * 三件套（``<prefix>.mt.*.tsv`` 等，按 ``output_style``）；``include_products=False``
      时不检查（dry-run 不写三件套）；
    * ``-o/--constraints-out`` 指向的两阶段约束文件 —— 核心侧对它的覆盖
      同样要求 ``--force``，而且 **dry-run 下也会写**，所以它不受
      ``include_products`` 影响。

    核心的覆盖守卫是 ``--force`` 语义：目标文件已存在、且不是本进程本次逻辑
    运行写出的，就抛 ``FileExistsError``。GUI 必须能提前告知并让用户选择覆盖，
    否则「同一输入第二次运行」只能拿到一个错误对话框。
    """
    paths: List[str] = []
    if include_products:
        prefix = resolved_output_prefix(params)
        if prefix:
            style = params.get("output_style", DEFAULT_OUTPUT_STYLE)
            suffixes = OUTPUT_SUFFIXES.get(style, OUTPUT_SUFFIXES[DEFAULT_OUTPUT_STYLE])
            paths = [prefix + suf for suf in suffixes[:3] if os.path.exists(prefix + suf)]
    constraints_out = params.get("constraints_out")
    if constraints_out and os.path.exists(str(constraints_out)):
        paths.append(str(constraints_out))
    # 显式前缀恰好落在产物路径上时去重
    return list(dict.fromkeys(paths))


def params_to_json(params: Dict[str, Any]) -> Dict[str, Any]:
    """将参数字典序列化为 JSON 可存储的纯字典（去掉 None 值）。

    保留所有非 None 值，以便加载后可完整复现一次运行。
    ：但**当前工具不消费的适配器参数一律不写**——手册写明「选『无』时
    ``--ale-*`` 等参数不会进入 CLI 预览，也不会写进保存的配置」，而旧实现把
    ``ale_min_support`` / ``artra_transfer_kind`` 等无条件写进 JSON，读者会以为
    它们会生效（它们没有消费方）。
    """
    out = {k: v for k, v in params.items() if v is not None}
    consumed = consumed_adapter_param_keys(adapter_tool_of(params))
    for key in set(_ADAPTER_PARAM_KEYS.values()) - consumed:
        out.pop(key, None)
    return out


def json_to_params(data: Dict[str, Any]) -> Dict[str, Any]:
    """从 JSON 字典恢复参数字典（补全缺失键为默认值）。"""
    defaults = _default_params()
    defaults.update(data)
    return defaults


# 配置文件的类型 / 范围约束。两端必须与对应 GUI 控件的 setRange 对齐，
# 否则 QSpinBox.setValue 会静默钳制（甚至对超大整数抛 OverflowError）。
_CONFIG_INT_RANGES: Dict[str, Tuple[int, int]] = {
    "seed": (0, 2**31 - 1),
    "random_trees": (0, 2**31 - 1),
    "random_type": (0, 2),
    "mcmc_iters": (1, 10**9),
    "ale_min_family_size": (1, 100_000),
}
_CONFIG_FLOAT_RANGES: Dict[str, Tuple[float, float]] = {
    "local_search": (0.0, 1e9),
    "temperature": (0.0001, 1e6),
    "min_transfer_distance": (0.0, 1e9),
    "threshold_constraints": (THRESHOLD_CONSTRAINTS_MIN, THRESHOLD_CONSTRAINTS_MAX),
    "mcmc_temperature": (MCMC_TEMPERATURE_AUTO, 1e6),
    "checkpoint_interval": (0.1, 1e6),
    "ale_min_support": (0.0, 1.0),
    "adapter_min_endpoint_hit_rate": (0.0, 1.0),
}
_CONFIG_BOOL_FIELDS = (
    "from_ale",
    "ancestor_map",
    "dry_run",
    "html_report",
    "mcmc",
    "incremental",
    "adapter_quiet",
    "force",
)
_CONFIG_STR_FIELDS = (
    "species_tree_path",
    "output_prefix",
    "ale_cache_dir",
    "target_clade",
    "checkpoint_path",
    "constraints_out",
)
_CONFIG_ENUMS: Dict[str, Tuple[Any, ...]] = {
    "ale_source": ("trf", "rec"),
    "ale_parallel": ("process", "thread"),
    "artra_transfer_kind": ("all", "replacing", "additive"),
    "from_tool": (None, "none", "auto", "ale", "ranger", "eccetera", "artra", "alerax"),
    "output_style": tuple(OUTPUT_SUFFIXES),
}


def _is_number(value: Any) -> bool:
    """是否是数值（布尔值在 Python 里也是 int，这里必须排除）。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _config_value_error(key: str, value: Any) -> "ValidationError":
    """构造"配置项取值不合法"的错误信息（``键=值``，供上层套进 i18n 模板）。"""
    return ValidationError(f"{key}={value!r}")


def validate_config_params(params: Dict[str, Any]) -> None:
    """校验从 JSON 读入的参数字典（「打开配置」路径专用）。

    与 :func:`validate_params` 的分工：后者校验 ``api.rank`` 的语义合法性，
    本函数额外校验**类型与 GUI 控件可承载的取值范围**。旧实现把 JSON 值直接塞进
    ``QSpinBox.setValue``：``{"seed": "abc"}`` 抛未捕获 ``TypeError``、
    ``{"seed": 999999999999}`` 抛 ``OverflowError``、``{"threshold_constraints": 5}``
    被静默钳制成 1.0 —— 三种都表现为"界面半加载且没有任何提示"。

    不合法时抛 :class:`ValidationError`，消息形如 ``key=value``。
    """
    for key, (lo, hi) in _CONFIG_INT_RANGES.items():
        if key not in params:
            continue
        value = params[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _config_value_error(key, value)
        if isinstance(value, float) and not value.is_integer():
            raise _config_value_error(key, value)
        if not (lo <= int(value) <= hi):
            raise _config_value_error(key, value)

    for key, (fmin, fmax) in _CONFIG_FLOAT_RANGES.items():
        if key not in params:
            continue
        value = params[key]
        if not _is_number(value) or not (fmin <= float(value) <= fmax):
            raise _config_value_error(key, value)

    for key in ("mcmc_burn_in", "mcmc_thin", "top_k"):
        value = params.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise _config_value_error(key, value)

    for key in _CONFIG_BOOL_FIELDS:
        if key in params and not isinstance(params[key], bool):
            raise _config_value_error(key, params[key])

    for key in _CONFIG_STR_FIELDS:
        value = params.get(key)
        if value is not None and not isinstance(value, str):
            raise _config_value_error(key, value)

    for key, allowed in _CONFIG_ENUMS.items():
        if key in params and params[key] not in allowed:
            raise _config_value_error(key, params[key])

    cons = params.get("constraints_path")
    if cons is not None:
        if isinstance(cons, str):
            pass
        elif isinstance(cons, (list, tuple)):
            if not all(isinstance(c, str) for c in cons):
                raise _config_value_error("constraints_path", cons)
        else:
            raise _config_value_error("constraints_path", cons)


def _default_params() -> Dict[str, Any]:
    """返回 ``collect_params`` 的全默认参数字典。"""
    return {
        "species_tree_path": "",
        "constraints_path": [],
        "seed": 42,
        "local_search": 0.0,
        "temperature": 0.001,
        "random_type": 0,
        "min_transfer_distance": 0,
        "threshold_constraints": 0.0,
        "random_trees": 0,
        "top_k": DEFAULT_NEAR_OPTIMAL_TOP_K,
        "output_prefix": None,
        "from_ale": False,
        "ale_min_support": 0.05,
        "ale_min_family_size": 5,
        "ale_cache_dir": None,
        "ale_source": "trf",
        "ale_parallel": "process",
        "adapter_min_endpoint_hit_rate": DEFAULT_MIN_ENDPOINT_HIT_RATE,
        "adapter_quiet": False,
        "from_tool": None,
        "artra_transfer_kind": "all",
        "target_clade": None,
        "ancestor_map": False,
        "dry_run": False,
        "html_report": True,
        "mcmc": False,
        "mcmc_iters": 1000,
        "mcmc_temperature": MCMC_TEMPERATURE_AUTO,
        "mcmc_burn_in": None,
        "mcmc_thin": None,
        "incremental": True,
        "checkpoint_path": None,
        "checkpoint_interval": 60.0,
        "constraints_out": None,
        "output_style": "short",
        "force": False,
    }


def params_to_cli_command(params: Dict[str, Any]) -> str:
    """将参数字典转换为等效的 CLI 命令字符串，便于复现/分享。

    不含 ``print_summary``（CLI 默认打印）。
    """
    parts: List[str] = ["maxtic-next"]

    # 位置参数
    parts.append(f'"{params["species_tree_path"]}"')
    cons = params["constraints_path"]
    if isinstance(cons, list):
        for c in cons:
            parts.append(f'"{c}"')
    else:
        parts.append(f'"{cons}"')

    # 核心参数
    if params.get("seed") != 42:
        parts.append(f"--seed {params['seed']}")
    if params.get("local_search"):
        parts.append(f"--ls {params['local_search']}")
    if params.get("temperature") and params["temperature"] != 0.001:
        parts.append(f"--t {params['temperature']}")
    if params.get("random_type"):
        parts.append(f"--r {params['random_type']}")
    if params.get("min_transfer_distance"):
        parts.append(f"--d {params['min_transfer_distance']}")
    if params.get("threshold_constraints"):
        parts.append(f"--ts {params['threshold_constraints']}")
    if params.get("random_trees"):
        parts.append(f"--rd {params['random_trees']}")
    # ：近优解收集容量 —— 只在偏离默认（50）时出现在命令预览里
    top_k = params.get("top_k", DEFAULT_NEAR_OPTIMAL_TOP_K)
    if top_k is not None and top_k != DEFAULT_NEAR_OPTIMAL_TOP_K:
        parts.append(f"--near-optimal-top-k {top_k}")
    # 上游适配器：--from 是唯一的工具开关；--from-ale 只在没有 --from 时
    # 作为向后兼容路径出现，避免预览里同时冒出两个语义重复的旗标。
    tool = adapter_tool_of(params)
    if params.get("from_tool"):
        parts.append(f"--from {params['from_tool']}")
    elif params.get("from_ale"):
        parts.append("--from-ale")
    # 每个参数只在"当前工具真的消费它"时才输出：未启用适配器时整段消失，
    # 启用 ALE 时也不该带上它并不读的 --min-endpoint-hit-rate。
    fields = set(adapter_fields_for(tool))
    # 自动检测也可能把输入判成 ARTra，因此它的转移类别同样要出现在可复现命令里
    # （旧实现只给 tool == "artra" 输出，选「自动检测」时该旗标凭空消失）。
    if (
        "transfer_kind" in fields
        and tool in ("artra", "auto")
        and params.get("artra_transfer_kind") != "all"
    ):
        parts.append(f"--artra-transfer-kind {params['artra_transfer_kind']}")
    if "min_support" in fields and params.get("ale_min_support") != 0.05:
        parts.append(f"--ale-min-support {params['ale_min_support']}")
    if "min_family" in fields and params.get("ale_min_family_size") != 5:
        parts.append(f"--ale-min-family-size {params['ale_min_family_size']}")
    if "cache" in fields and params.get("ale_cache_dir"):
        parts.append(f'--ale-cache-dir "{params["ale_cache_dir"]}"')
    if "source" in fields and params.get("ale_source") != "trf":
        parts.append(f"--ale-source {params['ale_source']}")
    if "parallel" in fields and params.get("ale_parallel") != "process":
        parts.append(f"--ale-parallel {params['ale_parallel']}")
    if (
        "hit_rate" in fields
        and params.get("adapter_min_endpoint_hit_rate") is not None
        and params.get("adapter_min_endpoint_hit_rate") != DEFAULT_MIN_ENDPOINT_HIT_RATE
    ):
        parts.append(f"--min-endpoint-hit-rate {params['adapter_min_endpoint_hit_rate']}")
    if "quiet" in fields and params.get("adapter_quiet"):
        parts.append("--quiet-adapters")

    # 剪裁
    if params.get("target_clade"):
        parts.append(f'--target-clade "{params["target_clade"]}"')
    if params.get("ancestor_map"):
        parts.append("--target-clade-ancestor-map")

    # 运行模式
    if params.get("dry_run"):
        parts.append("--dry-run")
    if not params.get("html_report", True):
        parts.append("--no-html")

    # MCMC（温度默认 0.0 == auto；预览须能原样复现，含 burn-in / thin）
    if params.get("mcmc"):
        parts.append("--mcmc")
        if params.get("mcmc_iters") != 1000:
            parts.append(f"--mcmc-iters {params['mcmc_iters']}")
        temp = params.get("mcmc_temperature", MCMC_TEMPERATURE_AUTO)
        if temp != MCMC_TEMPERATURE_AUTO:
            parts.append(f"--mcmc-temperature {temp}")
        if params.get("mcmc_burn_in") is not None:
            parts.append(f"--mcmc-burn-in {params['mcmc_burn_in']}")
        if params.get("mcmc_thin") is not None:
            parts.append(f"--mcmc-thin {params['mcmc_thin']}")

    # 性能
    if not params.get("incremental"):
        parts.append("--no-incremental")
    if params.get("checkpoint_path"):
        parts.append(f'--checkpoint "{params["checkpoint_path"]}"')
    if params.get("checkpoint_interval") != 60.0:
        parts.append(f"--checkpoint-interval {params['checkpoint_interval']}")

    # 两阶段
    if params.get("constraints_out"):
        parts.append(f'-o "{params["constraints_out"]}"')

    # 输出前缀（GUI 与 CLI 预览一致性）
    if params.get("output_prefix"):
        parts.append(f'-p "{params["output_prefix"]}"')

    # 覆盖既有产物（核心 --force）：与 GUI 的运行前覆盖确认同源
    if params.get("force"):
        parts.append("--force")

    # 输出风格
    if params.get("output_style") != "short":
        parts.append(f"--output-style {params['output_style']}")

    return " ".join(parts)
