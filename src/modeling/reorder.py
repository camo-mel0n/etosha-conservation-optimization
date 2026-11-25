import pandas as pd

# Load your scored CSV
df = pd.read_csv("wildlife_scores_by_zone.csv")

# Define the desired within-waterhole order
ring_order = {
    "R1": 1,
    "R2": 2,
    "UNK": 3,  # or use "R3" later if you rename it
    "OR": 4,
}

# Create a temporary sort key
df["ring_sort"] = df["ring_code"].map(ring_order).fillna(99)

# Sort by waterhole first, then cell/ring within that waterhole
df = df.sort_values(
    by=["waterhole_id", "ring_sort", "zone_id"], ascending=[True, True, True]
).reset_index(drop=True)

# Reassign cell_id so it matches the new order
df["cell_id"] = range(1, len(df) + 1)

# Drop temporary column
df = df.drop(columns=["ring_sort"])

# Save reordered output
df.to_csv("wildlife_scores_by_zone_reordered.csv", index=False)

print("Saved: wildlife_scores_by_zone_reordered.csv")
