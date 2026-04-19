#!/usr/bin/env python3
"""
fix.py
------
Regenerates monthly notes with correct, properly-aligned table format.
Overwrites existing files — run this to fix already-generated notebooks.

IMPORTANT: A timestamped backup is created before any files are written.
           Use --no-backup to skip (not recommended).

Usage:
    python3 fix.py --year 2026
    python3 fix.py --year 2026 --theme "Daily Workflow"
    python3 fix.py --year 2026 --month 4
    python3 fix.py --year 2026 --no-backup
    python3 fix.py --notebook /path/to/notebook --year 2026
"""

import os
import sys
import shutil
import argparse
import calendar
from datetime import datetime, date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lib.core import (
    ORG_NAME, UNIT_NAME, NOTEBOOK_PATH,
    THEMES, MONTHS, WEEK_NAMES,
    make_dir, md_table, summary_row,
    working_days, get_weeks, week_label, callout_type,
    get_previous_next_month, get_month_folder, yaml_tags,
    validate_year,
)


# ─── Backup ────────────────────────────────────────────────────────────────────

def create_backup(notebook_path):
    """Create a timestamped backup of the notebook folder."""
    ts          = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{notebook_path.rstrip(os.sep)}_backup_{ts}"
    print(f"  Creating backup → {backup_path}")
    try:
        shutil.copytree(notebook_path, backup_path)
        print("  Backup created.\n")
        return backup_path
    except Exception as e:
        print(f"  Backup failed: {e}")
        return None


# ─── Note regenerator ──────────────────────────────────────────────────────────

def regenerate_monthly_note(theme_path, theme, year, month_num, month_folder):
    """Regenerate a monthly note with correct tables, overwriting the existing file."""
    month_name = calendar.month_name[month_num]
    today      = date.today()
    period_end = calendar.monthrange(year, month_num)[1]

    (prev_year, prev_month), (next_year, next_month) = get_previous_next_month(year, month_num)
    prev_folder = get_month_folder(prev_month)
    next_folder = get_month_folder(next_month)

    theme_slug = theme["label"].lower().replace(" ", "-").replace("_", "-")
    tags_str   = yaml_tags(theme_slug, str(year), month_name.lower())

    lines = [
        "---",
        f"created: {year:04d}-{month_num:02d}-01",
        f"modified: {today.isoformat()}",
        f"period_start: {year:04d}-{month_num:02d}-01",
        f"period_end: {year:04d}-{month_num:02d}-{period_end:02d}",
        f"tags: {tags_str}",
        f"theme: {theme['label']}",
        f"year: {year}",
        f"month: {month_name}",
        "---",
        "",
        f"# {theme['label']} — {month_name} {year}",
        f"**Organisation:** {ORG_NAME}  |  **Unit:** {UNIT_NAME}  |  "
        f"**Period:** 01 {month_name[:3]} – {period_end:02d} {month_name[:3]} {year}",
        "",
        "---",
        "",
        f"> [!abstract] **{month_name} {year} — Monthly Focus**",
        "> *(Capture your key goals and priorities for this month here.)*",
        "",
        "---",
        "",
        f"## {theme['label']} Log",
        "",
    ]

    weeks = get_weeks(year, month_num)

    for i, week_days in enumerate(weeks):
        name, start, end = week_label(i, len(weeks), week_days)
        c_type, c_status = callout_type(week_days)
        is_current       = week_days[0] <= today <= week_days[-1]
        current_tag      = "  *(Current Week)*" if is_current else ""

        lines += [
            "---",
            "",
            f"### Week {i + 1} — {name} ({start} – {end}){current_tag}",
            "",
            f"> [!{c_type}] **Week {i + 1} {theme['label']} — {c_status}**",
            "",
        ]

        rows = []
        for d in week_days:
            date_str = d.strftime("%b %d")
            day_name = d.strftime("%A")
            try:
                row = list(theme["default_row"](date_str, day_name))
            except Exception:
                row = [date_str] + [""] * (len(theme["columns"]) - 1)
            rows.append(row)

        rows.append(summary_row(theme["columns"]))
        lines.append(md_table(theme["columns"], rows))
        lines.append("")

    lines += [
        "---",
        "",
        "## Month at a Glance",
        "",
        "| Metric | Value |",
        "| --- | --- |",
    ]
    for k, v in theme["stats"]:
        lines.append(f"| {k} | {v} |")

    lines += [
        "",
        "---",
        "",
        f"## End-of-Month Retrospective — {month_name} {year}",
        "",
        f"> [!summary] **{month_name} {year} Close-Out**",
        "",
        "| Category | Detail |",
        "| --- | --- |",
    ]
    for k, v in theme["retro"]:
        lines.append(f"| {k} | {v} |")

    lines += [
        "",
        "---",
        "",
        "## Navigation",
        "",
        f"← **Previous:** [[{prev_year}/{theme['folder']}/{prev_folder}]]  "
        f"  →  **Next:** [[{next_year}/{theme['folder']}/{next_folder}]]",
        "",
        "---",
        f"*File: `{year}/{theme['folder']}/{month_folder}.md` | "
        f"Updated: {today.isoformat()}*",
    ]

    filepath = os.path.join(theme_path, f"{month_folder}.md")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return True


# ─── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Fix table format in monthly notes")
    parser.add_argument("--notebook",  default=None,  help="Override NOTEBOOK_PATH from .env (optional)")
    parser.add_argument("--year",      type=int, default=2026, help="Year to fix")
    parser.add_argument("--theme",     help="Specific theme label to fix (optional)")
    parser.add_argument("--month",     type=int, help="Specific month number to fix (optional)")
    parser.add_argument("--no-backup", action="store_true", help="Skip backup (not recommended)")
    args = parser.parse_args()

    validate_year(args.year, parser)

    notebook_path = os.path.expanduser(args.notebook) if args.notebook else NOTEBOOK_PATH
    year_path     = os.path.join(notebook_path, str(args.year))

    if not os.path.exists(year_path):
        print(f"Error: Year folder not found: {year_path}")
        sys.exit(1)

    themes_to_fix = THEMES
    if args.theme:
        themes_to_fix = [t for t in THEMES if t["label"].lower() == args.theme.lower()]
        if not themes_to_fix:
            print(f"Error: Theme '{args.theme}' not found. "
                  f"Available: {[t['label'] for t in THEMES]}")
            sys.exit(1)

    months_to_fix = [args.month] if args.month else list(range(1, 13))

    # ── Backup before touching anything ────────────────────────────────────
    backup_path = None
    if not args.no_backup:
        backup_path = create_backup(notebook_path)
        if not backup_path:
            print("Fix cancelled — backup failed. Use --no-backup to skip.")
            sys.exit(1)
    else:
        print("  Skipping backup as requested.\n")

    print(f"Fixing tables for {args.year} in {notebook_path}\n")
    fixed = 0

    for theme in themes_to_fix:
        theme_path = os.path.join(year_path, theme["folder"])
        print(f"  {theme['label']}...")

        if not os.path.exists(theme_path):
            print("    Folder not found — skipping")
            continue

        for month_num in months_to_fix:
            month_folder = get_month_folder(month_num)
            monthly_file = os.path.join(theme_path, f"{month_folder}.md")

            if os.path.exists(monthly_file):
                regenerate_monthly_note(theme_path, theme, args.year, month_num, month_folder)
                print(f"    Fixed: {month_folder}.md")
                fixed += 1
            else:
                print(f"    Not found: {month_folder}.md")

    print(f"\nFixed {fixed} file(s). Tables are now properly formatted.")
    if backup_path:
        print(f"Backup saved at: {backup_path}\n")


if __name__ == "__main__":
    main()
