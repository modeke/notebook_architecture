#!/usr/bin/env python3
"""
add_year.py
-----------
Adds a new year to an existing notebook without touching existing files.
Uses the shared lib.core module.

Usage:
    python3 add_year.py --year 2027
    python3 add_year.py --year 2027 --root /path/to/notebook
    python3 add_year.py --year 2027 --months 1,2,3
"""

import os
import sys
import argparse
import calendar
import importlib.util

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lib.core import NOTEBOOK_PATH, THEMES, MONTHS, make_dir, validate_year


def _load_build_year():
    """
    Robustly load build_year from scripts/generate.py regardless of the
    working directory the caller used to invoke this script.
    """
    scripts_dir   = os.path.dirname(os.path.abspath(__file__))
    generate_path = os.path.join(scripts_dir, "generate.py")

    if not os.path.isfile(generate_path):
        print(f"Error: generate.py not found at {generate_path}")
        print("Keep generate.py in the same scripts/ directory as add_year.py.")
        sys.exit(1)

    spec   = importlib.util.spec_from_file_location("generate", generate_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_year


def main():
    parser = argparse.ArgumentParser(description="Add a new year to an existing notebook.")
    parser.add_argument("--year",   type=int, required=True, help="Year to add, e.g. 2027")
    parser.add_argument("--root",   default=None,
                        help="Override NOTEBOOK_PATH from .env (optional)")
    parser.add_argument("--months", default=None,
                        help="Months to include, e.g. 1,2,3 (default: all 12)")
    args = parser.parse_args()

    validate_year(args.year, parser)

    root   = os.path.expanduser(args.root) if args.root else NOTEBOOK_PATH
    months = (
        [int(m.strip()) for m in args.months.split(",")]
        if args.months
        else list(range(1, 13))
    )

    if not os.path.exists(root):
        print(f"Error: Notebook root not found: {root}")
        print("Run generate.py first to create the base structure.")
        sys.exit(1)

    year_path = os.path.join(root, str(args.year))
    if os.path.exists(year_path):
        print(f"  Folder '{args.year}' already exists — skipping existing files, "
              "adding missing ones only.")

    print(f"\nNotebook : {root}")
    print(f"Adding   : {args.year}")
    print(f"Months   : {[calendar.month_name[m] for m in months]}\n")

    build_year = _load_build_year()
    build_year(root, args.year, months)

    print(f"\nDone. Year {args.year} added.")
    print(f"Location: {year_path}\n")


if __name__ == "__main__":
    main()
