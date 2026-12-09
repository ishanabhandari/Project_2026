import glob
import os
import re
import sqlite3
import warnings
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "storm_events.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")

# FIPS codes for the 50 US states; DC, territories, and water areas are not states.
US_STATE_FIPS = [
    1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23,
    24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
    42, 44, 45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56
]

def latest_revision_files(pattern):
    """Return the newest matching NOAA archive path for each year."""
    files = glob.glob(os.path.join(RAW_DIR, pattern))
    if not files:
        raise FileNotFoundError(f"No input files match {pattern!r} in {RAW_DIR}")

    latest_by_year = {}
    for path in files:
        match = re.fullmatch(r".*_d(\d{4})_c(\d+)\.csv\.gz", os.path.basename(path))
        if match is None:
            raise ValueError(f"Unexpected NOAA filename: {os.path.basename(path)}")

        year, revision = match.groups()
        revision = int(revision)
        if year not in latest_by_year or revision > latest_by_year[year][0]:
            latest_by_year[year] = (revision, path)

    return [latest_by_year[year][1] for year in sorted(latest_by_year)]

def parse_damage(val):
    """Turning a damage string like "1.5M" or "200k" into a numeric value"""
    if pd.isna(val) or str(val).strip() == "":
        return None
    text = str(val).strip().upper()
    if text.endswith("K"):
        return float(text[:-1]) * 1_000
    if text.endswith("M"):
        return float(text[:-1]) * 1_000_000
    if text.endswith("B"):
        return float(text[:-1]) * 1_000_000_000
    return float(text.replace(",", "").replace("$", ""))

def parse_timezone(tz_str):
    """Map NOAA timezone codes to integer UTC offsets."""
    tz_map = {
        "EST-5": -5, "EDT-4": -4,
        "CST-6": -6, "CDT-5": -5,
        "MST-7": -7, "MDT-6": -6,
        "PST-8": -8, "PDT-7": -7,
        "AKST-9": -9, "AKDT-8": -8,
        "HST-10": -10, "AST-4": -4,
        "SST-11": -11, "CHST10": 10, "GST10": 10,
        "UTC": 0, "GMT": 0
    }
    if pd.isna(tz_str) or str(tz_str).strip() == "":
        raise ValueError("Missing CZ_TIMEZONE value encountered")
    code = str(tz_str).strip().upper()
    if code not in tz_map:
        raise ValueError(f"Unrecognized CZ_TIMEZONE code: {code}")
    return tz_map[code]


# 1. Use the latest available revision for each year and file type
detail_files = latest_revision_files("StormEvents_details-*.csv.gz")
fatality_files = latest_revision_files("StormEvents_fatalities-*.csv.gz")

details = pd.concat([pd.read_csv(f, low_memory=False) for f in detail_files], ignore_index=True)
fatalities = pd.concat([pd.read_csv(f, low_memory=False) for f in fatality_files], ignore_index=True)

# 2. Drop rows with missing or invalid IDs
missing_detail_ids = details[["EVENT_ID", "EPISODE_ID"]].isna().any(axis=1)
missing_detail_id_count = int(missing_detail_ids.sum())
if missing_detail_id_count:
    warnings.warn(
        f"Dropping {missing_detail_id_count} detail rows with missing EVENT_ID "
        "or EPISODE_ID.",
        RuntimeWarning,
        stacklevel=1,
    )
details = details.loc[~missing_detail_ids].copy()
details["EVENT_ID"] = details["EVENT_ID"].astype(int)
details["EPISODE_ID"] = details["EPISODE_ID"].astype(int)
if details["STATE_FIPS"].isna().any():
    missing_states = details.loc[details["STATE_FIPS"].isna(), "STATE"].unique()
    raise ValueError(f"Found rows with missing STATE_FIPS for STATE values: {missing_states}")

details["STATE_FIPS"] = details["STATE_FIPS"].astype(int)
details["STATE"] = details["STATE"].fillna("UNKNOWN").str.strip()
if details["EVENT_ID"].duplicated().any():
    raise ValueError("Duplicate EVENT_ID values remain after selecting NOAA revisions")

if fatalities[["FATALITY_ID", "EVENT_ID"]].isna().any().any():
    raise ValueError("Fatality records contain missing FATALITY_ID or EVENT_ID values")
fatalities["FATALITY_ID"] = fatalities["FATALITY_ID"].astype(int)
fatalities["EVENT_ID"] = fatalities["EVENT_ID"].astype(int)
if fatalities["FATALITY_ID"].duplicated().any():
    raise ValueError("Duplicate FATALITY_ID values remain after selecting NOAA revisions")

# 3. Clean dates, timezone, and damage numbers
date_columns = ["BEGIN_DATE_TIME", "END_DATE_TIME"]
if details[date_columns].isna().any().any():
    raise ValueError("Event records contain missing BEGIN_DATE_TIME or END_DATE_TIME")
begin_dt = pd.to_datetime(details["BEGIN_DATE_TIME"], format="mixed")
end_dt = pd.to_datetime(details["END_DATE_TIME"], format="mixed")
reversed_events = end_dt < begin_dt
if reversed_events.any():
    event_ids = details.loc[reversed_events, "EVENT_ID"].head(10).tolist()
    raise ValueError(
        f"{int(reversed_events.sum())} events end before they begin; "
        f"example EVENT_ID values: {event_ids}"
    )

details["begin_datetime"] = begin_dt.dt.strftime("%Y-%m-%d %H:%M:%S")
details["end_datetime"] = end_dt.dt.strftime("%Y-%m-%d %H:%M:%S")
details["utc_offset"] = details["CZ_TIMEZONE"].apply(parse_timezone)
details["damage_property"] = details["DAMAGE_PROPERTY"].apply(parse_damage)
details["damage_crops"] = details["DAMAGE_CROPS"].apply(parse_damage)
count_columns = ["INJURIES_DIRECT", "INJURIES_INDIRECT", "DEATHS_DIRECT", "DEATHS_INDIRECT"]
details[count_columns] = (
    details[count_columns]
    .apply(pd.to_numeric, errors="raise")
    .fillna(0)
    .astype("int64")
)
details["MAGNITUDE"] = pd.to_numeric(details["MAGNITUDE"], errors="raise")

# 4. 4 tables for matching schema.sql
state_name_counts = details.groupby("STATE_FIPS")["STATE"].nunique()
if state_name_counts.gt(1).any():
    conflicting_fips = state_name_counts[state_name_counts.gt(1)].index.tolist()
    raise ValueError(f"Multiple STATE labels found for STATE_FIPS values: {conflicting_fips}")

states_df = details[["STATE_FIPS", "STATE"]].drop_duplicates(subset=["STATE_FIPS"]).copy()
states_df.columns = ["state_fips", "state_name"]
states_df["is_us_state"] = states_df["state_fips"].isin(US_STATE_FIPS).astype(int)

episodes_df = details[["EPISODE_ID", "EPISODE_NARRATIVE"]].drop_duplicates(subset=["EPISODE_ID"]).copy()
episodes_df.columns = ["episode_id", "episode_narrative"]

events_df = pd.DataFrame({
    "event_id": details["EVENT_ID"],
    "episode_id": details["EPISODE_ID"],
    "state_fips": details["STATE_FIPS"],
    "event_type": details["EVENT_TYPE"],
    "cz_name": details["CZ_NAME"],
    "cz_type": details["CZ_TYPE"],
    "begin_datetime": details["begin_datetime"],
    "end_datetime": details["end_datetime"],
    "utc_offset": details["utc_offset"],
    "injuries_direct": details["INJURIES_DIRECT"],
    "injuries_indirect": details["INJURIES_INDIRECT"],
    "deaths_direct": details["DEATHS_DIRECT"],
    "deaths_indirect": details["DEATHS_INDIRECT"],
    "damage_property_usd": details["damage_property"],
    "damage_crops_usd": details["damage_crops"],
    "magnitude": details["MAGNITUDE"],
    "magnitude_type": details["MAGNITUDE_TYPE"],
    "tor_f_scale": details["TOR_F_SCALE"],
    "event_narrative": details["EVENT_NARRATIVE"]})

fatalities_df = pd.DataFrame({
    "fat_id": fatalities["FATALITY_ID"],
    "event_id": fatalities["EVENT_ID"],
    "fat_yearmonth": pd.to_numeric(fatalities["FAT_YEARMONTH"], errors="raise"),
    "fat_day": pd.to_numeric(fatalities["FAT_DAY"], errors="raise"),
    "fat_time": fatalities["FAT_TIME"].map(
        lambda value: None if pd.isna(value) else str(value)
    ),
    "fatality_type": fatalities["FATALITY_TYPE"],
    "fatality_age": pd.to_numeric(fatalities["FATALITY_AGE"], errors="raise"),
    "fatality_sex": fatalities["FATALITY_SEX"],
    "fatality_location": fatalities["FATALITY_LOCATION"]})
orphan_fatalities = ~fatalities_df["event_id"].isin(events_df["event_id"])
orphan_fatality_count = int(orphan_fatalities.sum())
if orphan_fatality_count:
    warnings.warn(
        f"Skipping {orphan_fatality_count} fatalities whose events are absent "
        "from the loaded details data.",
        RuntimeWarning,
        stacklevel=1,
    )
    fatalities_df = fatalities_df.loc[~orphan_fatalities].copy()

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
with sqlite3.connect(DB_PATH) as conn:
    conn.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA_PATH, encoding="utf-8") as schema_file:
        conn.executescript(schema_file.read())

    states_df.to_sql("states", con=conn, if_exists="append", index=False)
    episodes_df.to_sql("episodes", con=conn, if_exists="append", index=False)
    events_df.to_sql("events", con=conn, if_exists="append", index=False)
    fatalities_df.to_sql("fatalities", con=conn, if_exists="append", index=False)

print(
    f"Loaded {len(states_df)} states, {len(episodes_df)} episodes, "
    f"{len(events_df)} events, and {len(fatalities_df)} fatalities "
    f"(skipped {orphan_fatality_count} without matching events)."
)

# 5. Automated Data Checks
with sqlite3.connect(DB_PATH) as conn:
    cur = conn.cursor()
    # Check 1: Loaded row counts match the cleaned DataFrames.
    expected_row_counts = {
        "states": len(states_df),
        "episodes": len(episodes_df),
        "events": len(events_df),
        "fatalities": len(fatalities_df),
    }
    for table_name, expected_count in expected_row_counts.items():
        loaded_count = cur.execute(
            f"SELECT COUNT(*) FROM {table_name}"
        ).fetchone()[0]
        assert loaded_count == expected_count, (
            f"Row-count check failed for {table_name}: expected "
            f"{expected_count}, found {loaded_count}"
        )

    # Check 2: Every loaded fatality references an event.
    missing_event_links = cur.execute(
        """
        SELECT COUNT(*)
        FROM fatalities AS f
        LEFT JOIN events AS e ON e.event_id = f.event_id
        WHERE e.event_id IS NULL
        """
    ).fetchone()[0]
    assert missing_event_links == 0, (
        f"Fatality-event link check failed: {missing_event_links} fatalities "
        "reference missing events"
    )

    # Check 3: Damage values are non-negative; NULL means unknown.
    negative_damage_count = cur.execute(
        """
        SELECT COUNT(*)
        FROM events
        WHERE damage_property_usd < 0 OR damage_crops_usd < 0
        """
    ).fetchone()[0]
    assert negative_damage_count == 0, (
        f"Damage check failed: {negative_damage_count} events have a negative "
        "property or crop damage value"
    )

    # Check 4: Stored event timestamps are in chronological order.
    reversed_event_count = cur.execute(
        """
        SELECT COUNT(*)
        FROM events
        WHERE begin_datetime > end_datetime
        """
    ).fetchone()[0]
    assert reversed_event_count == 0, (
        f"Date-order check failed: {reversed_event_count} events end before "
        "they begin"
    )

    # Check 5: The state lookup contains exactly the 50 US state FIPS codes.
    loaded_state_fips = {
        row[0]
        for row in cur.execute(
            "SELECT state_fips FROM states WHERE is_us_state = 1"
        )
    }
    assert loaded_state_fips == set(US_STATE_FIPS), (
        "US-state lookup check failed: rows marked as US states do not match "
        "the 50 expected state FIPS codes"
    )

    # Check 6: Every event has a plausible whole-hour UTC offset.
    invalid_offset_count = cur.execute(
        """
        SELECT COUNT(*)
        FROM events
        WHERE utc_offset < -12 OR utc_offset > 14
        """
    ).fetchone()[0]
    assert invalid_offset_count == 0, (
        f"Timezone check failed: {invalid_offset_count} events have a UTC "
        "offset outside -12 to +14 hours"
    )

print("All automated data checks passed.")