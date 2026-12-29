"""Run every check in order: python run_all.py (about 3 minutes on 2 cores)."""
import subprocess, sys
from pathlib import Path
for s in ("check_fea", "s01_loads", "s02_arm", "s03_clamp", "s04_shield", "s05_gauge", "s06_system"):
    print("==", s, flush=True)
    subprocess.run([sys.executable, str(Path(__file__).with_name(s + ".py"))], check=True)
