import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# ============================================================
# FILE SETTINGS
# ============================================================
INPUT_XLSX = "data/raw/IMMC Data (3).xlsx"

SELECTED_CELL_ID = None  # set to e.g. "30_2" if you want a specific one

OUTPUT_SINGLE_VS_AVG = "figures/statistical/radar_top_cell_vs_average.png"
OUTPUT_TOP3 = "figures/statistical/radar_top_3_cells.png"

# ============================================================
# LOAD SHEETS
# ============================================================
risk_df = pd.read_excel(INPUT_XLSX, sheet_name="RISK SCORES")
coverage_df = pd.read_excel(INPUT_XLSX, sheet_name="Coverage Data")
priority_df = pd.read_excel(INPUT_XLSX, sheet_name="FINAL PRIORITY")

risk_df.columns = [str(c).strip() for c in risk_df.columns]
coverage_df.columns = [str(c).strip() for c in coverage_df.columns]
priority_df.columns = [str(c).strip() for c in priority_df.columns]

priority_df = priority_df[priority_df["cell_id"].notna()].copy()
priority_df = priority_df[
    priority_df["cell_id"].astype(str).str.contains(r"^\d+_\d+$", regex=True)
].copy()

# ============================================================
# SELECT / RENAME COLUMNS
# ============================================================
risk_use = risk_df[
    ["CELL_ID", "Poaching Score_norm", "Fire Score_norm", "tourism score"]
].copy()

risk_use = risk_use.rename(
    columns={
        "CELL_ID": "cell_id",
        "Poaching Score_norm": "Poaching Risk",
        "Fire Score_norm": "Fire Risk",
        "tourism score": "Human-Wildlife Risk",
    }
)

coverage_use = coverage_df[["cell_id", "Coverage Score"]].copy()

coverage_use = coverage_use.rename(columns={"Coverage Score": "Coverage"})

priority_use = priority_df[["cell_id", "W_i", "protection_i", "priority_i"]].copy()

priority_use = priority_use.rename(
    columns={"W_i": "Wildlife Importance", "protection_i": "Protection"}
)

# ============================================================
# MERGE
# ============================================================
df = priority_use.merge(risk_use, on="cell_id", how="left")
df = df.merge(coverage_use, on="cell_id", how="left")

df["Protection Deficit"] = 1 - pd.to_numeric(df["Protection"], errors="coerce")

radar_vars = [
    "Wildlife Importance",
    "Poaching Risk",
    "Fire Risk",
    "Human-Wildlife Risk",
    "Coverage",
    "Protection Deficit",
]

for col in radar_vars + ["priority_i"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.dropna(subset=radar_vars + ["priority_i"]).copy()

if df.empty:
    raise ValueError("No valid merged data found after cleaning workbook sheets.")

# ============================================================
# DISPLAY LABELS
# ============================================================
label_map = {
    "Wildlife Importance": "Wildlife\nImportance",
    "Poaching Risk": "Poaching\nRisk",
    "Fire Risk": "Fire\nRisk",
    "Human-Wildlife Risk": "Human-Wildlife\nRisk",
    "Coverage": "Coverage",
    "Protection Deficit": "Protection\nDeficit",
}

display_categories = [label_map[v] for v in radar_vars]

# ============================================================
# COLORS
# ============================================================
BLUE = "#6C9BCF"
RUST = "#C9835A"
SAGE = "#8EA77A"

BLUE_FILL = "#AFC6E3"
RUST_FILL = "#E2B79B"
SAGE_FILL = "#BCC9B0"

GRID = "#D5D5D5"
TEXT = "#2F2F2F"
WHITE = "#FFFFFF"


# ============================================================
# RADAR PLOT FUNCTION
# ============================================================
def make_radar_plot(categories, series_dict, output_png, colors, fills):
    N = len(categories)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(8.6, 8.6), subplot_kw=dict(polar=True))
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)

    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=12, color=TEXT, fontweight="bold")
    ax.tick_params(axis="x", pad=18)

    ax.set_ylim(0, 1)
    ax.set_yticks(np.linspace(0.1, 1.0, 10))
    ax.set_yticklabels([])
    ax.grid(True, color=GRID, linewidth=1.3, alpha=0.9)

    ax.spines["polar"].set_color("#8C8C8C")
    ax.spines["polar"].set_linewidth(1.3)

    for (label, values), line_color, fill_color in zip(
        series_dict.items(), colors, fills
    ):
        vals = list(values) + [values[0]]
        ax.plot(angles, vals, color=line_color, linewidth=2.8, label=label, zorder=3)
        ax.fill(angles, vals, color=fill_color, alpha=0.16, zorder=2)

    legend = ax.legend(
        loc="upper left",
        bbox_to_anchor=(0.88, 0.1),
        frameon=True,
        fontsize=12,
        prop={"weight": "bold", "size": 12},
    )
    legend.get_frame().set_facecolor(WHITE)
    legend.get_frame().set_edgecolor("#B8B8B8")
    legend.get_frame().set_linewidth(1.1)

    plt.subplots_adjust(left=0.08, right=0.88, top=0.95, bottom=0.08)
    plt.savefig(output_png, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.show()

    print(f"Saved: {output_png}")


# ============================================================
# 1) TOP CELL VS AVERAGE
# ============================================================
park_average = df[radar_vars].mean()

if SELECTED_CELL_ID is None:
    selected_row = df.sort_values("priority_i", ascending=False).iloc[0]
else:
    match = df[df["cell_id"] == SELECTED_CELL_ID]
    if match.empty:
        raise ValueError(f"Selected cell_id '{SELECTED_CELL_ID}' not found.")
    selected_row = match.iloc[0]

single_vs_avg_series = {
    "Average": park_average.tolist(),
    "Top Cell": selected_row[radar_vars].tolist(),
}

make_radar_plot(
    categories=display_categories,
    series_dict=single_vs_avg_series,
    output_png=OUTPUT_SINGLE_VS_AVG,
    colors=[BLUE, RUST],
    fills=[BLUE_FILL, RUST_FILL],
)

# ============================================================
# 2) TOP 3 CELLS
# ============================================================
top3 = df.sort_values("priority_i", ascending=False).head(3).copy()

top3_series = {
    "Top Cell 1": top3.iloc[0][radar_vars].tolist(),
    "Top Cell 2": top3.iloc[1][radar_vars].tolist(),
    "Top Cell 3": top3.iloc[2][radar_vars].tolist(),
}

make_radar_plot(
    categories=display_categories,
    series_dict=top3_series,
    output_png=OUTPUT_TOP3,
    colors=[BLUE, RUST, SAGE],
    fills=[BLUE_FILL, RUST_FILL, SAGE_FILL],
)

# ============================================================
# OPTIONAL SUMMARY
# ============================================================
print("\nTop cell used in first radar chart:")
print(selected_row[["cell_id", "priority_i"] + radar_vars].to_string())

print("\nTop 3 cells used in second radar chart:")
print(top3[["cell_id", "priority_i"] + radar_vars].to_string(index=False))
