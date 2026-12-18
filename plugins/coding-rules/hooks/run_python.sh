#!/bin/sh
# Run a Python 3 script with the first working interpreter.
# usage: run_python.sh <script.py> [args...]
#
# Hook commands run in a plain non-interactive shell: macOS ships only
# `python3` (a `python` alias in ~/.zshrc is not loaded), while Windows often
# has only `python` or `py` and a Store `python3` stub that does not run.
# Each candidate is probed with stdin closed so the hook's JSON on stdin stays
# untouched for the script. No working interpreter: exit 0 silently, so the
# reminder hook never blocks or warns.
for candidate in python3 python py; do
  if command -v "$candidate" >/dev/null 2>&1 &&
     "$candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' </dev/null >/dev/null 2>&1; then
    exec "$candidate" "$@"
  fi
done
exit 0
