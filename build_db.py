import glob
import os
import sqlite3
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "raw", "storm_events.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")

# Codes for the 50 US states and territories
US_STATE_FIPS = [
    1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23,
    24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
    42, 44, 45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56
]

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
    """Mapping standard NOAA timezones into hour offsets"""
    tz_map = {"EST-5": -5, "EDT-4": -4, "CST-6": -6, "CDT-5": -5, "MST-7": -7, "MDT-6": -6, "PST-8": -8, "PDT-7": -7,
        "AKST-9": -9, "AKDT-8": -8, "HST-10": -10, "AST-4": -4,
        "SST-11": -11, "CHST10": 10, "UTC": 0, "GMT": 0
    }
    if pd.isna(tz_str):
        return 0
    return tz_map.get(str(tz_str).strip().upper(), 0)

# 1. Combine all 8 years of the fatalities and details files
detail_files = sorted(glob.glob(os.path.join(RAW_DIR, "StormEvents_details-*.csv.gz")))
fatality_files = sorted(glob.glob(os.path.join(RAW_DIR, "StormEvents_fatalities-*.csv.gz")))

details = pd.concat([pd.read_csv(f, low_memory=False) for f in detail_files], ignore_index=True)
fatalities = pd.concat([pd.read_csv(f, low_memory=False) for f in fatality_files], ignore_index=True)

# 2. Drop rows with missing or invalid IDs
details = details.dropna(subset=["EVENT_ID", "EPISODE_ID"]).copy()
details["EVENT_ID"] = details["EVENT_ID"].astype(int)
details["EPISODE_ID"] = details["EPISODE_ID"].astype(int)
details["STATE_FIPS"] = details["STATE_FIPS"].fillna(-1).astype(int)
details["STATE"] = details["STATE"].fillna("UNKNOWN").str.strip()

# 3. Clean dates, timezone, and damage numbers
begin_dt = pd.to_datetime(details["BEGIN_DATE_TIME"], format="mixed")
end_dt = pd.to_datetime(details["END_DATE_TIME"], format="mixed")
end_dt = end_dt.where(end_dt >= begin_dt, begin_dt)

details["begin_datetime"] = begin_dt.dt.strftime("%Y-%m-%d %H:%M:%S")
details["end_datetime"] = end_dt.dt.strftime("%Y-%m-%d %H:%M:%S")
details["utc_offset"] = details["CZ_TIMEZONE"].apply(parse_timezone)
details["damage_property"] = details["DAMAGE_PROPERTY"].apply(parse_damage)
details["damage_crops"] = details["DAMAGE_CROPS"].apply(parse_damage)

# 4. 4 tables for matching schema.sql
states_df = details[["STATE_FIPS", "STATE"]].drop_duplicates(subset=["STATE_FIPS"]).copy()
states_df.columns = ["state_fips", "state_name"]
states_df["is_us_state"] = states_df["state_fips"].isin(US_STATE_FIPS).astype(int)

episodes_df = details[["EPISODE_ID", "EPISODE_NARRATIVE"]].drop_duplicates(subset=["EPISODE_ID"]).copy()
episodes_df.columns = ["episode_id", "episode_narrative"]

events_df = pd.DataFrame({
    "event_id": details["EVENT_ID"],
    "episode_id": details["EPISODE_ID"],
    "state_fips": details["STATE_FIPS"],
    "begin_datetime": details["begin_datetime"],
    "end_datetime": details["end_datetime"],
    "utc_offset": details["utc_offset"],
    "damage_property": details["damage_property"],
    "damage_crops": details["damage_crops"]})

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
with sqlite3.connect(DB_PATH) as conn:
    conn.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA_PATH, encoding="utf-8") as schema_file:
        conn.executescript(schema_file.read())

    states_df.to_sql("states", con=conn, if_exists="append", index=False)
    episodes_df.to_sql("episodes", con=conn, if_exists="append", index=False)

print(
    "Loaded states and episodes. Events and fatalities are not loaded yet: "
    "events_df does not match the events schema, and fatalities_df is not prepared."
)

                      