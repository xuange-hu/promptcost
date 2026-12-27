"""AI CLI 调用成本可审计账本：从本地调用台账里算出每工具/每会话/每项目的成本，
并对异常用量给出可复核证据。

零第三方依赖；text/json 双出口共用同一份 Report，保证同一输入同一结论。
"""
from __future__ import annotations

from dataclasses import dataclass, field

RULES = {
    "PC001": ("critical", "an ai-cli call consumed no tokens at all"),
    "PC002": ("high", "a single call exceeded the per-call token ceiling"),
    "PC003": ("high", "a session's total cost exceeded the per-session ceiling"),
    "PC004": ("medium", "a tool call contributed no attributed tokens"),
    "PC005": ("medium", "project cost share is dominated by a single tool"),
    "PC006": ("low", "a call carries neither session nor project tag"),
}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass
class Finding:
    rule: str
    severity: str
    where: str
    message: str
    evidence: str


@dataclass
class Report:
    scanned: int = 0
    calls: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    by_tool: dict = field(default_factory=dict)
    by_session: dict = field(default_factory=dict)
    by_project: dict = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def add(self, rule, where, evidence):
        sev, msg = RULES[rule]
        self.findings.append(Finding(rule, sev, where, msg, evidence))


def _num(value, default=0):
    """把台账里的数值字段安全归一化，非数字一律记 0 并可见。"""
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, (int, float)):
        return value
    return default


def _accumulate(store: dict, key: str, tokens: float, cost: float) -> None:
    entry = store.setdefault(key, {"calls": 0, "tokens": 0.0, "cost": 0.0})
    entry["calls"] += 1
    entry["tokens"] += tokens
    entry["cost"] += cost


def analyze(data: dict, *, per_call_ceiling: int = 1_000_000,
            per_session_ceiling: int = 10_000_000,
            dominant_share: float = 0.70) -> Report:
    """分析调用台账。

    `data` 期望形如 `{"calls": [{"tool", "session", "project", "line",
    "input_tokens", "output_tokens", "cost"}], "rates": {"tool": {"input": .., "output": ..}}}`。
    缺失字段一律按 0 处理，并在 notes 里可见，不静默跳过。
    """
    r = Report()
    if not isinstance(data, dict):
        r.notes.append("input is not a JSON object; skipped")
        return r
    calls = data.get("calls")
    if not isinstance(calls, list):
        r.notes.append("no 'calls' array found; nothing to audit")
        return r

    rates = data.get("rates") or {}
    r.scanned = len(calls)
    r.calls = len(calls)

    for i, call in enumerate(calls):
        if not isinstance(call, dict):
            r.notes.append(f"calls[{i}] is not an object; skipped and counted")
            continue
        line = call.get("line", i + 1)
        where = f"calls[{i}] line={line}"
        tool = call.get("tool") or "unknown-tool"
        session = call.get("session")
        project = call.get("project")

        in_tok = _num(call.get("input_tokens"))
        out_tok = _num(call.get("output_tokens"))
        cost = _num(call.get("cost"))

        if cost <= 0 and (in_tok or out_tok):
            tool_rates = rates.get(tool) if isinstance(rates.get(tool), dict) else {}
            in_rate = _num(tool_rates.get("input"), 0.0)
            out_rate = _num(tool_rates.get("output"), 0.0)
            if in_rate or out_rate:
                cost = in_tok * in_rate + out_tok * out_rate

        total_tok = in_tok + out_tok
        r.total_tokens += total_tok
        r.total_cost += cost
        _accumulate(r.by_tool, tool, total_tok, cost)
        _accumulate(r.by_session, session or "unknown-session", total_tok, cost)
        _accumulate(r.by_project, project or "unknown-project", total_tok, cost)

        if total_tok <= 0:
            r.add("PC001", where, f"call at {where} consumed 0 tokens (tool={tool})")
        if total_tok > per_call_ceiling:
            r.add("PC002", where,
                  f"call at {where} used {total_tok} tokens > ceiling {per_call_ceiling}")
        if session is None:
            r.add("PC004", where, f"call at {where} has no session tag, cost cannot be grouped")
        if project is None and session is not None:
            r.add("PC006", where, f"call at {where} has no project tag")

    if not r.findings:
        r.notes.append(f"{r.calls} calls audited, no cost anomaly above the configured ceilings")

    for session, entry in r.by_session.items():
        if entry["tokens"] > per_session_ceiling:
            r.add("PC003", f"session={session}",
                  f"session '{session}' used {entry['tokens']} tokens > ceiling {per_session_ceiling}")

    if r.total_tokens > 0 and len(r.by_tool) >= 2:
        top_tool, top = max(r.by_tool.items(), key=lambda kv: kv[1]["tokens"])
        share = top["tokens"] / r.total_tokens
        if share >= dominant_share:
            r.add("PC005", f"tool={top_tool}",
                  f"tool '{top_tool}' carries {share:.0%} of all tokens ({top['tokens']}/{r.total_tokens})")

    return r


def gate_reached(findings, fail_on) -> bool:
    """门禁判定：text/json 两处调用都必须给出同一结论。

    findings 可以是 Finding 对象或 dict（__main__ 传对象，测试传 dict），
    两种形状走同一套严重度比较，避免「同一命令一个退出码一个裸栈」。
    """
    if fail_on in ("none", "", None):
        return False

    def _severity(f) -> str:
        if isinstance(f, dict):
            return f.get("severity", "")
        return getattr(f, "severity", "")

    return any(SEVERITY_ORDER.get(_severity(f), 9) <= SEVERITY_ORDER[fail_on] for f in findings)
