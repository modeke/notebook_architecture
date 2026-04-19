#!/usr/bin/env python3
"""
sync.py
-----
Syncs your live notebook with the latest scripts from the repo,
rebuilding structure and tables while keeping all your written notes.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  SETUP — one-time, done outside this file
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Your file paths live in a .env file that sits next to this script
on your machine. That file is listed in .gitignore so it is NEVER
committed to the repo.

1. Copy .env.example  →  .env  (in the same repo folder)
2. Open .env and fill in your two paths — no quotes needed:

       REPO_PATH=/path/to/notebook-architecture
       NOTEBOOK_PATH=/path/to/your/notebook

3. Run:  python3 sync.py --year 2026

That's it. Your paths stay on your machine only.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  What this script does
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  1. Reads REPO_PATH and NOTEBOOK_PATH from the .env file.
  2. Imports lib.core and scripts.generate from the repo
     so you always get the latest version after a git pull.
  3. Creates a timestamped backup of your notebook.
  4. For every monthly .md file that already exists:
       • Extracts all non-empty content you have typed.
       • Rebuilds the file with the fixed table structure.
       • Re-injects your content into a ## Your Notes section.
  5. Adds 0. Dashboard.md and Leave_Plan_YEAR.md if missing.
  6. Rebuilds theme README files.

Run
  python3 sync.py                   # syncs current year
  python3 sync.py --year 2026
  python3 sync.py --year 2026 --dry-run
  python3 sync.py --year 2026 --no-backup
"""

import os
import sys
import re
import shutil
import argparse
import calendar
from datetime import datetime, date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ── Config from .env (via lib.core) ─────────────────────────────────────
# lib.core.get_config() handles all .env loading and validation.
# This script simply imports what it needs after lib.core is on sys.path.

def load_core_modules():
    """
    Import all needed symbols from lib.core (which loads .env itself).
    Returns a dict so the rest of this script can reference them by name.
    """
    try:
        from lib.core import (
            ORG_NAME, UNIT_NAME, NOTEBOOK_PATH, REPO_PATH,
            THEMES, MONTHS,
            make_dir, md_table, summary_row,
            working_days, get_weeks, week_label, callout_type,
            get_previous_next_month, get_month_folder, yaml_tags,
        )
        from scripts.generate import build_year_dashboard, build_leave_plan
    except ImportError as e:
        print(f"Import error: {e}")
        print("Make sure lib/core.py and scripts/generate.py are in the same folder.")
        sys.exit(1)

    return {
        "ORG_NAME": ORG_NAME,
        "UNIT_NAME": UNIT_NAME,
        "NOTEBOOK_PATH": NOTEBOOK_PATH,
        "REPO_PATH": REPO_PATH,
        "THEMES": THEMES,
        "MONTHS": MONTHS,
        "make_dir": make_dir,
        "md_table": md_table,
        "summary_row": summary_row,
        "working_days": working_days,
        "get_weeks": get_weeks,
        "week_label": week_label,
        "callout_type": callout_type,
        "get_previous_next_month": get_previous_next_month,
        "get_month_folder": get_month_folder,
        "yaml_tags": yaml_tags,
        "build_year_dashboard": build_year_dashboard,
        "build_leave_plan": build_leave_plan,
    }


# ── Content extractor ─────────────────────────────────────────────────────────

def extract_user_content(raw: str) -> str:
    """
    Pulls out everything the user has typed, stripping generated scaffolding.
    Non-empty table cell values are preserved as plain lines.
    Returns an empty string if there is nothing meaningful to keep.
    """
    lines     = raw.splitlines()
    output    = []
    in_yaml   = False
    yaml_done = False
    yaml_fences = 0

    SKIP_PATTERNS = [
        r"^---$",
        r"^#\s",
        r"^\*\*Organisation:",
        r"^\*\*[A-Za-z].*\|.*\|",
        r"^>\s*\[!",
        r"^>\s*_?\(",
        r"^>\s*\*\(",
        r"^\*File:",
        r"^\*_?File:",
    ]

    SKIP_SECTION_BASES = {
        "meetings log", "daily workflow log", "projects log", "ideas log",
        "personal log", "references log", "archive log",
        "month at a glance", "navigation", "your notes",
    }

    AUTO_CELL_VALUES = {
        "", "pending", "new", "closed", "medium", "in progress",
        "**summary**", "on track / at risk / off track",
    }

    for line in lines:
        stripped = line.strip()

        # YAML fences
        if stripped == "---" and not yaml_done:
            yaml_fences += 1
            if yaml_fences == 1:
                in_yaml = True
                continue
            elif yaml_fences == 2:
                in_yaml = False
                yaml_done = True
                continue
        if in_yaml:
            continue

        # Generated section headers
        if stripped.startswith("## "):
            section = stripped[3:].lower()
            base = re.sub(
                r"\s*[-—]\s*(january|february|march|april|may|june|"
                r"july|august|september|october|november|december).*$",
                "", section, flags=re.IGNORECASE,
            ).strip()
            if base in SKIP_SECTION_BASES:
                continue
            if re.match(r"end.of.month", base, re.IGNORECASE):
                continue

        # Week sub-headings
        if re.match(r"^###\s+Week\s+\d+", stripped):
            continue

        # Skip-pattern lines
        skip = any(re.match(p, stripped) for p in SKIP_PATTERNS)
        if skip:
            continue

        # Table rows
        if stripped.startswith("|"):
            # Separator row
            if re.match(r"^\|[\s\-|]+\|$", stripped):
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            # Skip the first column (date / label) and filter auto-generated values
            meaningful = [
                c for c in cells[1:]
                if c.lower() not in AUTO_CELL_VALUES
            ]
            if meaningful:
                output.append("  " + " | ".join(meaningful))
            continue

        output.append(line)

    collapsed = re.sub(r"\n{3,}", "\n\n", "\n".join(output)).strip()
    return collapsed


# ── Monthly note rebuilder ────────────────────────────────────────────────────

def rebuild_monthly_note(file_path, theme, year, month_num, month_folder,
                         core, dry_run=False):
    with open(file_path, "r", encoding="utf-8") as f:
        raw = f.read()

    user_content = extract_user_content(raw)

    month_name = calendar.month_name[month_num]
    today      = date.today()
    period_end = calendar.monthrange(year, month_num)[1]

    (prev_year, prev_month), (next_year, next_month) = \
        core["get_previous_next_month"](year, month_num)
    prev_folder = core["get_month_folder"](prev_month)
    next_folder = core["get_month_folder"](next_month)

    theme_slug = theme["label"].lower().replace(" ", "-").replace("_", "-")
    tags_str   = core["yaml_tags"](theme_slug, str(year), month_name.lower())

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
        f"**Organisation:** {core['ORG_NAME']}  |  **Unit:** {core['UNIT_NAME']}  |  "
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

    weeks = core["get_weeks"](year, month_num)
    for i, week_days in enumerate(weeks):
        name, start, end = core["week_label"](i, len(weeks), week_days)
        c_type, c_status = core["callout_type"](week_days)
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

        rows.append(core["summary_row"](theme["columns"]))
        lines.append(core["md_table"](theme["columns"], rows))
        lines.append("")

    # Re-inject user notes if any exist
    if user_content:
        lines += [
            "---",
            "",
            "## Your Notes",
            "",
            "> [!info] These notes were carried over from your previous version.",
            "> Move any content into the table cells above, then delete this section.",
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
        f"Synced: {today.isoformat()}*",
    ]

    if not dry_run:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    return bool(user_content)   # True = had existing notes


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

def rebuild_theme_readme(theme_path, theme, year, core, dry_run=False):
    path = os.path.join(theme_path, "README.md")
    content = (
        f"# {theme['label']}\n\n"
        f"{theme['description']}\n\n"
        "One `.md` file per month — each file contains weekly log tables "
        "and an end-of-month retrospective.\n\n"
        "---\n"
        f"*Part of the {year} Notebook — {core['ORG_NAME']}*\n"
    )
    if not dry_run:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Sync your notebook with the latest repo changes, keeping all notes."
    )
    parser.add_argument("--year",      type=int, default=datetime.now().year,
                        help="Year to sync (default: current year)")
    parser.add_argument("--dry-run",   action="store_true",
                        help="Preview what would change — no files written")
    parser.add_argument("--no-backup", action="store_true",
                        help="Skip backup (not recommended)")
    args = parser.parse_args()

    core = load_core_modules()
    notebook_path = core["NOTEBOOK_PATH"]
    repo_path     = core["REPO_PATH"]

    year_path = os.path.join(notebook_path, str(args.year))
    if not os.path.isdir(year_path):
        print(f"\nError: Year folder not found in notebook: {year_path}")
        print("If this is a fresh notebook, run generate.py first.")
        sys.exit(1)

    mode = "DRY RUN — " if args.dry_run else ""
    print(f"\n{mode}Notebook Sync")
    print(f"  Repo     : {repo_path}")
    print(f"  Notebook : {notebook_path}")
    print(f"  Year     : {args.year}\n")

    # Backup
    backup_path = None
    if not args.no_backup and not args.dry_run:
        backup_path = create_backup(notebook_path)
        if not backup_path:
            print("Sync cancelled — backup failed.")
            sys.exit(1)
    elif args.dry_run:
        print("  (Dry run — backup skipped)\n")
    else:
        print("  Skipping backup as requested.\n")

    synced   = 0
    skipped  = 0
    had_notes = 0

    for theme in core["THEMES"]:
        theme_path = os.path.join(year_path, theme["folder"])

        if not os.path.isdir(theme_path):
            print(f"  [skip] {theme['folder']} — not found in notebook")
            skipped += 1
            continue

        print(f"  Syncing: {theme['label']}")
        rebuild_theme_readme(theme_path, theme, args.year, core, dry_run=args.dry_run)

        for month_num, month_folder in core["MONTHS"]:
            file_path = os.path.join(theme_path, f"{month_folder}.md")
            if not os.path.isfile(file_path):
                continue

            verb = "Would sync" if args.dry_run else "    Syncing"
            print(f"    {verb}: {month_folder}.md")

            had = rebuild_monthly_note(
                file_path, theme, args.year, month_num, month_folder,
                core, dry_run=args.dry_run,
            )
            synced    += 1
            had_notes += int(had)

    # Dashboard & Leave Plan
    print()
    dashboard_path = os.path.join(year_path, "0. Dashboard.md")
    if not os.path.isfile(dashboard_path):
        print("  Creating: 0. Dashboard.md")
        if not args.dry_run:
            core["build_year_dashboard"](year_path, args.year)
    else:
        print("  Dashboard already exists — keeping it.")

    leave_path = os.path.join(year_path, f"Leave_Plan_{args.year}.md")
    if not os.path.isfile(leave_path):
        print(f"  Creating: Leave_Plan_{args.year}.md")
        if not args.dry_run:
            core["build_leave_plan"](year_path, args.year)
    else:
        print(f"  Leave Plan already exists — keeping it.")

    # Summary
    print(f"""
{'─' * 52}
{'DRY RUN complete — no files were written.' if args.dry_run else 'Sync complete.'}

  Files synced            : {synced}
  Files with saved notes  : {had_notes}
  Theme folders skipped   : {skipped}
{'  Backup                  : ' + backup_path if backup_path else ''}
{'─' * 52}
""")

    if had_notes and not args.dry_run:
        print(
            "  Files with existing notes now have a ## Your Notes section.\n"
            "  Open each one in Obsidian, move the content into the table\n"
            "  cells above, then delete the ## Your Notes section.\n"
        )


if __name__ == "__main__":
    main()
