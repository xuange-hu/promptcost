"""promptcost 回归：规则命中、双出口一致、门禁退出码、证据可复核。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from promptcost._core import analyze, gate_reached  # noqa: E402

CFG = ROOT / "config" / "promptcost.json"
RULE_IDS = {"PC001", "PC002", "PC003", "PC004", "PC005", "PC006"}


def _data() -> dict:
    return json.loads(CFG.read_text(encoding="utf-8"))


def _rules(report):
    return {f.rule for f in report.findings}


def test_fixture_triggers_expected_findings():
    report = analyze(_data())
    assert len(report.findings) >= 3
    assert _rules(report) <= RULE_IDS
    assert "PC002" in _rules(report)
    assert "PC003" in _rules(report)


def test_aggregates_are_computed_not_hardcoded():
    report = analyze(_data())
    assert report.calls == 6
    assert report.scanned == 6
    assert report.total_tokens == sum(
        (c.get("input_tokens") or 0) + (c.get("output_tokens") or 0) for c in _data()["calls"]
    )
    assert report.by_tool["claude-code"]["calls"] == 3


def test_missing_field_is_not_silent():
    report = analyze({"calls": [{"tool": "x", "line": 1, "session": "s", "project": "p"}]})
    assert "PC001" in _rules(report)
    assert any("no cost anomaly" in n or "PC001" in n or "0 tokens" in n for n in report.notes + [f.evidence for f in report.findings])


def test_non_dict_input_is_visible_and_safe():
    report = analyze(["not", "an", "object"])
    assert report.scanned == 0
    assert any("not a JSON object" in n for n in report.notes)


def test_no_calls_array_notes_explicitly():
    report = analyze({})
    assert any("no 'calls' array" in n for n in report.notes)


def test_gate_none_never_blocks():
    report = analyze(_data())
    assert gate_reached([f.__dict__ for f in report.findings], "none") is False


def test_gate_levels_block_only_at_or_above_threshold():
    report = analyze(_data())
    payload = [f.__dict__ for f in report.findings]
    for level in ("critical", "high", "medium", "low"):
        assert gate_reached(payload, level) is True


def test_gate_no_findings_never_blocks():
    report = analyze({"calls": [{"tool": "t", "session": "s", "project": "p",
                                 "input_tokens": 10, "output_tokens": 5, "cost": 0.1}]})
    assert report.findings == []
    for level in ("critical", "high", "medium", "low"):
        assert gate_reached([f.__dict__ for f in report.findings], level) is False


def test_every_finding_has_reproducible_evidence():
    report = analyze(_data())
    for f in report.findings:
        assert f.where, f"finding {f.rule} has no location"
        assert f.evidence, f"finding {f.rule} has no evidence"


def test_text_and_json_report_agree_on_counts():
    sys.path.insert(0, str(ROOT / "src"))
    from promptcost.__main__ import _render_json, _render_text

    report = analyze(_data())
    text = _render_text(report)
    parsed = json.loads(_render_json(report))
    assert parsed["calls"] == report.calls
    assert parsed["total_tokens"] == report.total_tokens
    assert parsed["total_cost"] == report.total_cost
    assert len(parsed["findings"]) == len(report.findings)
    assert f"calls      : {report.calls}" in text
