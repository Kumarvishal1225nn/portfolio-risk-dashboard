"""Load → SQL risk queries → Python analytics + reconciliation → Power BI package → interview guide."""
import subprocess
import sys

for s in ["01_load.py", "02_run_sql.py", "03_risk_python.py", "04_powerbi_package.py", "05_interview_guide.py"]:
    print(">>>", s)
    subprocess.run([sys.executable, f"src/{s}"], check=True, stdout=subprocess.DEVNULL)
print("done")
