# NOAA Storm Events Analysis

This project downloads NOAA Storm Events data for 2017–2024, cleans and loads
it into SQLite, and analyzes event counts, damage, and fatalities across event
types, years, and U.S. states.

## Research questions and current findings

1. **How did annual storm-event counts and recorded damage vary from 2017 to
   2024?** In the current database, event counts peaked in 2023 at 75,593.
   Recorded property and crop damage was highest in 2017 at about $82.3
   billion.
2. **Which U.S. states had the most recorded property and crop damage?** Texas
   ranked first at about $64.3 billion, followed by Florida at about $41.5
   billion.
3. **Which event types had the most recorded fatalities?** Excessive Heat
   ranked first with 2,018 fatalities, followed by Heat with 1,573.

These are nominal reported dollar amounts, not inflation-adjusted estimates.
Missing damage values are stored as `NULL`; the analysis sums reported damage
amounts and treats missing components as zero for aggregation, so damage totals
represent recorded values and may understate actual damage.

## Data cleaning and database

The database contains `states`, `episodes`, `events`, and `fatalities` tables.
The loader selects the latest NOAA file revision for each year and file type
and checks the loaded data after insertion. Damage suffixes `K`, `M`, and `B`
are converted to dollars. Event timestamps are stored as sortable
`YYYY-MM-DD HH:MM:SS` local times with their UTC offset stored separately;
times are not converted to UTC. Missing injury and death counts become zero.
Water bodies, territories, and the District of Columbia are retained as
separate location rows; only the 50 states are marked as U.S. states. Invalid
or missing `EVENT_ID` or `EPISODE_ID` rows are dropped with a warning. Missing
state FIPS, required dates, timezones, or fatality IDs, as well as reversed
event intervals and conflicting state labels for one FIPS code, stop the
load. Fatality records whose events are absent from the details data are
skipped and reported.

The current analysis script generates three tables and three figures under
`output/`:

- `table1_annual_summary.csv`, `table2_top10_states_damage.csv`,
  `table3_deadliest_events.csv`
- `fig1_annual_events_and_damage.png`, `fig2_top10_states_damage.png`,
  `fig3_deadliest_event_types.png`

`queries.sql` contains six commented SQL queries, creates two indexes, and
prints query plans before and after the state-FIPS index is created.
`event_lookup.py` provides a parameterized event lookup by state/location.

## Rebuild

Run these commands from the repository root. The database build recreates the
tables and replaces the existing SQLite database.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 download.py
python3 build_db.py
sqlite3 data/storm_events.db < queries.sql
python3 analyze.py
```

To look up events by state or location name:

```sh
python3 event_lookup.py "California"
```
