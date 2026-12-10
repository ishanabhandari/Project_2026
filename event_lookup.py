import argparse
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "data" / "storm_events.db"


def lookup_events(
    state_name: str,
    event_type: str | None = None,
    limit: int = 10,
) -> list[dict[str, object]]:
    """Return recent events for a state, optionally filtered by event type."""
    if not state_name or not state_name.strip():
        raise ValueError("state_name must not be empty")
    if event_type is not None and not event_type.strip():
        raise ValueError("event_type must not be empty when provided")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")

    query = """
        SELECT
            e.event_id,
            s.state_name,
            e.event_type,
            e.begin_datetime,
            e.cz_name,
            e.deaths_direct + e.deaths_indirect AS total_deaths,
            e.damage_property_usd
        FROM events AS e
        JOIN states AS s ON e.state_fips = s.state_fips
        WHERE s.state_name = ? COLLATE NOCASE
    """
    params: list[str | int] = [state_name.strip()]

    if event_type is not None:
        query += " AND e.event_type = ? COLLATE NOCASE"
        params.append(event_type.strip())

    query += " ORDER BY e.begin_datetime DESC, e.event_id DESC LIMIT ?"
    params.append(limit)

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Look up recent NOAA storm events by state."
    )
    parser.add_argument("state_name", help="State/location name, e.g. California")
    parser.add_argument(
        "event_type",
        nargs="?",
        help="Optional event type, e.g. Tornado",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of matching events to display (default: 10)",
    )
    args = parser.parse_args()

    try:
        events = lookup_events(args.state_name, args.event_type, args.limit)
    except ValueError as error:
        parser.error(str(error))

    if not events:
        print("No matching events found.")
        return 0

    print(f"Found {len(events)} matching events:")
    for event in events:
        damage = event["damage_property_usd"]
        damage_text = f"${damage:,.0f}" if damage is not None else "Unknown"
        print(
            f"  ID {event['event_id']} | {event['state_name']} | "
            f"{event['event_type']} | {event['begin_datetime']} | "
            f"{event['cz_name']} | Deaths: {event['total_deaths']} | "
            f"Property damage: {damage_text}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
