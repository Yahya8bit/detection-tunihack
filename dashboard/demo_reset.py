"""Wipe the dashboard database and reload the full synthetic demo history.

Run from the repository root:  python -m dashboard.demo_reset
Stop the dashboard first (or just restart it afterwards).
"""
from . import db, service


def main() -> None:
    db.clear()
    added = service.seed_samples()
    bad = [r for r in db.list_records(limit=500) if r["decision"] == "NO_VERDICT"]
    print(f"Seeded {added} records into {db.data_dir()}")
    if bad:
        print(f"WARNING: {len(bad)} records are NO_VERDICT (engine failed). First error: {bad[0].get('error')}")
        print("Install the engine dependencies: pip install -r dashboard/requirements.txt")
    else:
        print("All records were inspected by the engine. Start the dashboard with DASHBOARD_DEMO=1.")


if __name__ == "__main__":
    main()
