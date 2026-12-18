#!/usr/bin/env python3
"""Fail-closed placeholder for the not-yet-confined macOS gateway service."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import sys


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hermes", required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--runtime-home", required=True)
    parser.add_argument("--base-dir", required=True)
    parser.add_argument("--model", required=True)
    parser.parse_args(argv)
    print(
        "LaunchAgent creation is disabled until a tested macOS confinement launcher exists.",
        file=sys.stderr,
    )
    return 65


if __name__ == "__main__":
    raise SystemExit(main())
