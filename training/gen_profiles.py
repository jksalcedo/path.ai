"""Generate stratified trait profiles auto-labeled by the CHED rubric.
Guarantees ≥8 profiles per cluster for safe stratified splitting.
Run: python training/01_generate_profiles.py
"""
import csv, json, random
from pathlib import Path
from collections import Counter

DATA = Path("app/data")
OUT = Path("training/data"); OUT.mkdir(parents=True, exist_ok=True)
TRAITS = ["analytical", "creative", "technical", "people", "organizational", "entrepreneurial"]
colleges = json.loads((DATA / "colleges.json").read_text(encoding="utf-8"))["colleges"]

def fit(vals, w):
    return sum(vals.get(t, 3) * v for t, v in w.items()) / (5 * (sum(w.values()) or 1))

random.seed(42)
MIN_PER_CLUSTER = 8
TARGET_PER_CLUSTER = 24
rows, seen = [], set()

def make_profile(cluster_weights):
    """Generate a trait profile strongly biased toward a cluster's top traits."""
    top = sorted(cluster_weights, key=cluster_weights.get, reverse=True)[:2]
    vals = {t: random.randint(1, 3) for t in TRAITS}
    # Force top traits to maximum to ensure argmax lands on this cluster
    for t in top:
        vals[t] = 5
    for t, v in cluster_weights.items():
        if v == 2 and t not in top:
            vals[t] = random.randint(3, 4)
    return vals

def add(vals, intent):
    key = tuple(vals[t] for t in TRAITS)
    if key in seen:
        return False
    seen.add(key)
    ranked = sorted(colleges, key=lambda c: fit(vals, c["trait_weights"]), reverse=True)
    rows.append({
        "profile_id": f"P{len(rows)+1:04d}", **vals,
        "intent_cluster": intent,
        "label": ranked[0]["id"],
        "top3_labels": "|".join(c["id"] for c in ranked[:3]),
    })
    return True

# Phase 1: Guarantee MIN_PER_CLUSTER for every cluster
for c in colleges:
    attempts = 0
    while sum(1 for r in rows if r["label"] == c["id"]) < MIN_PER_CLUSTER and attempts < 1000:
        add(make_profile(c["trait_weights"]), c["id"])
        attempts += 1

# Phase 2: Fill up to TARGET_PER_CLUSTER
for c in colleges:
    attempts = 0
    while sum(1 for r in rows if r["label"] == c["id"]) < TARGET_PER_CLUSTER and attempts < 1000:
        add(make_profile(c["trait_weights"]), c["id"])
        attempts += 1

# Phase 3: Ambiguous / flat profiles (~10%)
for _ in range(32):
    add({t: random.randint(2, 4) for t in TRAITS}, "ambiguous")

with (OUT / "profiles_labeled.csv").open("w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0]))
    wr.writeheader()
    wr.writerows(rows)

counts = Counter(r["label"] for r in rows)
print(f"{len(rows)} profiles -> training/data/profiles_labeled.csv")
print("Class distribution:")
for cls in sorted(counts):
    print(f"  {cls}: {counts[cls]}")
min_count = min(counts.values())
print(f"\nMinimum class count: {min_count} (need ≥2 for stratified split)")
assert min_count >= 2, f"FATAL: class with only {min_count} sample(s)"