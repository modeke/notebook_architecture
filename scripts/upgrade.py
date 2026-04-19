#!/usr/bin/env python3
"""
upgrade.py
----------
Upgrades an existing notebook in-place to the fixed structure while
preserving every word of your existing notes.

What it does
  1. Creates a timestamped backup of your notebook
  2. For each monthly file that exists:
       - Extracts your written content (everything below the YAML block)
       - Rebuilds the file with the fixed table structure
       - Re-injects your content into a ## Your Notes section
  3. Adds a Year Dashboard (0. Dashboard.md) if missing
  4. Adds a Leave Plan (Leave_Plan_YEAR.md) if missing
  5. Rebuilds theme READMEs

Usage
  python3 upgrade.py --year 2026
  python3 upgrade.py --year 2026 --dry-run
  python3 upgrade.py --year 2026 --no-backup
  python3 upgrade.py --notebook /path/to/notebook --year 2026
"""

import os
import sys
import shutil
import argparse
import calendar
from datetime import datetime, date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lib.core import (
    ORG_NAME, UNIT_NAME, NOTEBOOK_PATH, THEMES, MONTHS,
    make_dir, md_table, summary_row,
    working_days, get_weeks, week_label, callout_type,
    get_previous_next_month, get_month_folder, yaml_tags,
    extract_user_content,          # ← shared from core, not duplicated
    validate_year,
)
from scripts.generate import build_year_dashboard, build_leave_plan


# ── Monthly note rebuilder ────────────────────────────────────────────────────

def rebuild_monthly_note(file_path, theme, year, month_num, month_folder, dry_run=False):
    with open(file_path, "r", encoding="utf-8") as f:
        raw = f.read()

    user_content = extract_user_content(raw)

    month_name  = calendar.month_name[month_num]
    today       = date.today()
    period_end  = calendar.monthrange(year, month_num)[1]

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

    if user_content:
        lines += [
            "---",
            "",
            "## Your Notes",
            "",
            "> [!info] Notes carried over from your previous version.",
            "> Review and move into the table cells above as needed.",
            "",
            user_content,
            "",
        ]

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
        f"← **Previous:** [[{prev_year}/{theme['folder']}/{prev_folder}]]"
        f"    →  **Next:** [[{next_year}/{theme['folder']}/{next_folder}]]",
        "",
        "---",
        f"*File: `{year}/{theme['folder']}/{month_folder}.md` | "
        f"Upgraded: {today.isoformat()}*",
    ]

    if not dry_run:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    return True


# ── Backup ────────────────────────────────────────────────────────────────────

def create_backup(notebook_path):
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


# ── Theme README ──────────────────────────────────────────────────────────────

def rebuild_theme_readme(theme_path, theme, year, dry_run=False):
    path    = os.path.join(theme_path, "README.md")
    content = (
        f"# {theme['label']}\n\n"
        f"{theme['description']}\n\n"
        "One `.md` file per month — each file contains weekly log tables "
        "and an end-of-month retrospective.\n\n"
        "---\n"
        f"*Part of the {year} Notebook — {ORG_NAME}*\n"
    )
    if not dry_run:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Upgrade an existing notebook in-place, preserving all notes."
    )
    parser.add_argument("--notebook",  default=None, help="Override NOTEBOOK_PATH from .env (optional)")
    parser.add_argument("--year",      type=int, default=2026, help="Year to upgrade (default: 2026)")
    parser.add_argument("--no-backup", action="store_true",    help="Skip backup (not recommended)")
    parser.add_argument("--dry-run",   action="store_true",    help="Preview changes without writing")
    args = parser.parse_args()

    validate_year(args.year, parser)

    notebook_path = os.path.expanduser(args.notebook) if args.notebook else NOTEBOOK_PATH
    year_path     = os.path.join(notebook_path, str(args.year))

    if not os.path.isdir(notebook_path):
        print(f"Error: Notebook not found: {notebook_path}")
        sys.exit(1)

    if not os.path.isdir(year_path):
        print(f"Error: Year folder not found: {year_path}")
        sys.exit(1)

    mode = "DRY RUN — " if args.dry_run else ""
    print(f"\n{mode}Notebook Upgrade")
    print(f"Notebook : {notebook_path}")
    print(f"Year     : {args.year}\n")

    backup_path = None
    if not args.no_backup and not args.dry_run:
        backup_path = create_backup(notebook_path)
        if not backup_path:
            print("Upgrade cancelled — backup failed.")
            sys.exit(1)
    elif args.dry_run:
        print("  (Dry run: skipping backup)\n")
    else:
        print("  Skipping backup as requested.\n")

    upgraded = 0
    skipped  = 0
    missing  = 0

    for theme in THEMES:
        theme_path = os.path.join(year_path, theme["folder"])

        if not os.path.isdir(theme_path):
            print(f"  [skip] {theme['folder']} — folder not found")
            skipped += 1
            continue

        print(f"  Upgrading: {theme['label']}")
        rebuild_theme_readme(theme_path, theme, args.year, dry_run=args.dry_run)

        for month_num, month_folder in MONTHS:
            file_path = os.path.join(theme_path, f"{month_folder}.md")

            if not os.path.isfile(file_path):
                missing += 1
                continue

            action = "Would upgrade" if args.dry_run else "  Upgrading"
            print(f"    {action}: {month_folder}.md")

            rebuild_monthly_note(
                file_path, theme, args.year, month_num, month_folder,
                dry_run=args.dry_run,
            )
            upgraded += 1

    print()

    dashboard_path = os.path.join(year_path, "0. Dashboard.md")
    if not os.path.isfile(dashboard_path):
        print("  Creating: 0. Dashboard.md")
        if not args.dry_run:
            build_year_dashboard(year_path, args.year)
    else:
        print("  Dashboard already exists — keeping it.")

    leave_path = os.path.join(year_path, f"Leave_Plan_{args.year}.md")
    if not os.path.isfile(leave_path):
        print(f"  Creating: Leave_Plan_{args.year}.md")
        if not args.dry_run:
            build_leave_plan(year_path, args.year)
    else:
        print(f"  Leave Plan already exists — keeping it.")

    print(f"""
{'─' * 50}
{'DRY RUN complete — no files were written.' if args.dry_run else 'Upgrade complete.'}

  Monthly notes upgraded : {upgraded}
  Theme folders skipped  : {skipped}
  Monthly files missing  : {missing}
{'  Backup location       : ' + backup_path if backup_path else ''}
{'─' * 50}

What to do next:
  1. Open Obsidian and inspect a few monthly notes.
  2. Any notes extracted from your old content appear in ## Your Notes.
     Move them into the table cells above, then delete that section.
  3. Run the Leave Plan / Dashboard manually if you had custom versions.
{'  4. Delete the backup once satisfied: ' + str(backup_path) if backup_path else ''}
""")


if __name__ == "__main__":
    main()
