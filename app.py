"""
CDC PLACES County Health Dashboard

Compare diabetes, obesity and lack of health insurance across U.S. counties,
using the cleaned CDC PLACES county file in data/.

Run from the project folder:
    streamlit run app.py
"""

import requests
import streamlit as st

from src.charts import (
    county_map,
    distribution_chart,
    ranking_chart,
    scatter_chart,
    selected_counties_chart,
    state_bar_chart,
)
from src.dashboard_helpers import (
    CDC_NATIONAL,
    INDICATORS,
    SHORT_LABELS,
    area_averages,
    comparison_table,
    correlation,
    load_data,
    scope_summary,
    state_summary,
)

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
ALL_STATES = "All states"

# County outlines for the map (2020 county FIPS codes)
COUNTY_SHAPES_URL = (
    "https://raw.githubusercontent.com/plotly/datasets/master/"
    "geojson-counties-fips.json"
)

# Fewest counties needed before we report a correlation
MIN_COUNTIES_FOR_CORRELATION = 10

# Shown near the map and the state comparison so the gap doesn't look like a bug
MISSING_STATES_NOTE = (
    "Kentucky and Pennsylvania aren't shown because CDC didn't provide diabetes, "
    "obesity or health insurance estimates for them in the 2025 PLACES release."
)

st.set_page_config(page_title="CDC PLACES County Health Dashboard", layout="wide")


# ----------------------------------------------------------------------------
# Data loading (cached so it only runs once)
# ----------------------------------------------------------------------------
@st.cache_data
def get_data():
    return load_data()


@st.cache_data(show_spinner="Loading county map...")
def get_county_shapes():
    """Download the county outlines. Returns None if there's no internet."""
    try:
        response = requests.get(COUNTY_SHAPES_URL, timeout=20)
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return None


def percent_column(label):
    """Table column that shows a percentage with one decimal place."""
    return st.column_config.NumberColumn(label, format="%.1f")


counties, national = get_data()

# ----------------------------------------------------------------------------
# Sidebar filters
# ----------------------------------------------------------------------------
st.sidebar.header("Filters")

state_names = sorted(counties["statedesc"].unique())
state = st.sidebar.selectbox("State", [ALL_STATES] + state_names)

indicator = st.sidebar.selectbox(
    "Indicator",
    list(INDICATORS),
    format_func=INDICATORS.get,
    help="Used by the map, rankings, distribution and state summary charts.",
)
indicator_label = INDICATORS[indicator]

if state == ALL_STATES:
    in_view = counties
    scope_name = "all states"
    avg_label = "U.S."
else:
    in_view = counties[counties["statedesc"] == state]
    scope_name = state
    avg_label = f"{state} avg"

selected_labels = st.sidebar.multiselect(
    "Counties to compare",
    in_view["county_label"].tolist(),
    key=f"counties_{state}",
    help="Selected counties are highlighted on every chart and compared in the "
    "Selected counties tab.",
)
selected = in_view[in_view["county_label"].isin(selected_labels)]

st.sidebar.divider()
st.sidebar.caption(
    "Source: CDC PLACES: Local Data for Better Health, County Data, 2025 release "
    "(2023 estimates, age-adjusted). Values are model-based estimates, so treat "
    "small differences between counties with caution."
)

# U.S. benchmark: CDC's national estimate, or the weighted average of all
# counties if the national file is missing
us_is_cdc = national.name == CDC_NATIONAL
us_source = "CDC's national estimate" if us_is_cdc else "the average of all counties"

if state == ALL_STATES:
    # The U.S. headline numbers are the benchmark itself
    headline = national
    headline_name = "U.S. (CDC)" if us_is_cdc else "U.S. average"
else:
    headline = area_averages(in_view)
    headline_name = f"{state} average"

# ----------------------------------------------------------------------------
# Header and headline numbers
# ----------------------------------------------------------------------------
st.title("CDC PLACES County Health Dashboard")
county_word = "county" if len(in_view) == 1 else "counties"
st.write(
    f"Showing **{len(in_view):,} {county_word}** in **{scope_name}**. "
    "Percentages are the share of adults with each condition."
)

metric_columns = st.columns(len(INDICATORS))
for column, (col, label) in zip(metric_columns, INDICATORS.items()):
    value = headline[col]
    delta = None
    if state == ALL_STATES and us_is_cdc:
        help_text = (
            f"CDC's national estimate (95% CI {national[f'{col}_low']:.1f} "
            f"to {national[f'{col}_high']:.1f}%)."
        )
    elif state == ALL_STATES:
        help_text = (
            "Average of all the county estimates, weighted by each county's "
            "adult population."
        )
    else:
        us_value = national[col]
        delta = f"{value - us_value:+.1f} pts vs U.S. ({us_value:.1f}%)"
        help_text = (
            "Average of the county estimates, weighted by each county's adult "
            "population. It's close to, but not the same as, CDC's own state "
            f"rate. The U.S. comparison uses {us_source}."
        )
    column.metric(
        label=f"{label}: {headline_name}",
        value=f"{value:.1f}%",
        delta=delta,
        delta_color="inverse",  # higher is worse for all three indicators
        help=help_text,
        border=True,
    )

avg_value = headline[indicator]
national_value = national.get(indicator)
# In the all-states view the average line already is the U.S. line,
# so don't draw it twice
national_line = national_value if state != ALL_STATES else None
# Average lines drawn on the rankings and distribution charts
reference = (avg_value, avg_label, national_line)

(
    tab_map,
    tab_rank,
    tab_dist,
    tab_scatter,
    tab_selected,
    tab_states,
    tab_data,
) = st.tabs(
    [
        "Map",
        "County rankings",
        "Distribution",
        "Compare indicators",
        "Selected counties",
        "State summaries",
        "Data table",
    ]
)

# ----------------------------------------------------------------------------
# Map
# ----------------------------------------------------------------------------
with tab_map:
    st.subheader(f"{indicator_label} by county")
    shapes = get_county_shapes()

    if shapes is None:
        st.warning(
            "The county map needs an internet connection to load county outlines."
        )
    else:
        fig = county_map(
            in_view, selected, indicator, shapes, zoom_to_counties=state != ALL_STATES
        )
        st.plotly_chart(fig, theme=None)

        st.caption(
            "Darker means a higher percentage. Selected counties are outlined in "
            "orange. Connecticut and two Alaska areas (Chugach and Copper River) "
            "show blank: the data uses their newer boundaries, which the map "
            "outlines don't have yet."
        )

    if state == ALL_STATES:
        st.info(MISSING_STATES_NOTE)

# ----------------------------------------------------------------------------
# County rankings
# ----------------------------------------------------------------------------
with tab_rank:
    st.subheader(f"Counties ranked by {indicator_label.lower()}")

    left, right = st.columns([1, 2])
    order = left.radio("Show", ["Highest", "Lowest"], horizontal=True)
    max_n = min(50, len(in_view))
    if max_n > 5:
        top_n = right.slider("Number of counties", 5, max_n, min(15, max_n))
    else:
        top_n = max_n

    ranked = in_view.sort_values(indicator, ascending=(order == "Lowest"))
    ranked = ranked.head(top_n)
    fig = ranking_chart(ranked, selected_labels, indicator, reference)
    st.plotly_chart(fig, theme=None)
    st.caption("Black whiskers show each county's 95% confidence interval.")

# ----------------------------------------------------------------------------
# Distribution
# ----------------------------------------------------------------------------
with tab_dist:
    st.subheader(f"How {indicator_label.lower()} varies across counties")

    fig = distribution_chart(in_view, selected, indicator, reference)
    st.plotly_chart(fig, theme=None)

    if len(in_view) >= 4:
        q1, median, q3 = in_view[indicator].quantile([0.25, 0.5, 0.75])
        st.write(
            f"The median county is at **{median:.1f}%**, and the middle half of "
            f"counties fall between **{q1:.1f}%** and **{q3:.1f}%**."
        )

# ----------------------------------------------------------------------------
# Compare two indicators
# ----------------------------------------------------------------------------
with tab_scatter:
    st.subheader("Compare two indicators")

    left, right = st.columns(2)
    x_col = left.selectbox(
        "X axis", list(INDICATORS), index=1, format_func=INDICATORS.get
    )
    y_col = right.selectbox(
        "Y axis", list(INDICATORS), index=0, format_func=INDICATORS.get
    )

    fig = scatter_chart(in_view, selected, x_col, y_col)
    st.plotly_chart(fig, theme=None)

    r = correlation(in_view, x_col, y_col)
    if x_col == y_col:
        st.info("Pick two different indicators to compare.")
    elif len(in_view) < MIN_COUNTIES_FOR_CORRELATION:
        st.write("There are too few counties here for a meaningful correlation.")
    elif r is not None:
        size = abs(r)
        strength = "strong" if size >= 0.6 else "moderate" if size >= 0.3 else "weak"
        direction = "positive" if r > 0 else "negative"
        st.write(
            f"Correlation across these {len(in_view):,} counties: **r = {r:.2f}** "
            f"({strength} {direction}). This shows the two move together, not that "
            "one causes the other."
        )

# ----------------------------------------------------------------------------
# Selected counties
# ----------------------------------------------------------------------------
with tab_selected:
    st.subheader("Selected counties")

    if selected.empty:
        st.info("Pick one or more counties in the sidebar to compare them here.")
    else:
        table = comparison_table(selected, counties)

        fig = selected_counties_chart(selected, table, national)
        st.plotly_chart(fig, theme=None)
        st.caption(
            "Orange dots are the county estimates with their 95% confidence intervals. "
            "Gray diamonds are the average for that county's state. "
            f"The dotted line is the U.S. value, from {us_source}."
        )

        st.markdown("**Comparison table**")
        st.write(
            "A county is marked **Higher** or **Lower** only when its whole confidence "
            "interval is above or below its state's average."
        )
        st.dataframe(table, hide_index=True)

# ----------------------------------------------------------------------------
# State summaries
# ----------------------------------------------------------------------------
with tab_states:
    st.subheader(f"Summary for {scope_name}")
    st.dataframe(scope_summary(in_view, national), hide_index=True)
    if state == ALL_STATES and us_is_cdc:
        st.caption(
            "The U.S. column comes straight from CDC's national file, so it "
            "differs slightly from the weighted average of the counties shown here."
        )

    st.subheader(f"{indicator_label}: state comparison")
    st.info(MISSING_STATES_NOTE)
    states = state_summary(counties, indicator)

    if state != ALL_STATES:
        row = states[states["state"] == state].iloc[0]
        sentence = (
            f"{state}'s average is **{row['average']:.1f}%**, which ranks "
            f"**{row['rank']} of {len(states)}** (1 = highest)."
        )
        if row["counties"] > 1:
            sentence += (
                f" Its counties range from {row['lowest']:.1f}% "
                f"to {row['highest']:.1f}%."
            )
        st.write(sentence)

    fig = state_bar_chart(states, state, indicator, national_value)
    st.plotly_chart(fig, theme=None)

    st.dataframe(
        states,
        hide_index=True,
        column_config={
            "state": "State",
            "abbr": "Abbr",
            "counties": "Counties",
            "adults": st.column_config.NumberColumn(
                "Adults (18+)", format="localized"
            ),
            "average": percent_column("Average, weighted (%)"),
            "county_average": percent_column("County average (%)"),
            "median": percent_column("Median county (%)"),
            "lowest": percent_column("Lowest county (%)"),
            "highest": percent_column("Highest county (%)"),
            "rank": "Rank",
        },
    )
    st.caption(
        "State averages are county estimates weighted by adult population, so "
        "big counties count more. County average is the simple average, where "
        f"every county counts the same. The U.S. line is {us_source}."
    )

# ----------------------------------------------------------------------------
# Data table and download
# ----------------------------------------------------------------------------
with tab_data:
    st.subheader("County data")
    columns = [
        "locationid",
        "locationname",
        "statedesc",
        "totalpopulation",
        "totalpop18plus",
    ]
    for col in INDICATORS:
        columns += [col, f"{col}_low", f"{col}_high"]
    new_names = {
        "locationid": "FIPS",
        "locationname": "County",
        "statedesc": "State",
        "totalpopulation": "Population",
        "totalpop18plus": "Adults (18+)",
    }
    for col, label in SHORT_LABELS.items():
        new_names[col] = label
        new_names[f"{col}_low"] = f"{label} low CI"
        new_names[f"{col}_high"] = f"{label} high CI"
    table = in_view[columns].rename(columns=new_names)
    st.dataframe(table, hide_index=True)
    st.download_button(
        "Download this table (CSV)",
        table.to_csv(index=False),
        file_name=f"places_{state.lower().replace(' ', '_')}.csv",
        mime="text/csv",
    )
