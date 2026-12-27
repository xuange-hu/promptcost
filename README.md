# promptcost
[![Tests](https://img.shields.io/badge/tests-10%20passing-brightgreen.svg)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org)

**一句话：把 AI CLI 的每次调用按「工具 / 会话 / 项目」记账，用一条命令产出可复核的成本账本，专治「用量配额不透明、不知道哪个工具在烧钱」。**
零依赖 Python 3.10+；text/json 双出口共用同一份 Report；每条结论带台账行号与原始数值，可自己回去验证，不是信任。

## Why

Claude Code、Codex、Gemini CLI、Copilot CLI 的社区反馈里，**跨工具一致的痛点不是模型能力，而是成本不透明**：
周配额异常跳变、单次调用烧掉几千美元、工具调用无法归因 token、配置静默失败。
问题在于各家 CLI 的用量台账格式不统一、也没有一个工具能把「谁在什么时候花了多少钱」算清楚并给出证据。

promptcost 只读一份**本地 JSON 台账**（你自己从 CLI 导出或自己记录），
用确定性的算术算出分维度成本，并对异常用量给出带行号的告警：

- **按工具**：哪个工具烧了最多的 token 与钱
- **按会话**：哪个会话超出预算上限
- **按项目**：哪个项目在占用成本
- **异常告警**：单次调用超上限、会话超上限、工具成本占比失衡、零 token 调用、缺归因标签

## 三步跑通

```bash
cd promptcost
pip install -e .
promptcost --input config/promptcost.json --fail-on high
```

真实输出（来自 `config/promptcost.json` 夹具，未做任何修饰）：

```text
promptcost report
  calls      : 6
  total_tokens: 13680000
  total_cost : 48.2450
  by_tool   :
    claude-code        calls=3     tokens=13665000.0 cost=48.2190
    codex              calls=2     tokens=15000.0    cost=0.0260
    gemini-cli         calls=1     tokens=0.0       cost=0.0000
  by_session:
    sess-002           calls=2     tokens=13650000.0 cost=48.1500
    sess-001           calls=2     tokens=25000.0    cost=0.0850
    sess-004           calls=1     tokens=5000.0     cost=0.0100
    sess-003           calls=1     tokens=0.0       cost=0.0000
  findings   :
  [critical] PC001 calls[4] line=3 an ai-cli call consumed no tokens at all
             evidence: call at calls[4] line=3 consumed 0 tokens (tool=gemini-cli)
  [high    ] PC002 calls[2] line=7 a single call exceeded the per-call token ceiling
             evidence: call at calls[2] line=7 used 9500000 tokens > ceiling 1000000
  [high    ] PC002 calls[3] line=23 a single call exceeded the per-call token ceiling
             evidence: call at calls[3] line=23 used 4150000 tokens > ceiling 1000000
  [high    ] PC003 session=sess-002 a session's total cost exceeded the per-session ceiling
             evidence: session 'sess-002' used 13650000.0 tokens > ceiling 10000000
  [low     ] PC006 calls[4] line=3 a call carries neither session nor project tag
             evidence: call at calls[4] line=3 has no project tag
  [medium  ] PC005 tool=claude-code project cost share is dominated by a single tool
             evidence: tool 'claude-code' carries 100% of all tokens (13665000.0/13680000)
```

## 中文快速入门

1. **准备台账**：把 AI CLI 的调用记录导出成 JSON，至少包含 `calls` 数组。
   每个调用至少要有 `tool`、`input_tokens`、`output_tokens`、`cost`，
   建议再带 `session`（会话 ID）与 `project`（项目名）。
   如果台账只有 token 数没有金额，可在 `rates` 里给出每工具的输入/输出单价，
   promptcost 会自己算成本，**不会静默记 0**。
2. **跑审计**：`promptcost --input ledger.json`，看 text 报告。
3. **接门禁**：`promptcost --input ledger.json --fail-on high`，
   出现 high 及以上结论时退出码为 1，可直接放进 CI 或定时任务。

**双出口一致**：`--format json` 与 `--format text` 共用同一份 Report，
计数、成本、结论逐字一致——同一条命令不会一个退出 0、一个裸栈。

## 规则

| 规则 | 严重度 | 含义 |
|---|---|---|
| PC001 | critical | 某次调用 token 数为 0，成本无从谈起 |
| PC002 | high | 单次调用超过每次 token 上限 |
| PC003 | high | 某会话总 token 超过每次会话上限 |
| PC004 | medium | 某次调用没有会话标签，成本无法归组 |
| PC005 | medium | 单个工具占用了过高的 token 份额 |
| PC006 | low | 某次调用没有项目标签 |

## CLI

```text
promptcost --input LEDGER.json [--format text|json]
           [--fail-on none|critical|high|medium|low]
           [--per-call-ceiling N] [--per-session-ceiling N] [--dominant-share F]
```

## 台账格式

```json
{
  "rates": {
    "claude-code": { "input": 3.0e-6, "output": 1.5e-5 },
    "codex": { "input": 2.0e-6, "output": 8.0e-6 }
  },
  "calls": [
    {
      "tool": "claude-code",
      "session": "sess-001",
      "project": "vehsec",
      "line": 12,
      "input_tokens": 12000,
      "output_tokens": 3000,
      "cost": 0.069
    }
  ]
}
```

- `rates`：可选。给出后，缺失 `cost` 的调用会用 token × 单价补算。
- `line`：可选，缺失时按数组下标回填，保证每条结论都有可回查的位置。
- 缺失字段一律按 0 处理，并**写入 notes 或一条带 where 的 finding**，不静默跳过。

## 已知限制

- promptcost **不联网、不读取任何 CLI 内部状态**，只读你提供的 JSON 台账；
  台账的采集与导出需要你自己完成。
- 成本按台账里的 `cost` 字段或 `rates` 单价计算，**不内置任何厂商定价**，
  定价变化请更新 `rates`，工具不会替你假设价格。
- 阈值默认值（每次 1,000,000 token、每会话 10,000,000 token、工具占比 70%）
  是通用起点，请按自己的预算用 CLI 参数覆盖。
- 台账里若含真实项目名与调用量，属于本地敏感数据，请勿把未脱敏的真实台账提交进仓库。

## 开发

```bash
pip install -e .
python -m pytest -q -o addopts=
```

零第三方运行时依赖；测试只用标准库 `pytest`。设计细节见 [docs/DESIGN.md](docs/DESIGN.md)，
版本历史见 [CHANGELOG.md](CHANGELOG.md)，贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## License

MIT
