PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS fatalities;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS episodes;
DROP TABLE IF EXISTS states;
CREATE TABLE states (
    state_fips INTEGER PRIMARY KEY,
    state_name TEXT NOT NULL UNIQUE,
    is_us_state INTEGER NOT NULL CHECK (is_us_state IN (0, 1))
);
CREATE TABLE episodes (
    episode_id INTEGER PRIMARY KEY,
    episode_narrative TEXT
);
-- Individual weather events
CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    episode_id INTEGER NOT NULL,
    state_fips INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    cz_name TEXT,
    cz_type TEXT,
    begin_datetime TEXT NOT NULL,
    end_datetime TEXT NOT NULL,
    utc_offset INTEGER NOT NULL,
    injuries_direct INTEGER NOT NULL DEFAULT 0,
    injuries_indirect INTEGER NOT NULL DEFAULT 0,
    deaths_direct INTEGER NOT NULL DEFAULT 0,
    deaths_indirect INTEGER NOT NULL DEFAULT 0,
    damage_property_usd REAL,
    damage_crops_usd REAL,
    magnitude REAL,
    magnitude_type TEXT,
    tor_f_scale TEXT,
    event_narrative TEXT,
    FOREIGN KEY (episode_id) REFERENCES episodes(episode_id),
    FOREIGN KEY (state_fips) REFERENCES states(state_fips)
);
-- Individual fatalities linked to events
CREATE TABLE fatalities (
    fat_id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL,
    fat_yearmonth INTEGER,
    fat_day INTEGER,
    fat_time TEXT,
    fatality_type TEXT,
    fatality_age INTEGER,
    fatality_sex TEXT,
    fatality_location TEXT,
    FOREIGN KEY (event_id) REFERENCES events(event_id)
);
