# notebook-architecture


A Python-based Obsidian notebook generation system.


## Setup


1. Copy `.env.example` to `.env` and fill in your values.
2. Run scripts from the `scripts/` folder.


## Scripts


| Script | Purpose |
| --- | --- |
| `scripts/generate.py`  | Generate a fresh notebook for a given year |
| `scripts/add_year.py`  | Add a new year to an existing notebook |
| `scripts/fix.py`  | Fix table formatting in existing monthly notes |
| `scripts/upgrade.py`  | Upgrade an existing notebook, preserving all notes |
| `scripts/sync.py`  | Sync notebook with latest repo changes |


## Configuration


All personal paths and settings live in `.env`  (never committed).
See `.env.example`  for all available keys.


## Usage


```bash
# First time setup
cp .env.example .env
# Fill in your values in .env, then:


python3 scripts/generate.py --year 2026
python3 scripts/sync.py --year 2026
python3 scripts/add_year.py --year 2027
```
