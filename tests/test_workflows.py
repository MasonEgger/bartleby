# ABOUTME: Tests that the GitHub Actions workflows run the project's own gate.
# Pins `just check` in CI and ahead of the release build and publish jobs.

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

_WORKFLOWS = Path(__file__).parent.parent / ".github" / "workflows"


def _jobs(workflow: str) -> dict[str, Any]:
    """The ``jobs`` mapping of one workflow file."""
    parsed: Any = yaml.safe_load((_WORKFLOWS / workflow).read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    jobs = parsed["jobs"]
    assert isinstance(jobs, dict)
    return jobs


@pytest.mark.parametrize(
    ("workflow", "job"), [("ci.yml", "test"), ("publish.yml", "check")], ids=["ci", "publish"]
)
def test_workflow_runs_the_full_gate(workflow: str, job: str) -> None:
    """The job runs ``just check`` and no part of the gate on its own."""
    commands = [step["run"] for step in _jobs(workflow)[job]["steps"] if "run" in step]
    assert commands == ["uv sync", "just check"]


def test_release_jobs_wait_for_the_gate() -> None:
    """Nothing is built or published until the ``check`` job has passed."""
    jobs = _jobs("publish.yml")
    assert jobs["build"]["needs"] == ["check"]
    assert "check" in jobs["publish"]["needs"]
