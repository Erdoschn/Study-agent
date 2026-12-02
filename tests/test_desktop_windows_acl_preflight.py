from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "desktop" / "scripts" / "windows-acl-preflight.mjs"


@pytest.mark.skipif(os.name != "nt", reason="Windows ACL preflight test")
def test_windows_acl_preflight_rejects_low_integrity_and_accepts_medium(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("Node.js is not installed")

    set_low = subprocess.run(
        [
            "icacls.exe",
            str(tmp_path),
            "/setintegritylevel",
            "(OI)(CI)L",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if set_low.returncode != 0:
        pytest.skip("The Windows runner cannot set a disposable Low Integrity label")

    try:
        blocked = subprocess.run(
            ["node", str(SCRIPT), str(tmp_path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        combined = blocked.stdout + blocked.stderr
        assert blocked.returncode != 0, combined
        assert "Low Mandatory Integrity label" in combined
        assert str(tmp_path) in combined
    finally:
        subprocess.run(
            [
                "icacls.exe",
                str(tmp_path),
                "/setintegritylevel",
                "(OI)(CI)M",
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    allowed = subprocess.run(
        ["node", str(SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr
