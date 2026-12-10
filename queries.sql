-- Query 1: Which event types have the most recorded deaths?
SELECT
    event_type,
    COUNT(*) AS event_count,
    SUM(deaths_direct + deaths_indirect) AS total_deaths
FROM events
GROUP BY event_type
ORDER BY total_deaths DESC, event_count DESC
LIMIT 10;

-- Query 2: Which US states have the most events and recorded damage?
SELECT
    s.state_name,
    COUNT(*) AS event_count,
    SUM(COALESCE(e.damage_property_usd, 0)
        + COALESCE(e.damage_crops_usd, 0)) AS recorded_damage_usd
FROM states AS s
JOIN events AS e ON e.state_fips = s.state_fips
WHERE s.is_us_state = 1
GROUP BY s.state_fips, s.state_name
ORDER BY event_count DESC
LIMIT 10;

-- Query 3: How many fatalities occurred by event type and fatality type?
SELECT
    e.event_type,
    f.fatality_type,
    COUNT(*) AS fatality_count
FROM fatalities AS f
JOIN events AS e ON e.event_id = f.event_id
GROUP BY e.event_type, f.fatality_type
ORDER BY fatality_count DESC;

-- Query 4: Which events occurred in each episode, with their episode narrative?
SELECT
    ep.episode_id,
    ep.episode_narrative,
    e.event_id,
    e.event_type,
    e.begin_datetime,
    e.state_fips
FROM episodes AS ep
JOIN events AS e ON e.episode_id = ep.episode_id
ORDER BY ep.episode_id, e.begin_datetime
LIMIT 100;

-- Query 5: Which events have property damage above the overall average?
SELECT
    event_id,
    event_type,
    damage_property_usd,
    begin_datetime
FROM events
WHERE damage_property_usd > (
    SELECT AVG(damage_property_usd)
    FROM events
    WHERE damage_property_usd IS NOT NULL
)
ORDER BY damage_property_usd DESC
LIMIT 20;

-- Query 6: How many events were recorded in each year?
SELECT
    substr(begin_datetime, 1, 4) AS event_year,
    COUNT(*) AS event_count
FROM events
GROUP BY event_year
ORDER BY event_year;

-- Show the query plan before the state index exists.
-- Drop only this index so rerunning the file remains comparable.
DROP INDEX IF EXISTS idx_events_state_fips;
EXPLAIN QUERY PLAN
SELECT event_id
FROM events
WHERE state_fips = 6;

-- Create the state lookup index and show the same query plan again.
CREATE INDEX IF NOT EXISTS idx_events_state_fips
    ON events(state_fips);
EXPLAIN QUERY PLAN
SELECT event_id
FROM events
WHERE state_fips = 6;

-- Index event type for filtering/grouping queries.
CREATE INDEX IF NOT EXISTS idx_events_event_type
    ON events(event_type);
