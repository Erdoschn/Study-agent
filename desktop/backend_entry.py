"""PyInstaller entry point for the Electron-managed Study Agent API sidecar."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    # The desktop shell owns the writable config/data locations. Keep the
    # bundled application resources read-only and outside the user profile.
    if not os.environ.get("STUDY_AGENT_CONFIG_DIR"):
        raise RuntimeError("STUDY_AGENT_CONFIG_DIR must be provided by the desktop host.")
    if not os.environ.get("STUDY_AGENT_DATA_DIR"):
        raise RuntimeError("STUDY_AGENT_DATA_DIR must be provided by the desktop host.")

    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from examples.study_agent_unified_api import main as run_api

    run_api()


if __name__ == "__main__":
    main()
