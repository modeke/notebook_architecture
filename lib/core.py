#!/usr/bin/env python3
"""
core.py
------
Shared core module for notebook generation scripts.
Contains all common constants, themes, and helper functions.

Fixes applied:
  - Meetings table reduced from 9 to 6 columns (usable width)
  - get_weeks() now groups by calendar week within the month, not ISO week
  - Summary row column count correctly derived from header
  - YAML tags properly quoted as strings
  - write_file() accepts overwrite flag
  - callout_type() correctly uses week_days dates
  - f-string bug fixed in leave plan filename
  - All themes have rationalized column counts (max 7)
"""

import os
import sys
import calendar
from datetime import datetime, date


# ─── .env loader ───────────────────────────────────────────────────────────────

def load_env(env_file=None):
    """
    Load configuration from a .env file located next to this script.
    Returns a dict of all key=value pairs found.
    """
    if env_file is None:
        env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

    if not os.path.isfile(env_file):
        print(
            "\nError: .env file not found at: " + env_file + "\n\n"
            "  1. Copy .env.example -> .env  (in the repo folder)\n"
            "  2. Fill in your values — see .env.example for all keys\n"
        )
        sys.exit(1)

    config = {}
    with open(env_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            config[key.strip()] = val.strip()
    return config


def get_config():
    """
    Load and validate .env. All scripts call this to get their settings.
    """
    cfg = load_env()

    required = {
        "NOTEBOOK_PATH": "Full path to your live notebook folder",
        "ORG_NAME":      "Your organisation name (shown in note headers)",
        "UNIT_NAME":     "Your department or unit name",
    }

    missing = [
        "  " + key + "  -  " + desc
        for key, desc in required.items()
        if not cfg.get(key)
    ]

    if missing:
        print("\nMissing required values in your .env file:\n")
        for m in missing:
            print(m)
        print("\nOpen your .env file and fill in the missing values.\n")
        sys.exit(1)

    return cfg


# ─── Config (loaded from .env at import time) ──────────────────────────────────
# All scripts import ORG_NAME, UNIT_NAME, NOTEBOOK_PATH directly from here.
_cfg          = get_config()
ORG_NAME      = _cfg["ORG_NAME"]
UNIT_NAME     = _cfg["UNIT_NAME"]
NOTEBOOK_PATH = _cfg["NOTEBOOK_PATH"]
REPO_PATH     = _cfg.get("REPO_PATH", os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ROOT  = None   # Deprecated — use NOTEBOOK_PATH from .env


# ─── Themes ────────────────────────────────────────────────────────────────────
# Column counts capped at 7 so tables fit in Obsidian's reading pane.
# Each theme has a rationalized set of columns, a default_row lambda,
# stats, and retro sections.

THEMES = [
    {
        "folder": "1. Meetings",
        "label": "Meetings",
        "description": "Scheduled meetings, agendas, and minutes.",
        "stats": [
            ("Total Meetings Scheduled", ""),
            ("Meetings Held", ""),
            ("Meetings Cancelled", ""),
            ("Meetings Rescheduled", ""),
            ("Status", "In Progress"),
        ],
        # Reduced from 9 → 6 cols. Agenda/Key Decisions merged; Owner dropped.
        "columns": ["Date", "Time", "Meeting Title", "Attendees", "Key Decisions / Actions", "Status"],
        "default_row": lambda d, day: [d, "", "", "", "", "Pending"],
        "retro": [
            ("Key Outcomes", ""),
            ("Recurring Action Items", ""),
            ("Unresolved Items", ""),
            ("Carry Forward", ""),
        ],
    },
    {
        "folder": "2. Daily_Workflow",
        "label": "Daily Workflow",
        "description": "Day-to-day tasks, priorities, and progress notes.",
        "stats": [
            ("Working Days", ""),
            ("Days Completed", ""),
            ("Days Remaining", ""),
            ("Office Days", ""),
            ("Remote Days", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Day", "Workplace", "Priority Task", "Secondary Task", "Status", "Notes"],
        "default_row": lambda d, day: [d, day, "", "", "", "Pending", ""],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Reporting Rate", ""),
        ],
    },
    {
        "folder": "3. Projects",
        "label": "Projects",
        "description": "Project notes, milestones, and deliverables.",
        "stats": [
            ("Active Projects", ""),
            ("Milestones Completed", ""),
            ("Milestones Pending", ""),
            ("Overdue Items", ""),
            ("Status", "In Progress"),
        ],
        # Reduced from 8 → 7 cols.
        "columns": ["Date", "Project", "Milestone / Task", "Priority", "Due Date", "Status", "Notes"],
        "default_row": lambda d, day: [d, "", "", "Medium", "", "Pending", ""],
        "retro": [
            ("Milestones Achieved", ""),
            ("Lessons Learned", ""),
            ("Blockers Encountered", ""),
            ("Carry Forward", ""),
            ("Project Health", "On Track / At Risk / Off Track"),
        ],
    },
    {
        "folder": "4. Ideas",
        "label": "Ideas",
        "description": "Brainstorms, inspirations, and future goals.",
        "stats": [
            ("Ideas Captured", ""),
            ("Ideas Actioned", ""),
            ("Ideas Shelved", ""),
            ("Carried Forward", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Idea / Topic", "Context / Problem", "Potential Value", "Next Step", "Status"],
        "default_row": lambda d, day: [d, "", "", "", "", "New"],
        "retro": [
            ("Best Idea This Month", ""),
            ("Ideas Turned to Action", ""),
            ("Ideas to Revisit", ""),
            ("Carry Forward", ""),
        ],
    },
    {
        "folder": "5. Personal",
        "label": "Personal",
        "description": "Personal reflections and private notes.",
        "stats": [
            ("Entries This Month", ""),
            ("Personal Goals Set", ""),
            ("Goals Achieved", ""),
            ("Carry-overs", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Topic / Goal", "Reflection / Note", "Energy Level", "Follow-up"],
        "default_row": lambda d, day: [d, "", "", "", ""],
        "retro": [
            ("Proudest Moment", ""),
            ("Learned About Myself", ""),
            ("What to Improve", ""),
            ("Goals Carry Forward", ""),
            ("One Word for This Month", ""),
        ],
    },
    {
        "folder": "6. References",
        "label": "References",
        "description": "Resources, links, templates, and reference material.",
        "stats": [
            ("Resources Added", ""),
            ("Links Catalogued", ""),
            ("Documents Filed", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date Added", "Title / Source", "Category", "Summary", "Link / Location", "Tags"],
        "default_row": lambda d, day: [d, "", "", "", "", ""],
        "retro": [
            ("Most Useful Resource", ""),
            ("To Deep Dive", ""),
            ("Carry Forward", ""),
        ],
    },
    {
        "folder": "7. Archive",
        "label": "Archive",
        "description": "Completed items and historical records.",
        "stats": [
            ("Items Archived", ""),
            ("Projects Closed", ""),
            ("Tasks Filed", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date Archived", "Original Theme", "Item / Topic", "Summary", "Outcome", "Status"],
        "default_row": lambda d, day: [d, "", "", "", "", "Closed"],
        "retro": [
            ("Most Significant Closure", ""),
            ("Total Items Archived", ""),
            ("Pending Full Closure", ""),
        ],
    },
]

# ─── Month definitions ──────────────────────────────────────────────────────────
MONTHS = [
    (1,  "1. January"),  (2,  "2. February"), (3,  "3. March"),
    (4,  "4. April"),    (5,  "5. May"),       (6,  "6. June"),
    (7,  "7. July"),     (8,  "8. August"),    (9,  "9. September"),
    (10, "10. October"), (11, "11. November"), (12, "12. December"),
]

WEEK_NAMES = ["Foundation", "Preparation", "Execution", "Completion", "Closing", "Wrap-up"]

# ─── File helpers ───────────────────────────────────────────────────────────────

def make_dir(path):
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)


def write_file(path, content, overwrite=False):
    """
    Write file.  By default preserves existing files (safe for generate).
    Pass overwrite=True when regenerating (fix, add_year refresh).
    """
    if not overwrite and os.path.exists(path):
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return True


# ─── Table helpers ──────────────────────────────────────────────────────────────

def md_table(columns, rows):
    """
    Generate a properly-formatted Markdown table.
    Each cell is padded to the column's max width for alignment.
    Rows that are shorter than columns are right-padded with empty strings.
    """
    n = len(columns)

    # Normalise row length
    normalised = []
    for row in rows:
        cells = list(row) + [""] * max(0, n - len(row))
        normalised.append([str(c) for c in cells[:n]])

    # Compute column widths
    widths = [len(col) for col in columns]
    for row in normalised:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt_row(cells):
        return "| " + " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells)) + " |"

    header = fmt_row(columns)
    sep    = "| " + " | ".join("-" * widths[i] for i in range(n)) + " |"
    body   = "\n".join(fmt_row(row) for row in normalised)
    return f"{header}\n{sep}\n{body}"


def summary_row(columns):
    """Return a summary row tuple the correct width for a given column list."""
    row = ["**Summary**"] + [""] * (len(columns) - 1)
    return row


# ─── Date helpers ───────────────────────────────────────────────────────────────

def working_days(year, month):
    """Return list of Mon-Fri dates for a given year/month."""
    return [
        date(year, month, d)
        for d in range(1, calendar.monthrange(year, month)[1] + 1)
        if date(year, month, d).weekday() < 5
    ]


def get_weeks(year, month):
    """
    Group working days into calendar weeks (Mon-Sun boundary).
    This avoids the ISO week bug where a month starting on e.g. Wednesday
    would place Mon/Tue of that week in a different ISO week group.

    Returns a list of lists, each inner list being the working days of one week,
    ordered by week start (Monday).
    """
    days = working_days(year, month)
    if not days:
        return []

    weeks = {}
    for d in days:
        # Use (year_of_monday, iso_week) as key so Jan weeks never bleed into Dec
        iso = d.isocalendar()
        key = (iso[0], iso[1])          # (iso_year, iso_week)
        weeks.setdefault(key, []).append(d)

    # Sort by key so weeks appear in chronological order
    return [weeks[k] for k in sorted(weeks)]


def week_label(i, total, week_days):
    """Return (name, start_str, end_str) for a week."""
    name  = WEEK_NAMES[i] if i < len(WEEK_NAMES) else f"Week {i + 1}"
    start = week_days[0].strftime("%b %d")
    end   = week_days[-1].strftime("%b %d")
    return name, start, end


def callout_type(week_days):
    """
    Determine Obsidian callout type from actual week dates.
    Returns (callout_type_str, status_str).
    """
    now   = date.today()
    first = week_days[0]
    last  = week_days[-1]

    if last < now:
        return "done", "Completed"
    elif first <= now <= last:
        return "tip", "In Progress"
    else:
        return "todo", "Upcoming"


# ─── Navigation helpers ─────────────────────────────────────────────────────────

def get_previous_next_month(year, month_num):
    """Return ((prev_year, prev_month), (next_year, next_month))."""
    if month_num == 1:
        prev = (year - 1, 12)
    else:
        prev = (year, month_num - 1)

    if month_num == 12:
        nxt = (year + 1, 1)
    else:
        nxt = (year, month_num + 1)

    return prev, nxt


def get_month_folder(month_num):
    """Return the folder string for a month number, e.g. '4. April'."""
    for num, folder in MONTHS:
        if num == month_num:
            return folder
    return f"{month_num}. Unknown"


# ─── YAML helpers ───────────────────────────────────────────────────────────────

def yaml_tags(*tags):
    """
    Return a properly-quoted YAML tags list.
    e.g. ["meetings", "2026", "january"]
    """
    quoted = ", ".join(f'"{t}"' for t in tags)
    return f"[{quoted}]"
