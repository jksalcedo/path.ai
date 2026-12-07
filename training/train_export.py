"""Train decision tree on rubric-labeled profiles, evaluate, export JSON rules.
Output: training/out/model_rules.json, metrics.json, confusion_matrix.csv
"""
import csv, json
from pathlib import Path
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

DATA, OUT = Path("app/data"), Path("training/out")
OUT.mkdir(parents=True, exist_ok=True)
TRAITS = ["analytical", "creative", "technical", "people", "organizational", "entrepreneurial"]

# --- Load labeled data ---
rows = list(csv.DictReader(
    (Path("training/data") / "profiles_labeled.csv").open(encoding="utf-8")))
X = np.array([[int(r[t]) for t in TRAITS] for r in rows])
y = np.array([r["label"] for r in rows])
classes = sorted(set(y))
print(f"{len(rows)} rows | {len(classes)} classes")

# --- Stratified split ---
from collections import Counter as _Counter
_class_counts = _Counter(y)
_min_class = min(_class_counts.values())
if _min_class < 2:
    raise ValueError(
        f"Class '{min(_class_counts, key=_class_counts.get)}' has only {_min_class} sample(s)."
    )

Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)

# --- Train ---
clf = DecisionTreeClassifier(
    max_depth=6, min_samples_leaf=4, class_weight="balanced", random_state=42)
clf.fit(Xtr, ytr)

# --- Evaluate ---
pred = clf.predict(Xte)
acc = float(accuracy_score(yte, pred))
f1 = float(f1_score(yte, pred, average="macro", zero_division=0))

# Top-3 hit rate (matches proposal: "at least one recommended program")
proba = clf.predict_proba(Xte)
top3_idx = np.argsort(proba, axis=1)[:, -3:]
top3_hit = float(np.mean([
    yte[i] in clf.classes_[top3_idx[i]] for i in range(len(yte))
]))

print(f"Accuracy:     {acc:.3f}")
print(f"Macro F1:     {f1:.3f}")
print(f"Top-3 hit:    {top3_hit:.3f}  ← primary metric (proposal §Week 7)")

# --- Confusion matrix ---
cm = confusion_matrix(yte, pred, labels=classes)
with (OUT / "confusion_matrix.csv").open("w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow([""] + classes)
    for lbl, row in zip(classes, cm):
        wr.writerow([lbl] + list(row))

# --- Export tree as pure JSON---
t = clf.tree_
nodes = []

def walk(i):
    if t.children_left[i] == -1:
        counts = t.value[i][0]
        total = counts.sum() or 1
        nodes.append({
            "id": int(i), "leaf": True,
            "class": str(clf.classes_[int(counts.argmax())]),
            "distribution": {
                str(clf.classes_[j]): round(float(counts[j] / total), 4)
                for j in range(len(clf.classes_)) if counts[j] > 0
            },
            "n": int(t.n_node_samples[i]),
        })
    else:
        nodes.append({
            "id": int(i), "leaf": False,
            "feature": TRAITS[t.feature[i]],
            "threshold": round(float(t.threshold[i]), 4),
            "left": int(t.children_left[i]),
            "right": int(t.children_right[i]),
            "n": int(t.n_node_samples[i]),
        })
        walk(t.children_left[i])
        walk(t.children_right[i])

walk(0)

rules = {
    "format": "decision_tree_v1",
    "target": "college_id",
    "features": TRAITS,
    "classes": [str(c) for c in clf.classes_],
    "root": 0,
    "nodes": nodes,
    "status": "Trained offline on CHED-rubric-derived labels; inference-only on device.",
}
(OUT / "model_rules.json").write_text(json.dumps(rules, indent=2), encoding="utf-8")

metrics = {
    "n_rows": len(rows), "n_classes": len(classes),
    "test_size": len(yte),
    "accuracy": acc, "macro_f1": f1, "top3_hit_rate": top3_hit,
    "model": "DecisionTreeClassifier(max_depth=6, min_samples_leaf=4, balanced)",
    "ground_truth_source": "CHED PSG-derived rubric weights (colleges.json)",
}
(OUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

print(f"\nExported {len(nodes)} nodes -> training/out/model_rules.json")
print(f"Copy to app: cp training/out/model_rules.json app/data/model_rules.json")
