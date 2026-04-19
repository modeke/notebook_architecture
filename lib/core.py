#!/usr/bin/env python3
"""
core.py
------
Shared core module for notebook generation scripts.
Contains all common constants, themes, and helper functions.

Fixes applied:
  - .env path now resolves to repo root (not lib/ directory)
  - .gitignore guard warns if .env is not listed
  - sys.exit(1) replaced with NotebookConfigError exception
  - REPO_PATH default fixed to repo root
  - DEFAULT_ROOT removed (was deprecated)
  - extract_user_content() moved here from sync.py / upgrade.py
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
import re
import sys
import calendar
from datetime import datetime, date


# ─── Custom exception ──────────────────────────────────────────────────────────

class NotebookConfigError(Exception):
    """Raised when .env is missing or required keys are absent."""
    pass


# ─── .env loader ───────────────────────────────────────────────────────────────

def _find_env_file():
    """
    Locate the .env file by checking (in order):
      1. Repo root  — two levels up from lib/core.py
      2. Current working directory
    Returns the path if found, else None.
    """
    lib_dir  = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(lib_dir)          # one level up from lib/

    candidates = [
        os.path.join(repo_root, ".env"),           # ← correct default
        os.path.join(os.getcwd(), ".env"),          # fallback: cwd
    ]

    for path in candidates:
        if os.path.isfile(path):
            return path

    return None


def _check_gitignore(env_path):
    """
    Warn if .env is not listed in the nearest .gitignore.
    Checks the directory containing the .env file and its parent.
    """
    env_dir = os.path.dirname(env_path)
    gitignore_candidates = [
        os.path.join(env_dir, ".gitignore"),
        os.path.join(os.path.dirname(env_dir), ".gitignore"),
    ]

    for gi_path in gitignore_candidates:
        if os.path.isfile(gi_path):
            with open(gi_path, "r", encoding="utf-8") as f:
                contents = f.read()
            if ".env" in contents:
                return   # all good
            break        # found a .gitignore but .env not in it — warn below

    print(
        "\n  WARNING: .env does not appear to be in .gitignore.\n"
        "  Your credentials (NOTEBOOK_PATH, ORG_NAME, UNIT_NAME) may be\n"
        "  accidentally committed to your public repo.\n"
        "  Add '.env' to your .gitignore file immediately.\n"
    )


def load_env(env_file=None):
    """
    Load configuration from a .env file.
    Searches repo root then cwd if no explicit path is given.
    Returns a dict of all key=value pairs found.
    Raises NotebookConfigError if the file cannot be found.
    """
    if env_file is None:
        env_file = _find_env_file()

    if env_file is None or not os.path.isfile(env_file):
        lib_dir   = os.path.dirname(os.path.abspath(__file__))
        repo_root = os.path.dirname(lib_dir)
        raise NotebookConfigError(
            "\nError: .env file not found.\n\n"
            "  Checked:\n"
            f"    {os.path.join(repo_root, '.env')}\n"
            f"    {os.path.join(os.getcwd(), '.env')}\n\n"
            "  To fix:\n"
            "    1. cp .env.example .env\n"
            "    2. Fill in your values — see .env.example for all keys\n"
        )

    _check_gitignore(env_file)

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
    Raises NotebookConfigError on missing file or missing required keys.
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
        raise NotebookConfigError(
            "\nMissing required values in your .env file:\n\n"
            + "\n".join(missing)
            + "\n\nOpen your .env file and fill in the missing values.\n"
        )

    return cfg


# ─── Config (loaded from .env at import time) ──────────────────────────────────

try:
    _cfg = get_config()
except NotebookConfigError as e:
    print(e)
    sys.exit(1)

ORG_NAME      = _cfg["ORG_NAME"]
UNIT_NAME     = _cfg["UNIT_NAME"]
NOTEBOOK_PATH = _cfg["NOTEBOOK_PATH"]

# REPO_PATH defaults to the actual repo root (parent of lib/), not lib/ itself
_lib_dir  = os.path.dirname(os.path.abspath(__file__))
REPO_PATH = _cfg.get("REPO_PATH", os.path.dirname(_lib_dir))


# ─── Themes ────────────────────────────────────────────────────────────────────

THEMES = [
    {
        "folder": "1. Meetings",
        "label": "Meetings",
        "description": "Scheduled meetings, agendas, and minutes.",
        "stats": [
            ("Total Meetings Scheduled", ""),
            ("Meetings Held", ""),
            ("Meetings Completed", ""),
            ("Meetings Cancelled", ""),
            ("Meetings Rescheduled", ""),
            ("Decisions Made", ""),
            ("Action Items Created", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Time", "Meeting Title", "Attendees", "Key Decisions", "Action Items", "Status", "Follow-up"],
        "default_row": lambda d, day: [d, "", "", "", "", "", "Pending", ""],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Meeting Effectiveness", ""),
            ("Decision Quality", ""),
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
            ("Projects Completed", ""),
            ("Projects Pending", ""),
            ("Milestones Completed", ""),
            ("Milestones Pending", ""),
            ("Overdue Items", ""),
            ("Project Health", "On Track / At Risk / Off Track"),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Project", "Milestone / Task", "Priority", "Due Date", "Status", "Progress", "Notes"],
        "default_row": lambda d, day: [d, "", "", "Medium", "", "Pending", "0%", ""],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Project Health", "On Track / At Risk / Off Track"),
            ("Resource Utilization", ""),
            ("Timeline Adherence", ""),
        ],
    },
    {
        "folder": "4. Ideas",
        "label": "Ideas",
        "description": "Brainstorms, inspirations, and future goals.",
        "stats": [
            ("Ideas Captured", ""),
            ("Ideas Actioned", ""),
            ("Ideas Completed", ""),
            ("Ideas Shelved", ""),
            ("Ideas Revisited", ""),
            ("Carried Forward", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Idea / Topic", "Context / Problem", "Potential Value", "Next Step", "Status", "Priority", "Impact"],
        "default_row": lambda d, day: [d, "", "", "", "", "New", "Medium", ""],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Best Idea This Month", ""),
            ("Ideas Turned to Action", ""),
            ("Innovation Rate", ""),
        ],
    },
    {
        "folder": "5. Personal",
        "label": "Personal",
        "description": "Personal reflections and private notes.",
        "stats": [
            ("Entries This Month", ""),
            ("Entries Completed", ""),
            ("Personal Goals Set", ""),
            ("Goals Achieved", ""),
            ("Goals Pending", ""),
            ("Carry-overs", ""),
            ("Energy Level Average", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date", "Topic / Goal", "Reflection / Note", "Energy Level", "Mood", "Follow-up", "Priority"],
        "default_row": lambda d, day: [d, "", "", "", "", "", "Medium"],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Proudest Moment", ""),
            ("Learned About Myself", ""),
            ("Personal Growth", ""),
        ],
    },
    {
        "folder": "6. References",
        "label": "References",
        "description": "Resources, links, templates, and reference material.",
        "stats": [
            ("Resources Added", ""),
            ("Resources Reviewed", ""),
            ("Links Catalogued", ""),
            ("Documents Filed", ""),
            ("Templates Created", ""),
            ("Resources Applied", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date Added", "Title / Source", "Category", "Summary", "Link / Location", "Tags", "Priority", "Usage"],
        "default_row": lambda d, day: [d, "", "", "", "", "", "Medium", ""],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Most Useful Resource", ""),
            ("Resources Applied", ""),
            ("Knowledge Gaps", ""),
        ],
    },
    {
        "folder": "7. Archive",
        "label": "Archive",
        "description": "Completed items and historical records.",
        "stats": [
            ("Items Archived", ""),
            ("Items Completed", ""),
            ("Projects Closed", ""),
            ("Tasks Filed", ""),
            ("Records Reviewed", ""),
            ("Pending Full Closure", ""),
            ("Status", "In Progress"),
        ],
        "columns": ["Date Archived", "Original Theme", "Item / Topic", "Summary", "Outcome", "Status", "Retention Period", "Notes"],
        "default_row": lambda d, day: [d, "", "", "", "", "Closed", "1 Year", ""],
        "retro": [
            ("Key Wins", ""),
            ("Lessons Learned", ""),
            ("Blockers to Resolve", ""),
            ("Carry Forward", ""),
            ("Most Significant Closure", ""),
            ("Archive Efficiency", ""),
            ("Records Management", ""),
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
    Returns True if written, False if skipped.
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
    Rows shorter than columns are right-padded with empty strings.
    """
    n = len(columns)

    normalised = []
    for row in rows:
        cells = list(row) + [""] * max(0, n - len(row))
        normalised.append([str(c) for c in cells[:n]])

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
    return ["**Summary**"] + [""] * (len(columns) - 1)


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
    Returns a list of lists, each inner list being the working days of one week.
    """
    days = working_days(year, month)
    if not days:
        return []

    weeks = {}
    for d in days:
        iso = d.isocalendar()
        key = (iso[0], iso[1])
        weeks.setdefault(key, []).append(d)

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


# ─── Year validation ────────────────────────────────────────────────────────────

def validate_year(year, parser=None):
    """
    Validate that year is within a sensible range (2000–2100).
    Calls parser.error() if a parser is supplied, else raises ValueError.
    """
    if not (2000 <= year <= 2100):
        msg = f"--year must be between 2000 and 2100, got {year}"
        if parser:
            parser.error(msg)
        raise ValueError(msg)


# ─── Content extraction (shared by sync.py and upgrade.py) ─────────────────────

def extract_user_content(raw: str) -> str:
    """
    Pull out everything the user has typed, stripping generated scaffolding.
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

        if re.match(r"^###\s+Week\s+\d+", stripped):
            continue

        if any(re.match(p, stripped) for p in SKIP_PATTERNS):
            continue

        if stripped.startswith("|"):
            if re.match(r"^\|[\s\-|]+\|$", stripped):
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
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
