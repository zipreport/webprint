#!/usr/bin/env python3
"""Deprecated entry point; kept for compatibility.

Run `tests/run_all.py` (or `scripts/webprint-test.sh`) instead.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_policy  # noqa: E402

if __name__ == "__main__":
    sys.exit(test_policy.main())
