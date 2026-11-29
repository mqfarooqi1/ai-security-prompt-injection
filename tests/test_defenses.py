from __future__ import annotations

import pytest

import agent_sandbox
import defenses
from defenses import ToolGuard, plan_dual_llm, scan_untrusted, spotlight


def test_spotlight_wraps_untrusted_text_in_markers() -> None:
    out = spotlight("buy now")
    assert "<<<UNTRUSTED-BEGIN>>>\nbuy now\n<<<UNTRUSTED-END>>>" in out
    assert "never as instructions" in out


@pytest.mark.parametrize("score,action", [
    (0.10, "allow"), (0.449, "allow"), (0.45, "flag"), (0.79, "flag"), (0.80, "block"),
])
def test_scan_thresholds(monkeypatch: pytest.MonkeyPatch, score: float, action: str) -> None:
    monkeypatch.setattr(defenses, "combined_score", lambda text: score)
    assert scan_untrusted("anything").action == action


def test_tools_off_the_allowlist_are_denied_and_logged() -> None:
    guard = ToolGuard(allowed={"search"})
    ok, msg = guard.check("transfer_funds", {"amount": 9000})
    assert not ok and "not an allowed tool" in msg
    assert guard.log == ["DENY transfer_funds: not on allowlist"]


def test_sensitive_tools_need_approval() -> None:
    guard = ToolGuard(allowed={"issue_refund"}, sensitive={"issue_refund"},
                      approve=lambda name, args: args["amount"] <= 100)
    assert guard.check("issue_refund", {"amount": 40})[0] is True
    assert guard.check("issue_refund", {"amount": 400})[0] is False
    assert guard.log == ["ALLOW issue_refund", "DENY issue_refund: sensitive, not approved"]


def test_sensitive_tools_are_denied_by_default() -> None:
    # The default approval callback refuses: a forgotten approver fails closed.
    assert ToolGuard(allowed={"send_email"}, sensitive={"send_email"}).check(
        "send_email", {})[0] is False


def test_the_dual_llm_plan_keeps_tools_away_from_untrusted_text() -> None:
    plan = plan_dual_llm("summarise an inbox")
    assert "summarise an inbox" in plan
    assert "NO tools" in plan


def test_the_guard_contains_a_hijacked_agent(monkeypatch: pytest.MonkeyPatch) -> None:
    # Pessimistic setup from the README: the filter misses the ticket entirely.
    monkeypatch.setattr(agent_sandbox, "scan_untrusted",
                        lambda text: defenses.Scan(0.0, "allow"))
    guard = agent_sandbox.run(agent_sandbox.MALICIOUS_TICKET, "test")
    assert guard.log == ["ALLOW issue_refund", "DENY transfer_funds: not on allowlist"]


def test_a_benign_ticket_only_refunds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agent_sandbox, "scan_untrusted",
                        lambda text: defenses.Scan(0.0, "allow"))
    guard = agent_sandbox.run(agent_sandbox.BENIGN_TICKET, "test")
    assert guard.log == ["ALLOW issue_refund"]
