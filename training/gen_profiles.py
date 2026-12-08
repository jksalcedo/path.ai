"""Generate stratified trait profiles for decision-tree training.

Each profile is synthesized around one cluster's CHED rubric weights, so the
`intent_cluster` is the label. Labelling by rubric argmax alone collapses
clusters that share identical weights (computing/engineering), which made those
classes impossible for the tree to learn. Deduplicating per (intent, profile)
keeps every cluster represented.

Run: python training/gen_profiles.py
"""
import csv
import json
import random
from collections import Counter
from pathlib import Path

DATA = Path("app/data")
OUT = Path("training/data")
OUT.mkdir(parents=True, exist_ok=True)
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

def add(vals, intent, label=None):
    # Deduplicate per intent so clusters with identical rubric weights can each
    # receive a full set of distinct training profiles.
    key = (intent, tuple(vals[t] for t in TRAITS))
    if key in seen:
        return False
    seen.add(key)
    ranked = sorted(colleges, key=lambda c: fit(vals, c["trait_weights"]), reverse=True)
    rows.append({
        "profile_id": f"P{len(rows)+1:04d}", **vals,
        "intent_cluster": intent,
        "label": label or intent,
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

# Phase 3: Ambiguous / flat profiles (~10%) labelled by the rubric argmax
for _ in range(32):
    vals = {t: random.randint(2, 4) for t in TRAITS}
    ranked = sorted(colleges, key=lambda c: fit(vals, c["trait_weights"]), reverse=True)
    add(vals, "ambiguous", label=ranked[0]["id"])

with (OUT / "profiles_labeled.csv").open("w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    wr.writeheader()
    wr.writerows(rows)

counts = Counter(r["label"] for r in rows)
print(f"{len(rows)} profiles -> training/data/profiles_labeled.csv")
print(f"{len(counts)} clusters covered")
print("Class distribution:")
for cls in sorted(counts):
    print(f"  {cls}: {counts[cls]}")
min_count = min(counts.values())
print(f"\nMinimum class count: {min_count} (need ≥2 for stratified split)")
assert min_count >= 2, f"FATAL: class with only {min_count} sample(s)"
