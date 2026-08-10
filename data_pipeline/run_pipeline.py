"""
run_pipeline.py — Orchestrates scrape -> clean -> load into SQLite.

Run:
    python run_pipeline.py

After this completes, open queries.ipynb to run the required SQL queries
against zepto.db and the pandas equivalence checks.
"""

import subprocess
import sys

STEPS = ["scrape.py", "clean.py", "load_db.py"]


def main():
    for step in STEPS:
        print(f"\n=== Running {step} ===")
        result = subprocess.run([sys.executable, step])
        if result.returncode != 0:
            print(f"Pipeline stopped: {step} failed.")
            sys.exit(1)
    print("\nPipeline complete. See zepto.db, then run queries.ipynb.")


if __name__ == "__main__":
    main()
