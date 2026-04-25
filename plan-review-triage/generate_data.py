"""
Synthetic Building & Safety plan review queue generator.
Produces plan_review_queue.csv with realistic-looking data for the demo.
Run once: python generate_data.py
"""
import random
from datetime import datetime, timedelta
import pandas as pd
from faker import Faker

fake = Faker()
random.seed(42)
Faker.seed(42)

# --- Reference data (realistic Building & Safety case types) ---
CASE_TYPES = {
    "BLDR-Residential":   {"base_sla_days": 20, "typical_valuation": (80_000, 400_000), "disciplines_pool": ["Structural", "Mechanical", "Electrical", "Plumbing"]},
    "BLDR-Commercial":    {"base_sla_days": 30, "typical_valuation": (500_000, 5_000_000), "disciplines_pool": ["Structural", "Mechanical", "Electrical", "Plumbing", "Fire"]},
    "BLDG-Alteration":    {"base_sla_days": 15, "typical_valuation": (20_000, 150_000), "disciplines_pool": ["Structural", "Electrical"]},
    "POOL":               {"base_sla_days": 10, "typical_valuation": (40_000, 120_000), "disciplines_pool": ["Structural", "Plumbing", "Electrical"]},
    "GRDN-Grading":       {"base_sla_days": 25, "typical_valuation": (50_000, 600_000), "disciplines_pool": ["Grading", "Drainage"]},
    "ELEC":               {"base_sla_days": 7,  "typical_valuation": (5_000, 40_000), "disciplines_pool": ["Electrical"]},
    "PLMB":               {"base_sla_days": 7,  "typical_valuation": (5_000, 30_000), "disciplines_pool": ["Plumbing"]},
    "MECH":               {"base_sla_days": 7,  "typical_valuation": (10_000, 50_000), "disciplines_pool": ["Mechanical"]},
    "SOLR-Solar":         {"base_sla_days": 10, "typical_valuation": (15_000, 60_000), "disciplines_pool": ["Electrical", "Structural"]},
    "ADU":                {"base_sla_days": 20, "typical_valuation": (100_000, 350_000), "disciplines_pool": ["Structural", "Mechanical", "Electrical", "Plumbing"]},
}

REVIEWERS = [
    "A. Nguyen", "B. Patel", "C. Hernandez", "D. Kim",
    "E. Johnson", "F. Ramirez", "G. Chen", "H. Rodriguez",
]

STATUSES = ["New", "In Review", "Corrections Issued", "Resubmitted", "On Hold"]
STATUS_WEIGHTS = [0.15, 0.45, 0.20, 0.15, 0.05]

# Generic district names — replace with your jurisdiction's regions
DISTRICTS = ["North District", "Central District", "South District",
             "East District", "West District", "Coastal District"]


def generate_apn():
    """Assessor parcel number — industry-standard format."""
    return f"{random.randint(1000,9999)}-{random.randint(100,999)}-{random.randint(100,999)}"


def generate_record(today, i):
    case_type = random.choices(
        list(CASE_TYPES.keys()),
        weights=[15, 8, 12, 6, 8, 10, 10, 8, 10, 13],  # residential-heavy
    )[0]
    meta = CASE_TYPES[case_type]

    # Submit date: mostly recent, some old/stale
    days_since_submit = random.choices(
        [random.randint(0, 5), random.randint(6, 20), random.randint(21, 60)],
        weights=[0.5, 0.35, 0.15],
    )[0]
    submit_date = today - timedelta(days=days_since_submit)

    # Review cycle: most are cycle 1, some cycle 2-3
    review_cycle = random.choices([1, 2, 3], weights=[0.65, 0.25, 0.10])[0]

    status = random.choices(STATUSES, weights=STATUS_WEIGHTS)[0]

    # Disciplines: 1 to len(pool)
    pool = meta["disciplines_pool"]
    n_disc = random.randint(1, len(pool))
    disciplines = random.sample(pool, n_disc)

    # Dwelling units (only some case types have them)
    if case_type in ("BLDR-Residential", "ADU"):
        dwelling_units = random.choices([1, 2, 3, 4], weights=[0.7, 0.15, 0.1, 0.05])[0]
    elif case_type == "BLDR-Commercial":
        dwelling_units = random.choices([0, 10, 40, 120], weights=[0.6, 0.2, 0.15, 0.05])[0]
    else:
        dwelling_units = 0

    # Valuation
    lo, hi = meta["typical_valuation"]
    valuation = random.randint(lo, hi)

    # SLA deadline
    sla_deadline = submit_date + timedelta(days=meta["base_sla_days"])

    # Last activity: somewhere between submit and today
    last_activity_days_ago = random.randint(0, max(days_since_submit, 0))
    last_activity = today - timedelta(days=last_activity_days_ago)

    return {
        "plan_number": f"PR{today.year}{i:06d}",
        "project_number": f"PRJ{today.year}-{i:06d}",
        "case_type": case_type,
        "status": status,
        "reviewer": random.choice(REVIEWERS),
        "district": random.choice(DISTRICTS),
        "apn": generate_apn(),
        "address": fake.street_address(),
        "applicant": fake.name(),
        "company": fake.company() if random.random() > 0.4 else "",
        "submit_date": submit_date.date(),
        "sla_deadline": sla_deadline.date(),
        "last_activity_date": last_activity.date(),
        "review_cycle": review_cycle,
        "disciplines": ", ".join(sorted(disciplines)),
        "n_disciplines": len(disciplines),
        "dwelling_units": dwelling_units,
        "valuation_usd": valuation,
        "project_description": fake.sentence(nb_words=10),
    }


def main(n_records=180, out_path="plan_review_queue.csv"):
    today = datetime.today()
    records = [generate_record(today, i) for i in range(1, n_records + 1)]
    df = pd.DataFrame(records)
    df.to_csv(out_path, index=False)
    print(f"Generated {len(df)} records -> {out_path}")
    print(f"   Case type mix:\n{df['case_type'].value_counts().to_string()}")
    print(f"   Status mix:\n{df['status'].value_counts().to_string()}")


if __name__ == "__main__":
    main()
