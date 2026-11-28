"""Load the demo fixture cases into the dashboard database (safe to run repeatedly).

From the repository root:  python -m dashboard.seed
"""
from dashboard import service

if __name__ == "__main__":
    print(f"Added {service.seed_samples()} demo inspection(s).")
