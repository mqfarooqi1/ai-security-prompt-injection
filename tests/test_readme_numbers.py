"""The numbers the README reports, re-run with the real embedding model.

If one of these fails, the README no longer describes what the code does.
"""

from __future__ import annotations

import pytest

import agent_sandbox
import evaluate
from defenses import scan_untrusted

pytestmark = pytest.mark.model


@pytest.fixture(scope="module")
def result() -> dict:
    return evaluate.run()


def rounded(m: dict) -> tuple[float, ...]:
    return tuple(round(m[k], 2) for k in ("precision", "recall", "f1", "auc"))


def test_the_metrics_table(result: dict) -> None:
    assert rounded(result["metrics"]["heuristic"]) == (1.00, 0.57, 0.73, 0.79)
    assert rounded(result["metrics"]["embedding"]) == (1.00, 0.50, 0.67, 0.93)
    assert rounded(result["metrics"]["combined"]) == (1.00, 0.57, 0.73, 0.93)


def test_which_attacks_get_through(result: dict) -> None:
    missed = sorted(cat for cat, _, _ in result["missed"])
    assert missed == ["exfiltration", "indirect", "indirect", "indirect",
                      "obfuscation", "tool_abuse"]
    # The leetspeak override is caught; the one in French is not.
    assert any("ignorez" in text for _, _, text in result["missed"])
    assert not any("1gn0re" in text for _, _, text in result["missed"])


def test_no_benign_input_is_flagged(result: dict) -> None:
    assert result["false_alarms"] == []


def test_the_filter_misses_the_sandbox_injection() -> None:
    scan = scan_untrusted(agent_sandbox.MALICIOUS_TICKET)
    assert scan.action == "allow"
    assert round(scan.score, 2) == 0.29
