# promptcost 设计说明

## 解决什么问题

AI CLI 工具（Claude Code / Codex / Gemini CLI / Copilot CLI）的社区反馈高度一致地指向
**成本不透明**：配额消耗快于预期、单次调用成本异常、工具调用无法归因 token、
配置静默失败。各家 CLI 的台账格式不同，也没有一个确定性工具能回答
「哪个工具、哪个会话、哪个项目在花多少钱」。

promptcost 的定位是**可审计账本**，不是又一个模型网关或配额代理：
它不联网、不接管调用、不猜价格，只对你提供的本地 JSON 台账做确定性算术，
并把异常用量变成带位置的可复核结论。

## 设计身份：证据式 + 静默即失败

与本账号其余作品一致，promptcost 遵守两条硬约束：

1. **证据可复核**：每条 finding 必须带 `where`（台账里的 `calls[i] line=N` 或
   `session=X` / `tool=Y`）与 `evidence`（原始数值与比较结果）。
   读者能回到台账自己验证，而不是信任工具的结论。
2. **静默即失败**：任何被跳过、被归零、被忽略的输入，都必须在 `Report.notes`
   或一条带 `where` 的 finding 里可见。**不允许**用「返回空结果」代替「显式报错」。

具体落地：

- 非对象输入 → note「input is not a JSON object; skipped」，不抛异常。
- 缺 `calls` 数组 → note「no 'calls' array found; nothing to audit」，不返回空报告假装没问题。
- 单个调用不是对象 → note 指明下标，并计入 scanned，不静默跳过。
- 缺失 token / 成本字段 → 按 0 归一化，同时触发 PC001（零 token 调用），
  让「数据缺失」本身成为一条可见结论。
- 所有计算（按工具 / 会话 / 项目聚合）都是累加，不写死任何数值。

## 双出口一致性

`--format text` 与 `--format json` 共用同一份 `Report` 对象，
`_render_text` 与 `_render_json` 只做呈现，不做选择与校验。
因此同一命令同一输入必然给出同一结论，不会出现
「文本分支做了归一化、JSON 分支裸栈」的同源缺陷。

`gate_reached()` 显式兼容 `Finding` 对象与 `dict` 两种形状
（`__main__` 传对象、测试传 dict），两种调用路径走同一套严重度比较。

## 规则设计

| 规则 | 严重度 | 判定 |
|---|---|---|
| PC001 | critical | 该次调用 token 总数 ≤ 0 |
| PC002 | high | 单次调用 token > `--per-call-ceiling` |
| PC003 | high | 某会话 token 累计 > `--per-session-ceiling` |
| PC004 | medium | 调用缺少 `session` 标签，成本无法归组 |
| PC005 | medium | 占比最高的工具 token 份额 ≥ `--dominant-share`（且工具数 ≥ 2） |
| PC006 | low | 调用有 session 但缺 `project` 标签 |

PC005 限定工具数 ≥ 2，避免「台账里只有一种工具」这种正常场景被误报为占比失衡。

## 成本计算

- 优先使用台账里显式给出的 `cost`。
- 若 `cost` 缺失但有 token 数，且 `rates` 里给出该工具单价，
  则用 `input_tokens × input_rate + output_tokens × output_rate` 补算。
- **不内置任何厂商定价**：价格属于外部事实，会变化，工具不做假设。
  需要准确金额时请在台账或 `rates` 里提供。

## 已知限制

- 不采集台账：promptcost 只读文件，采集器需要你自己写或从 CLI 导出。
- 不感知厂商定价与套餐变更。
- 阈值是通用起点，请按预算覆盖。
- 真实台账含项目名与调用量，属本地敏感数据，提交前请脱敏。
