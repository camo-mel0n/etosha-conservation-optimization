import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# ============================================================
# FILE SETTINGS
# ============================================================
INPUT_CSV = "data/raw/boxplot_input.csv"
OUTPUT_PNG = "figures/statistical/normalized_indicator_boxplot.png"

# ============================================================
# INDICATOR COLUMNS
# ============================================================
indicator_columns = [
    "WBC",
    "WEC",
    "WHC",
    "WPC",
    "WRC",
    "WZC",
    "CWaterhole",
    "CRoad",
    "CBoundary",
    "CRanger",
    "CCA",
    "Celev",
    "RVD",
    "RFC",
    "RTemp",
    "RWind",
    "RM",
    "RTC",
]

# ============================================================
# POSITIVE VS NEGATIVE INDICATORS
# ============================================================
positive_indicators = {"WBC", "WEC", "WHC", "WPC", "WRC", "WZC"}

negative_indicators = {
    "CWaterhole",
    "CRoad",
    "CBoundary",
    "CRanger",
    "CCA",
    "Celev",
    "RVD",
    "RFC",
    "RTemp",
    "RWind",
    "RM",
    "RTC",
}

# ============================================================
# DISPLAY LABELS
# ============================================================
display_labels = {
    "WBC": "W_BC",
    "WEC": "W_EC",
    "WHC": "W_HC",
    "WPC": "W_PC",
    "WRC": "W_RC",
    "WZC": "W_ZC",
    "CWaterhole": "C_WH",
    "CRoad": "C_R",
    "CBoundary": "C_B",
    "CRanger": "C_RG",
    "CCA": "C_CA",
    "Celev": "C_E",
    "RVD": "R_VD",
    "RFC": "R_FC",
    "RTemp": "R_T",
    "RWind": "R_W",
    "RM": "R_M",
    "RTC": "R_TC",
}

# ============================================================
# LOAD DATA
# ============================================================
df = pd.read_csv(INPUT_CSV)

available_columns = [col for col in indicator_columns if col in df.columns]

if not available_columns:
    raise ValueError("None of the specified indicator columns were found in the CSV.")


# ============================================================
# NORMALIZATION FUNCTION
# ============================================================
def min_max_normalize(series, positive=True):
    x = pd.to_numeric(series, errors="coerce")
    xmin = x.min()
    xmax = x.max()

    if pd.isna(xmin) or pd.isna(xmax):
        return pd.Series(np.nan, index=series.index)

    if xmax == xmin:
        return pd.Series(1.0, index=series.index)

    if positive:
        return (x - xmin) / (xmax - xmin)
    else:
        return (xmax - x) / (xmax - xmin)


# ============================================================
# NORMALIZE ALL INDICATORS
# ============================================================
normalized_data = []

for col in available_columns:
    if col in positive_indicators:
        norm_col = min_max_normalize(df[col], positive=True)
    elif col in negative_indicators:
        norm_col = min_max_normalize(df[col], positive=False)
    else:
        norm_col = min_max_normalize(df[col], positive=True)

    normalized_data.append(norm_col.dropna().values)

labels = [display_labels.get(col, col) for col in available_columns]

# ============================================================
# PLOT
# ============================================================
fig, ax = plt.subplots(figsize=(17, 9), dpi=150)

ax.boxplot(
    normalized_data,
    patch_artist=False,
    widths=0.42,  # slightly narrower boxes
    medianprops=dict(color="#ff7f0e", linewidth=1.6),
    boxprops=dict(color="black", linewidth=1.2),
    whiskerprops=dict(color="black", linewidth=1.2),
    capprops=dict(color="black", linewidth=1.2),
    flierprops=dict(
        marker="o",
        markerfacecolor="white",
        markeredgecolor="black",
        markersize=5,  # slightly smaller outliers
        linestyle="none",
        markeredgewidth=1.0,
    ),
)

ax.set_ylabel("Normalized Value", fontsize=15)
ax.set_ylim(-0.08, 1.08)  # a bit more vertical breathing room
ax.set_xticks(range(1, len(labels) + 1))
ax.set_xticklabels(labels, rotation=28, ha="right", fontsize=10)
ax.tick_params(axis="y", labelsize=11)

# add a little horizontal padding
ax.margins(x=0.03)

for spine in ax.spines.values():
    spine.set_linewidth(1.2)

plt.subplots_adjust(left=0.08, right=0.985, top=0.96, bottom=0.2)
plt.savefig(OUTPUT_PNG, bbox_inches="tight", dpi=300)
plt.show()

print(f"Saved boxplot to: {OUTPUT_PNG}")
