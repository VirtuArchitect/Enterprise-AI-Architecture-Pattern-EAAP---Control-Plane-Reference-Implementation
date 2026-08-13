"""Tests for production runtime validation artifacts."""

from __future__ import annotations

import subprocess
import sys


def test_production_runtime_validation_passes() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/validate_production_runtime.py"],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "validated" in result.stdout
