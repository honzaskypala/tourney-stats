#!/usr/bin/env python3
"""Regression tests of the data rules (the examples agreed with the user, see CLAUDE.md).

    python3 tests/run.py            # all tests
    python3 tests/run.py formats    # only tests whose module or function name contains "formats"

Plain functions with `assert` in tests/test_*.py – no test framework needed, runs on Python 3.6.
The tests use neither the internet nor data/tourney.sqlite (sources are tested on an in-memory database).
"""
import contextlib
import importlib
import io
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)


def main():
    pattern = sys.argv[1] if len(sys.argv) > 1 else ""
    passed, failed = 0, []
    for fname in sorted(os.listdir(HERE)):
        if not (fname.startswith("test_") and fname.endswith(".py")):
            continue
        module = importlib.import_module(fname[:-3])
        for name in sorted(n for n in vars(module) if n.startswith("test_")):
            if pattern not in f"{module.__name__}.{name}":
                continue
            out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out):      # the code under test prints progress; keep it quiet
                    getattr(module, name)()
                passed += 1
            except Exception:  # noqa: BLE001 – report every failure, then go on
                failed.append(f"{module.__name__}.{name}")
                print(f"FAIL {module.__name__}.{name}\n{traceback.format_exc()}{out.getvalue()}")
    print(f"{passed} passed, {len(failed)} failed" + (": " + ", ".join(failed) if failed else ""))
    sys.exit(1 if failed or not passed else 0)


if __name__ == "__main__":
    main()
