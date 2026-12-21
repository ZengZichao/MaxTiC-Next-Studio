# Security Policy / 安全策略

MaxTiC-Next Studio is research software distributed under the CeCILL-2.1 license without
warranty; see [LICENSE](../LICENSE).
本软件为研究软件，按 CeCILL-2.1 许可按“现状”分发，不附带担保；见 [LICENSE](../LICENSE)。

## Supported versions / 支持的版本

| Version / 版本 | Supported / 是否支持 |
|---|---|
| 0.2.x | Yes / 是 |
| < 0.2.0 | No / 否 |

Only the latest release receives security fixes.
仅对最新发布版本提供安全修复，见 [Releases](https://github.com/ZengZichao/MaxTiC-Next-Studio/releases)。

## Reporting a vulnerability / 报告漏洞

Please do **not** open a public issue for security problems.
请**不要**用公开 issue 报告安全问题。

- Preferred / 优先：GitHub private vulnerability reporting — the
  **Security → Report a vulnerability** button on this repository
  （本仓库 Security 标签页的「私下报告漏洞」入口）。
- Alternative / 备选：email **zengzichao@sjtu.edu.cn**
  （`CITATION.cff` / `pyproject.toml` 中公开的维护者邮箱）。

Please include the version or commit, steps to reproduce, and expected versus actual
behaviour. Do not attach real research data — use a minimal synthetic example.
请注明版本号或提交、复现步骤与预期/实际行为；不要附带真实研究数据，请使用最小合成示例。

You will get an initial response within a week; reporters may request credit
in the release notes.
一周内会给出初步回复；如需在发布说明中致谢请在报告中注明。

## Scope / 适用范围

- **In scope / 范围内**：本仓库的 Studio GUI 与打包代码（`src/maxtic_studio/`、`packaging/`）、
  本仓库发布的构建与分发产物（GitHub Releases 的 macOS `.app` / Linux / Windows 压缩包）、配置文件加载与
  报告/图表导出路径。
- **Out of scope / 范围外**：核心算法包 `MaxTiC-Next` 及其发布产物——请通过核心仓库报告
  （https://github.com/ZengZichao/MaxTiC-Next/security/advisories/new）；第三方依赖
  （PySide6 / Qt、matplotlib 等）——请报告给各自上游项目。