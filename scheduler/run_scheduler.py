# scheduler/run_scheduler.py
# ---------------------------------------------------------
# Entry point invoked by GitHub Actions every morning.
# Thin wrapper that simply calls the main pipeline in
# daily_brief.py and handles any top-level errors.
#
# GitHub Actions runs: python scheduler/run_scheduler.py
# This keeps the workflow file clean and all logic in Python.
# ---------------------------------------------------------
