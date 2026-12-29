"""Run all offline tests without an API ID, credentials or a Telegram connection."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = os.environ.copy()
env["PYTHONPATH"] = os.pathsep.join(
    filter(None, [str(root / "app"), env.get("PYTHONPATH")])
)
for test in [
    "test_core.py",
    "test_updates.py",
    "test_emojis.py",
    "test_workspace.py",
    "test_ui.py",
]:
    subprocess.run(
        [sys.executable, "-B", str(root / "tests" / test)],
        cwd=root,
        env=env,
        check=True,
    )
