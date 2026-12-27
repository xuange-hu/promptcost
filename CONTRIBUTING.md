# Contributing to promptcost

感谢你愿意为 promptcost 贡献。这是一个零依赖的 AI CLI 调用成本审计工具，
所有结论都必须可复核，请按下面的节奏提交。

## 开发环境

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -e .
python -m pytest -q -o addopts=
```

零第三方运行时依赖；测试只用标准库 `pytest`。

## 提交前必须通过

1. **全量测试**：`python -m pytest -q -o addopts=` 全绿。
2. **双出口一致**：新增任何分析逻辑，必须保证 `--format text` 与 `--format json`
   给出同一份 `Report`，且计数逐字一致（见 `tests/test_promptcost.py` 的
   `test_text_and_json_report_agree_on_counts`）。
3. **静默即失败**：任何被跳过、被忽略、被归零的输入，都必须在 `Report.notes`
   或一条带 `where` 的 finding 里可见。**不允许**用「返回空结果」代替「显式报错」。
4. **证据可复核**：每条 finding 必须带 `where`（台账里的行号/键）与 `evidence`
   （原始数值），让人能回到台账自己验证。
5. **README 同步**：改了行为、阈值默认值、CLI 参数，就必须同步 README 的
   三步跑通与样本输出。**不要手写样本**——用真实 CLI 输出回填。

## 新增规则的步骤

1. 在 `_core.py` 的 `RULES` 里登记规则 ID、严重度与一句英文描述。
2. 在 `analyze()` 里补判定逻辑，命中时调用 `r.add(rule, where, evidence)`。
3. 在 `tests/test_promptcost.py` 补至少一个 fixture 用例，确保该规则真实可触发。
4. 更新 `config/promptcost.json` 夹具，让新规则能真实命中（不要构造永远不命中的规则）。
5. 用真实 CLI 输出重建 README 的样本片段。

## 分支与提交

- 分支名：`feat/<简短描述>` 或 `fix/<简短描述>`。
- 提交信息用祈使句，中文或英文均可，不要写「update」这类无信息量提交。
- 不要强制推送、不要修改历史提交；有冲突走 rebase 后与维护者确认。

## 安全与合规

- promptcost 只读**本地台账文件**，不联网、不上传、不收集遥测。
- 台账里可能含项目名与调用量，属于你自己的本地数据；提交前请确认夹具里没有
  真实凭据或他人隐私信息。
- 不做任何绕过付费/会员/地域限制的能力。
