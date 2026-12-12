import os
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "storm_events.db")
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

conn = sqlite3.connect(DB_PATH)

# 1. Table and Plot 1: Annual Storm Events and Damage (2017-2024)
annual_df = pd.read_sql_query("""
SELECT
        SUBSTR(begin_datetime, 1, 4) AS year,
        COUNT(*) AS event_count,
        SUM(deaths_direct + deaths_indirect) AS total_deaths,
        SUM(injuries_direct + injuries_indirect) AS total_injuries,
        SUM(COALESCE(damage_property_usd, 0) + COALESCE(damage_crops_usd, 0)) / 1e9 AS total_damage_billions
    FROM events
    GROUP BY year
    ORDER BY year
""", conn)
print("\n=== Table 1: Annual Storm Summary (2017–2024) ===")
print(annual_df.to_string(index=False))
annual_df.to_csv(os.path.join(OUT_DIR, "table1_annual_summary.csv"), index=False)

fig, ax1 = plt.subplots(figsize=(9, 5))
bars = ax1.bar(annual_df["year"], annual_df["event_count"], color="#4C72B0", alpha=0.8, label="Event Count")
ax1.set_xlabel("Year")
ax1.set_ylabel("Recorded Storm Events", color="#4C72B0")
ax1.tick_params(axis="y", labelcolor="#4C72B0")

ax2 = ax1.twinx()
ax2.plot(annual_df["year"], annual_df["total_damage_billions"], color="#DD8452", marker="o", linewidth=2.5, label="Total Damage ($B)")
ax2.set_ylabel("Total Property & Crop Damage ($ Billions)", color="#DD8452")
ax2.tick_params(axis="y", labelcolor="#DD8452")

plt.title("NOAA Storm Events & Economic Damage by Year (2017–2024)")
fig.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig1_annual_events_and_damage.png"), dpi=300)
plt.close()

# 2. Table and Plot 2: Top 10 US States by Recorded Property and Crop Damage
top_states_df = pd.read_sql_query("""
    SELECT
        s.state_name,
        COUNT(*) AS event_count,
        SUM(COALESCE(e.damage_property_usd, 0)) / 1e9 AS property_damage_billions,
        SUM(COALESCE(e.damage_crops_usd, 0)) / 1e9 AS crop_damage_billions,
        SUM(COALESCE(e.damage_property_usd, 0) + COALESCE(e.damage_crops_usd, 0)) / 1e9 AS total_damage_billions
    FROM events AS e
    JOIN states AS s ON e.state_fips = s.state_fips
    WHERE s.is_us_state = 1
    GROUP BY s.state_fips, s.state_name
    ORDER BY total_damage_billions DESC
    LIMIT 10
""", conn)

print("\n=== Table 2: Top 10 US States by Total Damage (2017–2024) ===")
print(top_states_df.to_string(index=False))
top_states_df.to_csv(os.path.join(OUT_DIR, "table2_top10_states_damage.csv"), index=False)

plot_states = top_states_df.iloc[::-1]  # Reverse so largest bar is at the top
plt.figure(figsize=(9, 5))
plt.barh(plot_states["state_name"], plot_states["total_damage_billions"], color="#2E7D32")
plt.xlabel("Total Property & Crop Damage ($ Billions)")
plt.title("Top 10 U.S. States by Storm Damage (2017–2024)")
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig2_top10_states_damage.png"), dpi=300)
plt.close()

# 3. Table and Plot 3: Top 10 Deadliest Storm Event Types & Fatality Types
deadliest_df = pd.read_sql_query("""
    SELECT
        e.event_type,
        SUM(CASE WHEN f.fatality_type = 'D' THEN 1 ELSE 0 END) AS direct_deaths,
        SUM(CASE WHEN f.fatality_type = 'I' THEN 1 ELSE 0 END) AS indirect_deaths,
        COUNT(f.fat_id) AS total_fatalities
    FROM fatalities AS f
    JOIN events AS e ON f.event_id = e.event_id
    GROUP BY e.event_type
    ORDER BY total_fatalities DESC
    LIMIT 10
""", conn)

print("\n=== Table 3: Top 10 Deadliest Event Types (2017–2024) ===")
print(deadliest_df.to_string(index=False))
deadliest_df.to_csv(os.path.join(OUT_DIR, "table3_deadliest_events.csv"), index=False)

plot_deadly = deadliest_df.iloc[::-1]
plt.figure(figsize=(9, 5))
plt.barh(plot_deadly["event_type"], plot_deadly["direct_deaths"], color="#C62828", label="Direct Deaths (D)")
plt.barh(
    plot_deadly["event_type"],
    plot_deadly["indirect_deaths"],
    left=plot_deadly["direct_deaths"],
    color="#EF9A9A",
    label="Indirect Deaths (I)"
)
plt.xlabel("Recorded Fatalities")
plt.title("Top 10 Deadliest Weather Event Types: Direct vs. Indirect (2017–2024)")
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig3_deadliest_event_types.png"), dpi=300)
plt.close()

conn.close()
print("\nSaved all 3 tables (CSV) and 3 plots (PNG) to outputs/.")