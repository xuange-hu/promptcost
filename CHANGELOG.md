# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [0.1.0] - 2026-12-27

### 新增
- 首次发布：从本地 JSON 台账审计 AI CLI 调用成本。
- 按工具 / 会话 / 项目三个维度聚合调用次数、token 数与成本。
- 六条规则：PC001（零 token 调用）、PC002（单次调用超上限）、
  PC003（会话超上限）、PC004（缺会话标签）、PC005（工具占比失衡）、
  PC006（缺项目标签）。
- `--format text|json` 双出口共用同一份 Report，保证同一输入同一结论。
- `--fail-on none|critical|high|medium|low` 门禁，可接 CI。
- `--per-call-ceiling` / `--per-session-ceiling` / `--dominant-share`
  阈值可覆盖，默认值为通用起点。
- `rates` 单价表：台账缺 `cost` 时按 token × 单价补算，不静默记 0。
- `gate_reached()` 同时兼容 `Finding` 对象与 `dict`，text/json 两处调用结论一致。
- 完整 README（英文主张 + 中文快速入门）、CONTRIBUTING、CI、LICENSE。

### 修复（发布前实测发现）
- `gate_reached()` 原先用下标访问，传入 `Finding` 对象会抛
  `TypeError`，导致 `--fail-on` 分支裸栈退出——已改为兼容两种形状。
- PC005 在「台账只有一种工具」的正常场景误报占比失衡——已加工具数 ≥ 2 前置条件。
- 夹具 `sess-002` 原先不足以触发 PC003——已调整数值，使规则真实可命中而非永远不触发。

### 已知限制
- 不联网、不采集台账，只读本地 JSON 文件。
- 不内置厂商定价，金额依赖台账或 `rates`。
- 阈值默认值为通用起点，请按预算覆盖。
