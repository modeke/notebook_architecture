#!/usr/bin/env python3
"""
generate.py
===========
Notebook Architecture Generator — clean rebuild.

Structure generated:
  Notebook/
  ├── README.md
  └── YEAR/
      ├── 0. Dashboard.md
      ├── README.md
      ├── Leave_Plan_YEAR.md
      ├── 1. Meetings/
      │   ├── README.md
      │   ├── 1. January.md
      │   └── ...
      ├── 2. Daily_Workflow/
      └── ... (all 7 themes)

Usage:
  python3 generate.py
  python3 generate.py --root /path/to/your/notebook --years 2026,2027
  python3 generate.py --year 2026 --months 4,5,6
"""

import os
import sys
import argparse
import calendar
from datetime import datetime, date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lib.core import (
    ORG_NAME, UNIT_NAME, NOTEBOOK_PATH,
    THEMES, MONTHS, WEEK_NAMES,
    make_dir, write_file, md_table, summary_row,
    working_days, get_weeks, week_label, callout_type,
    get_previous_next_month, get_month_folder, yaml_tags,
)


# ── Leave Plan ─────────────────────────────────────────────────────────────────

def build_leave_plan(year_path, year):
    total_working = sum(len(working_days(year, m)) for m in range(1, 13))
    leap = calendar.isleap(year)

    lines = [
        f"# Leave Plan — {year}",
        f"**Organisation:** {ORG_NAME}  |  **Unit:** {UNIT_NAME}  |  **Year:** {year}",
        "",
        "---",
        "",
        "## Year at a Glance",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Total Calendar Days | {366 if leap else 365} |",
        f"| Working Days | {total_working} |",
        "| Annual Leave Entitlement | |",
        "| Leave Taken | |",
        "| Leave Remaining | |",
        "| Public Holidays | |",
        "",
        "---",
        "",
        "## Leave Type Key",
        "",
        "| Code | Meaning |",
        "| --- | --- |",
        "| AL  | Annual Leave |",
        "| SL  | Sick Leave |",
        "| PH  | Public Holiday |",
        "| ML  | Maternity Leave |",
        "| PL  | Paternity Leave |",
        "| CL  | Compassionate Leave |",
        "| WFH | Work From Home |",
        "| TBC | To Be Confirmed |",
        "",
        "---",
        "",
        "## Monthly Leave Planning",
        "",
        "| Month | Working Days | Leave Days Planned | Leave Code | Approved By | Status | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for month_num, _ in MONTHS:
        month_name = calendar.month_name[month_num]
        wdays = len(working_days(year, month_num))
        lines.append(f"| {month_name} | {wdays} | | | | | |")

    lines += [
        "",
        "---",
        "",
        "## Public Holidays",
        "",
        "| Date | Holiday | Day | Notes |",
        "| --- | --- | --- | --- |",
    ]
    lines += ["| | | | |"] * 12

    lines += [
        "",
        "---",
        f"*Generated: {datetime.now().strftime('%Y-%m-%d')}*",
    ]

    write_file(os.path.join(year_path, f"Leave_Plan_{year}.md"), "\n".join(lines))


# ── Year Dashboard ─────────────────────────────────────────────────────────────

def build_year_dashboard(year_path, year):
    lines = [
        f"# Year Dashboard — {year}",
        f"**Organisation:** {ORG_NAME}  |  **Unit:** {UNIT_NAME}",
        "",
        "---",
        "",
        "> [!abstract] **Annual Focus**",
        "> *(Describe your key goals and focus areas for this year.)*",
        "",
        "---",
        "",
        "## Monthly Tracker",
        "",
        "| Month | Daily Workflow | Meetings | Projects | Ideas | Status | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for month_num, month_folder in MONTHS:
        month_name = calendar.month_name[month_num]
        link = f"[[{year}/2. Daily_Workflow/{month_folder}|{month_name}]]"
        lines.append(f"| {month_name} | {link} | | | | | |")

    lines += [
        "",
        "---",
        "",
        "## Key Projects",
        "",
        "| Project | Start Date | Due Date | Status | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += ["| | | | | |"] * 8

    lines += [
        "",
        "---",
        "",
        "## Carry-Forward Log",
        "",
        "| Item | From Month | To Month | Status |",
        "| --- | --- | --- | --- |",
    ]
    lines += ["| | | | |"] * 6

    lines += [
        "",
        "---",
        f"*Dashboard generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*",
    ]

    write_file(os.path.join(year_path, "0. Dashboard.md"), "\n".join(lines))


# ── Monthly Note ───────────────────────────────────────────────────────────────

def build_monthly_note(theme_path, theme, year, month_num, month_folder):
    month_name  = calendar.month_name[month_num]
    today       = date.today()
    period_end  = calendar.monthrange(year, month_num)[1]

    (prev_year, prev_month), (next_year, next_month) = get_previous_next_month(year, month_num)
    prev_folder = get_month_folder(prev_month)
    next_folder = get_month_folder(next_month)

    theme_slug = theme["label"].lower().replace(" ", "-").replace("_", "-")
    tags_str   = yaml_tags(theme_slug, str(year), month_name.lower())

    # ── YAML front matter ───────────────────────────────────────────────────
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
        f"**{ORG_NAME}** | **{UNIT_NAME}** | "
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

    # ── Weekly sections ─────────────────────────────────────────────────────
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

        # Build rows (one per working day + summary)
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

    # ── Month at a Glance ───────────────────────────────────────────────────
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

    # ── Retrospective ───────────────────────────────────────────────────────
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

    # ── Navigation ──────────────────────────────────────────────────────────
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

    write_file(
        os.path.join(theme_path, f"{month_folder}.md"),
        "\n".join(lines),
    )


# ── Theme folder ───────────────────────────────────────────────────────────────

def build_theme(year_path, theme, year, active_months):
    theme_path = os.path.join(year_path, theme["folder"])
    make_dir(theme_path)

    readme = (
        f"# {theme['label']}\n\n"
        f"{theme['description']}\n\n"
        "One `.md` file per month — each file contains weekly log tables "
        "and an end-of-month retrospective.\n\n"
        "---\n"
        f"*Part of the {year} Notebook — {ORG_NAME}*\n"
    )
    write_file(os.path.join(theme_path, "README.md"), readme)

    for month_num, month_folder in MONTHS:
        if month_num in active_months:
            build_monthly_note(theme_path, theme, year, month_num, month_folder)


# ── Year ───────────────────────────────────────────────────────────────────────

def build_year(root, year, active_months):
    year_path = os.path.join(root, str(year))
    make_dir(year_path)

    theme_list = "\n".join(
        f"- [[{t['folder']}/README|{t['label']}]] — {t['description']}"
        for t in THEMES
    )
    readme = (
        f"# Notebook — {year}\n"
        f"**{ORG_NAME}** | **{UNIT_NAME}**\n\n"
        "## Themes\n"
        + theme_list
        + f"\n\n---\n*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n"
    )
    write_file(os.path.join(year_path, "README.md"), readme)

    build_year_dashboard(year_path, year)

    for theme in THEMES:
        print(f"    {theme['label']}...")
        build_theme(year_path, theme, year, active_months)

    print("    Leave Plan...")
    build_leave_plan(year_path, year)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Notebook Generator v3 — Professional Templates"
    )
    parser.add_argument("--root",   default=None,
                        help="Override NOTEBOOK_PATH from .env (optional)")
    parser.add_argument("--year",   type=int, default=datetime.now().year)
    parser.add_argument("--years",  type=str, default=None,
                        help="Comma-separated list of years, e.g. 2025,2026,2027")
    parser.add_argument("--months", type=str, default=None,
                        help="Comma-separated month numbers, e.g. 1,2,3")
    args = parser.parse_args()

    years  = [int(y.strip()) for y in args.years.split(",")] if args.years else [args.year]
    months = [int(m.strip()) for m in args.months.split(",")] if args.months else list(range(1, 13))

    root = os.path.expanduser(args.root) if args.root else NOTEBOOK_PATH
    make_dir(root)

    print(f"\nNotebook root : {os.path.abspath(root)}")
    print(f"Years         : {years}")
    print(f"Months        : {[calendar.month_name[m] for m in months]}\n")

    for year in years:
        print(f"\nBuilding {year}...")
        build_year(root, year, months)

    year_links = "\n".join(f"- [[{y}]]" for y in sorted(years))
    root_readme = (
        f"# My Notebook — {ORG_NAME}\n\n"
        "## Years\n" + year_links + "\n\n"
        "> Each year folder contains all themes and a Leave Plan.\n\n"
        f"---\n*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n"
    )
    write_file(os.path.join(root, "README.md"), root_readme)

    dirs  = sum(1 for _, d, _ in os.walk(root) for _ in d)
    files = sum(1 for _, _, f in os.walk(root) for _ in f)
    print(f"\nDone! Folders: {dirs}  |  Files: {files}")
    print(f"Path: {os.path.abspath(root)}\n")


if __name__ == "__main__":
    main()
