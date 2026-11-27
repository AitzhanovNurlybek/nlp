"""Reproduce the project end to end, on any OS.

    python run_all.py              # data -> split -> evaluate with the committed models (~5 min)
    python run_all.py --train      # ... and retrain all four models first (~1.5 h on a 6-core CPU)

Steps
  1. download the forum data (266 MB, not stored in git: licence not stated)
  2. build the dataset and the leakage-free split; check it is identical to the
     committed data/processed/split_ids.csv
  3. (--train) train the two baselines and the two Transformers
  4. evaluate every model on the held-out splits -> results/
Logs go to results/logs/.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "results" / "logs"


def run(name, *args):
    LOGS.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {name}", flush=True)
    with open(LOGS / f"{name}.log", "w", encoding="utf-8") as log:
        p = subprocess.Popen([sys.executable, "-u", *args], cwd=ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in p.stdout:
            print(line, end="")
            log.write(line)
        if p.wait() != 0:
            sys.exit(f"step '{name}' failed — see results/logs/{name}.log")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true", help="retrain all models (slow)")
    a = ap.parse_args()
    run("fetch_medqa", "scripts/fetch_medqa.py")
    run("prepare_data", "scripts/prepare_data.py")
    if a.train:
        for cfg in ["urgency_baseline", "doctor_baseline", "urgency_transformer", "doctor_transformer"]:
            run(cfg, "train.py", "--config", f"configs/{cfg}.json")
    run("evaluate", "evaluate.py")
    print("\nDone. Results: results/results_table.md · demo: streamlit run app.py")


if __name__ == "__main__":
    main()
