# Project_2026
Reproducible Python and SQLite data for severe weather impacts.

## Database build

Run `python3 build_db.py` from the repository root. The script reads inputs
from `data/raw`, executes the root `schema.sql`, and writes the database to
`data/raw/storm_events.db`. The schema drops and recreates its tables, so each
run rebuilds the database and replaces its previous contents.

At this stage, the script loads the `states` and `episodes` tables. The `events`
table is not loaded because the prepared event columns do not yet match the
schema, and the fatalities data has not yet been prepared for loading.
