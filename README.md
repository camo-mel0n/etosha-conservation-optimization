# Protecting Wildlife at Scale

### Spatial Modeling and Conservation Resource Optimization in Etosha National Park

**2026 International Mathematical Modeling Challenge (IMMC) — S Award**

## Overview

This project develops a mathematical and computational framework
for evaluating wildlife protection and optimizing conservation
resource allocation in Etosha National Park, Namibia.

The framework integrates spatial geometry, environmental data,
statistical weighting, nonlinear optimization, and sensitivity
analysis to support conservation decision-making.

## Methodology

- Voronoi tessellation and concentric spatial partitioning
- Construction of 177 management cells
- Environmental and wildlife indicator normalization
- Independence Weighting Method (IWM)
- Minimum Discriminant Entropy (MDE)
- Protection and resource allocation priority modeling
- Genetic algorithm optimization
- Sensitivity and robustness analysis

## Statistical Analysis

![Normalized Indicators](figures/statistical/normalized_indicator_boxplot.png)

The normalized indicator distributions illustrate variation
across wildlife, coverage, and environmental risk factors.

## Repository Structure

| Directory | Contents |
|---|---|
| src/geospatial | Spatial partitioning and data processing |
| src/modeling | Wildlife and conservation scoring |
| src/analysis | Sensitivity analysis |
| src/visualization | Statistical and spatial visualization |
| data | Input and processed datasets |
| results | Numerical model outputs |
| figures | Generated research visualizations |
| paper | Original competition research paper |
| archive | Earlier model implementations |

## Installation

Python dependencies can be installed using:

    python3 -m pip install -r requirements.txt

## Reproducing Figures

Run the following commands from the repository root:

    python3 src/visualization/boxplot.py
    python3 src/visualization/spiders.py

## Research Paper

The original competition submission documents the mathematical
derivations, modeling assumptions, methodology, and results.

[Read the research paper](paper/Protecting_Wildlife_at_Scale.pdf)

## Research Status

This repository documents the original collaborative IMMC
research project. Subsequent repository organization and
portability improvements are distinguished from the original
competition work.

The model is an academic decision-support framework, not a
field-validated operational conservation system.

## Contributors

Developed collaboratively by the IMMC competition team.
Individual contributions will be documented with team approval.

## Data Availability

Sensitive wildlife-location data and third-party materials
are subject to review before public release.

## Original Research Workbook

[IMMC Data.xlsx](data/raw/IMMC%20Data.xlsx)

The original competition workbook preserves collected data,
intermediate calculations, wildlife scoring, risk indicators,
coverage analysis, protection and priority scores, and
sensitivity analysis.

The workbook supplements the Python implementation and
provides additional documentation of the original
mathematical modeling workflow.

Full end-to-end numerical reproducibility has not yet
been established.
