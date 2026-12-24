"""Compiles tests/sweep.cpp to build/sweep.exe."""
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sdk = root.parents[1]
sys.path.insert(0, str(sdk / "tools"))
from build import find_zig  # noqa: E402

out = root / "build" / ("sweep.exe" if os.name == "nt" else "probe")
out.parent.mkdir(exist_ok=True)
sys.exit(subprocess.run(find_zig() + ["c++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-I" + str(sdk / "framework"),
                                      "-o", str(out), str(root / "tests/sweep.cpp")] + sys.argv[1:]).returncode)
