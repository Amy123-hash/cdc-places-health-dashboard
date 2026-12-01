"""
Helper functions for the CDC PLACES dashboard (app.py).

These functions load the cleaned county file and build the summary tables
the dashboard shows. They don't use Streamlit, so they can also be used in a
notebook or tested on their own.

Notes on the data
-----------------
- The wide file has one row per county. Kentucky and Pennsylvania are not in
  it, because CDC did not provide estimates for them in this release.
- State and U.S. averages are weighted by each county's adult population
  (totalpop18plus), so a county with 5 million adults counts more than one with
  500. The uninsured measure only covers ages 18-64, but the file only has the
  18+ population, so we use that as the weight for all three indicators.
- State averages are calculated from the county estimates. They are close
  to, but not the same as, CDC's own state estimates.
- The U.S. numbers come from CDC's national estimate in
  places_national_clean.csv. If that file is missing, we fall back to the
  population-weighted average of all the counties.
"""

from pathlib import Path

import pandas as pd

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_PATH = DATA_DIR / "places_county_clean_wide.csv"
NATIONAL_PATH = DATA_DIR / "places_national_clean.csv"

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

# Adult population, used to weight state and U.S. averages
WEIGHT_COL = "totalpop18plus"

# Older versions of the cleaned file had a national "United States" row.
# We drop it if it's there, so it never gets counted as a county.
NATIONAL_ABBR = "US"

# Names for where the U.S. numbers came from (stored as the Series name)
CDC_NATIONAL = "CDC national estimate"
COUNTY_NATIONAL = "Weighted average of all counties"


# ----------------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------------
def load_data(path=DATA_PATH, national_path=NATIONAL_PATH):
    """
    Read the cleaned county file and the U.S. benchmark.

    Returns
    -------
    counties : DataFrame
        One row per county, with an extra "county_label" column like
        "Autauga, AL" for dropdowns and charts.
    national : Series
        The U.S. value of each indicator. This is CDC's national estimate
        (with its 95% CI in the <indicator>_low and _high entries) when
        places_national_clean.csv is available. Otherwise it's the
        population-weighted average of all the counties. national.name says
        which one it is (CDC_NATIONAL or COUNTY_NATIONAL).
    """
    df = pd.read_csv(path, dtype={"locationid": str})

    counties = df[df["stateabbr"] != NATIONAL_ABBR].copy()
    counties["county_label"] = (
        counties["locationname"] + ", " + counties["stateabbr"]
    )
    counties = counties.sort_values(["statedesc", "locationname"])
    counties = counties.reset_index(drop=True)

    national = load_national(national_path)
    if national is None:
        national = area_averages(counties)
        national.name = COUNTY_NATIONAL
    return counties, national


def load_national(path=NATIONAL_PATH):
    """
    Read CDC's national estimate for each indicator and its 95% CI.

    Returns a Series named CDC_NATIONAL, or None if the file is missing or
    doesn't have a value for every indicator.
    """
    path = Path(path)
    if not path.exists():
        return None

    df = pd.read_csv(path, dtype={"locationid": str})
    us_rows = df[df["stateabbr"] == NATIONAL_ABBR]
    if us_rows.empty:
        return None

    columns = [c for col in INDICATORS for c in (col, f"{col}_low", f"{col}_high")]
    columns = [c for c in columns if c in us_rows.columns]
    national = us_rows.iloc[0][columns].astype(float)
    if national.reindex(list(INDICATORS)).isna().any():
        return None
    national.name = CDC_NATIONAL
    return national


# ----------------------------------------------------------------------------
# Population-weighted averages
# ----------------------------------------------------------------------------
def weighted_average(df, col):
    """Average of one indicator across counties, weighted by adult population."""
    valid = df[col].notna() & df[WEIGHT_COL].notna()
    weights = df.loc[valid, WEIGHT_COL]
    if weights.sum() == 0:
        return df[col].mean()
    return (df.loc[valid, col] * weights).sum() / weights.sum()


def area_averages(df):
    """Population-weighted average of every indicator for a group of counties."""
    return pd.Series({col: weighted_average(df, col) for col in INDICATORS})


# ----------------------------------------------------------------------------
# Summaries
# ----------------------------------------------------------------------------
def state_summary(counties, indicator):
    """
    One row per state for a single indicator.

    Columns: state, number of counties, adult population, population-weighted
    average, simple county average (every county counts the same), median,
    lowest and highest county value, and the state's rank
    (1 = highest weighted average).
    """
    summary = (
        counties.groupby(["statedesc", "stateabbr"])
        .agg(
            counties=(indicator, "count"),
            adults=(WEIGHT_COL, "sum"),
            county_average=(indicator, "mean"),
            median=(indicator, "median"),
            lowest=(indicator, "min"),
            highest=(indicator, "max"),
        )
        .reset_index()
        .rename(columns={"statedesc": "state", "stateabbr": "abbr"})
    )
    weighted = state_averages(counties)[indicator]
    summary.insert(4, "average", summary["abbr"].map(weighted))

    summary["rank"] = summary["average"].rank(ascending=False, method="min").astype(int)
    summary = summary.sort_values("average", ascending=False).reset_index(drop=True)
    return summary


def state_averages(counties):
    """Population-weighted average of every indicator, one row per state."""
    weighted_sums = counties[list(INDICATORS)].mul(counties[WEIGHT_COL], axis=0)
    weighted_sums["stateabbr"] = counties["stateabbr"]
    totals = weighted_sums.groupby("stateabbr").sum()
    adults = counties.groupby("stateabbr")[WEIGHT_COL].sum()
    return totals.div(adults, axis=0)


def compare_to_state_average(selected, counties):
    """
    Compare each selected county to its own state's population-weighted average.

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
    counties, population-weighted average, simple county average, median,
    lowest, highest, and the U.S. value for reference.
    """
    us_column = "U.S. (%)"
    if national is not None and national.name == CDC_NATIONAL:
        us_column = "U.S., CDC estimate (%)"

    averages = area_averages(counties)
    rows = []
    for col, label in INDICATORS.items():
        values = counties[col]
        rows.append(
            {
                "Indicator": label,
                "Counties": int(values.count()),
                "Average, weighted (%)": round(averages[col], 1),
                "County average (%)": round(values.mean(), 1),
                "Median county (%)": round(values.median(), 1),
                "Lowest (%)": round(values.min(), 1),
                "Highest (%)": round(values.max(), 1),
                us_column: (
                    round(national[col], 1) if national is not None else None
                ),
            }
        )
    return pd.DataFrame(rows)


def correlation(counties, x_col, y_col):
    """Pearson correlation between two indicators across the counties in view."""
    if len(counties) < 3:
        return None
    return counties[x_col].corr(counties[y_col])
