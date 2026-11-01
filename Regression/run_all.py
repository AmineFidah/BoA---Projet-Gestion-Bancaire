"""Run steps 1-8 in order and keep the full console output in results/report.txt.
Usage (from any folder):  python3 regression_check/run_all.py
"""
import glob
import os
import subprocess
import sys

import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
scripts = sorted(glob.glob(os.path.join(here, "0[1-8]_*.py")))
log = []
for s in scripts:
    r = subprocess.run([sys.executable, s], cwd=here, capture_output=True, text=True)
    log.append(r.stdout + r.stderr)
    print(r.stdout + r.stderr)
    if r.returncode != 0:
        sys.exit(f"{os.path.basename(s)} failed")
with open(os.path.join(here, "results", "report.txt"), "w") as f:
    f.write("\n".join(log))
checks = pd.concat([pd.read_csv(p) for p in sorted(glob.glob(os.path.join(here, "results", "0*_checks.csv")))])
checks.to_csv(os.path.join(here, "results", "all_checks.csv"), index=False)
print(checks.result.value_counts().to_string())
