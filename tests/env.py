"""ALTUI_DEV, TOOLS_DEV and GAME_PAK_FILELIST from config.sh (the checkouts named there), unless they are set already."""
import os, subprocess, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
KEYS = ("ALTUI_DEV", "TOOLS_DEV", "GAME_PAK_FILELIST")
if any(k not in os.environ for k in KEYS):
    if not (ROOT / "config.sh").exists():   # a checkout without the local setup: these tests need the other repos
        raise unittest.SkipTest("no config.sh (see config.example.sh)")
    out = subprocess.run(["bash", "-c", "source config.sh && " + " && ".join('printf "%%s\\n" "$%s"' % k for k in KEYS)], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.split("\n")
    for k, v in zip(KEYS, out): os.environ.setdefault(k, v)
