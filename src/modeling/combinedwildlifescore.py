import pandas as pd
import numpy as np

df = pd.read_csv("wildlife_counts_by_zone.csv")

weights = {
    "Rhino": 1,
    "Elephant": 0.5846435888,
    "Zebra": 0.5056033937,
    "Predator": 0.4851791807,
    "Herbivore": 0.3855193192,
    "Bird": 0.1160465634,
}

total_weight = sum(weights.values())
weights = {k: v / total_weight for k, v in weights.items()}

df["wildlife_score"] = (
    df["Bird"] * weights["Bird"]
    + df["Elephant"] * weights["Elephant"]
    + df["Herbivore"] * weights["Herbivore"]
    + df["Predator"] * weights["Predator"]
    + df["Rhino"] * weights["Rhino"]
    + df["Zebra"] * weights["Zebra"]
)

df["wildlife_score_log"] = np.log1p(df["wildlife_score"])

min_score = df["wildlife_score_log"].min()
max_score = df["wildlife_score_log"].max()

if max_score > min_score:
    df["wildlife_score_normalized"] = (df["wildlife_score_log"] - min_score) / (
        max_score - min_score
    )
else:
    df["wildlife_score_normalized"] = 0.0

df.to_csv("wildlife_scores_by_zone.csv", index=False)

print("Saved: wildlife_scores_by_zone.csv")
