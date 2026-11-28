"""
Helper functions for the CDC PLACES dashboard (app.py).

These functions load the cleaned county file and build the summary tables
the dashboard shows. They don't use Streamlit, so they can also be used in a
notebook or tested on their own.

Notes on the data
-----------------
- The wide file has one row per county. It also has one national row
  (stateabbr "US", locationid "00059"). That row is CDC's own estimate for the
  whole country, so we keep it as the national benchmark and take it out of the
  county data.
- The population columns are almost all blank in the cleaned file, so the
  state summaries are *unweighted*: every county counts the same, whether it
  has 500 people or 5 million. A state's county average is therefore not the
  same thing as that state's overall prevalence.
"""

from pathlib import Path

import pandas as pd

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "places_county_clean_wide.csv"

# Column name -> label shown in the dashboard
INDICATORS = {
    "diabetes_pct": "Diabetes",
    "obesity_pct": "Obesity",
    "uninsured_pct": "No health insurance (ages 18-64)",
}

# Short labels for chart axes and table headers
SHORT_LABELS = {
    "diabetes_pct": "Diabetes (%)",
    "obesity_pct": "Obesity (%)",
    "uninsured_pct": "Uninsured (%)",
}

NATIONAL_ABBR = "US"


# ----------------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------------
def load_data(path=DATA_PATH):
    """
    Read the cleaned wide file.

    Returns
    -------
    counties : DataFrame
        One row per county (the national row removed), with an extra
        "county_label" column like "Autauga, AL" for dropdowns and charts.
    national : Series or None
        The national estimate for each indicator, or None if the file has no
        national row.
    """
    df = pd.read_csv(path, dtype={"locationid": str})

    is_national = df["stateabbr"] == NATIONAL_ABBR
    national = None
    if is_national.any():
        national = df.loc[is_national, list(INDICATORS)].iloc[0]

    counties = df[~is_national].copy()
    counties["county_label"] = counties["locationname"] + ", " + counties["stateabbr"]
    counties = counties.sort_values(["statedesc", "locationname"]).reset_index(drop=True)
    return counties, national


# ----------------------------------------------------------------------------
# Summaries
# ----------------------------------------------------------------------------
def state_summary(counties, indicator):
    """
    One row per state for a single indicator.

    Columns: state, number of counties, county average, median, lowest and
    highest county value, and the state's rank (1 = highest county average).
    """
    summary = (
        counties.groupby(["statedesc", "stateabbr"])[indicator]
        .agg(counties="count", average="mean", median="median", lowest="min", highest="max")
        .reset_index()
        .rename(columns={"statedesc": "state", "stateabbr": "abbr"})
    )
    summary["rank"] = summary["average"].rank(ascending=False, method="min").astype(int)
    summary = summary.sort_values("average", ascending=False).reset_index(drop=True)
    return summary


def state_averages(counties):
    """Unweighted county average of every indicator, one row per state."""
    return counties.groupby("stateabbr")[list(INDICATORS)].mean()


def compare_to_state_average(selected, counties):
    """
    Compare each selected county to the average of the counties in its own state.

    For each indicator we add:
      - <indicator>_state_avg : the state's county average
      - <indicator>_diff      : county value minus the state average
      - <indicator>_vs_state  : "Higher", "Lower" or "Not clearly different".
        A county only counts as higher or lower when its whole confidence
        interval sits above or below the state average. This follows the data
        note that small differences between counties should be treated with
        caution.
    """
    averages = state_averages(counties)
    result = selected.copy()

    for col in INDICATORS:
        state_avg = result["stateabbr"].map(averages[col])
        result[f"{col}_state_avg"] = state_avg
        result[f"{col}_diff"] = result[col] - state_avg

        result[f"{col}_vs_state"] = "Not clearly different"
        result.loc[result[f"{col}_low"] > state_avg, f"{col}_vs_state"] = "Higher"
        result.loc[result[f"{col}_high"] < state_avg, f"{col}_vs_state"] = "Lower"

    return result


def comparison_table(selected, counties):
    """
    A display-ready table for the selected counties: value, 95% CI, state
    average and the higher/lower call for each indicator.
    """
    compared = compare_to_state_average(selected, counties)
    table = pd.DataFrame({"County": compared["county_label"]})

    for col, label in SHORT_LABELS.items():
        table[label] = compared[col].round(1)
        table[f"{label} 95% CI"] = (
            compared[f"{col}_low"].map("{:.1f}".format)
            + " to "
            + compared[f"{col}_high"].map("{:.1f}".format)
        )
        table[f"{label} state avg"] = compared[f"{col}_state_avg"].round(1)
        table[f"{label} vs state"] = compared[f"{col}_vs_state"]

    return table


def scope_summary(counties, national=None):
    """
    Summary of every indicator for the counties currently in view: number of
    counties, county average, median, lowest, highest, and the national
    estimate for reference.
    """
    rows = []
    for col, label in INDICATORS.items():
        values = counties[col]
        rows.append(
            {
                "Indicator": label,
                "Counties": int(values.count()),
                "County average (%)": round(values.mean(), 1),
                "Median (%)": round(values.median(), 1),
                "Lowest (%)": round(values.min(), 1),
                "Highest (%)": round(values.max(), 1),
                "National estimate (%)": round(national[col], 1) if national is not None else None,
            }
        )
    return pd.DataFrame(rows)


def correlation(counties, x_col, y_col):
    """Pearson correlation between two indicators across the counties in view."""
    if len(counties) < 3:
        return None
    return counties[x_col].corr(counties[y_col])
