"""
CDC PLACES County Health Dashboard

Compare diabetes, obesity and lack of health insurance across U.S. counties,
using the cleaned CDC PLACES county file in data/.

Run from the project folder:
    streamlit run app.py
"""

import numpy as np
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

from src.dashboard_helpers import (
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
    "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json"
)

# Chart colors
COUNTY_COLOR = "#257de0"      # every county
SELECTED_COLOR = "#f47230"    # counties picked in the sidebar
STATE_LINE_COLOR = "#666666"  # state average line
NATIONAL_LINE_COLOR = "#191919"  # U.S. average line
TREND_LINE_COLOR = "#9c9c9c"
MAP_COLORS = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

# Two counties were renamed and got new FIPS codes after the map outlines were
# made, so point them at their old codes when drawing the map.
MAP_FIPS_FIXES = {
    "02158": "02270",  # Kusilvak Census Area, AK (was Wade Hampton)
    "46102": "46113",  # Oglala Lakota County, SD (was Shannon)
}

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


def style_figure(fig, height=450):
    """Shared look for every chart."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(bgcolor="white"),
    )
    return fig


def add_reference_lines(fig, avg_value, avg_label, national_value, **position):
    """
    Draw a dashed line at the state average and a dotted line at the U.S.
    average. Extra arguments (like row=2, col=1) pick the subplot.
    """
    fig.add_vline(
        x=avg_value,
        line_dash="dash",
        line_color=STATE_LINE_COLOR,
        line_width=2,
        annotation_text=f"{avg_label}: {avg_value:.1f}%",
        annotation_position="top right",
        annotation_font_color=STATE_LINE_COLOR,
        **position,
    )
    if national_value is not None:
        fig.add_vline(
            x=national_value,
            line_dash="dot",
            line_color=NATIONAL_LINE_COLOR,
            line_width=2,
            annotation_text=f"U.S.: {national_value:.1f}%",
            annotation_position="bottom right",
            annotation_font_color=NATIONAL_LINE_COLOR,
            **position,
        )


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
axis_label = SHORT_LABELS[indicator]

if state == ALL_STATES:
    in_view = counties
    area_name = "U.S."
    avg_label = "U.S. avg"
else:
    in_view = counties[counties["statedesc"] == state]
    area_name = state
    avg_label = f"{state} avg"

selected_labels = st.sidebar.multiselect(
    "Counties to compare",
    in_view["county_label"].tolist(),
    key=f"counties_{state}",
    help="Selected counties are highlighted on every chart and compared in the Selected counties tab.",
)
selected = in_view[in_view["county_label"].isin(selected_labels)]

st.sidebar.divider()
st.sidebar.caption(
    "Source: CDC PLACES: Local Data for Better Health, County Data, 2025 release "
    "(2023 estimates, age-adjusted). Values are model-based estimates, so treat "
    "small differences between counties with caution."
)

national_values = national if national is not None else {}
in_view_averages = area_averages(in_view)

# ----------------------------------------------------------------------------
# Header and headline numbers
# ----------------------------------------------------------------------------
st.title("CDC PLACES County Health Dashboard")
st.write(
    f"Showing **{len(in_view):,} {'county' if len(in_view) == 1 else 'counties'}** in **{area_name if state != ALL_STATES else 'all states'}**. "
    "Percentages are the share of adults with each condition."
)

metric_columns = st.columns(len(INDICATORS))
for column, (col, label) in zip(metric_columns, INDICATORS.items()):
    average = in_view_averages[col]
    delta = None
    if state != ALL_STATES and col in national_values:
        delta = f"{average - national_values[col]:+.1f} pts vs U.S. ({national_values[col]:.1f}%)"
    column.metric(
        label=f"{label}: {area_name} average",
        value=f"{average:.1f}%",
        delta=delta,
        delta_color="inverse",  # higher is worse for all three indicators
        help="Average of the county estimates, weighted by each county's adult "
        "population. It's close to, but not the same as, CDC's own state or national rate.",
        border=True,
    )

avg_value = in_view_averages[indicator]
national_value = national_values[indicator] if indicator in national_values else None
# In the all-states view the average line already is the U.S. line, so don't draw it twice
national_line = national_value if state != ALL_STATES else None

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
        st.warning("The county map needs an internet connection to load county outlines.")
    else:
        fig = go.Figure(
            go.Choropleth(
                geojson=shapes,
                locations=in_view["locationid"].replace(MAP_FIPS_FIXES),
                z=in_view[indicator],
                colorscale=MAP_COLORS,
                colorbar_title=axis_label,
                marker_line_color="white",
                marker_line_width=0.3,
                customdata=in_view[["county_label", f"{indicator}_low", f"{indicator}_high"]],
                hovertemplate="<b>%{customdata[0]}</b><br>"
                + f"{indicator_label}: "
                + "%{z:.1f}%<br>95% CI: %{customdata[1]:.1f} to %{customdata[2]:.1f}<extra></extra>",
            )
        )

        # Outline the selected counties
        if not selected.empty:
            fig.add_trace(
                go.Choropleth(
                    geojson=shapes,
                    locations=selected["locationid"].replace(MAP_FIPS_FIXES),
                    z=[1] * len(selected),
                    colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                    showscale=False,
                    marker_line_color=SELECTED_COLOR,
                    marker_line_width=2.5,
                    hoverinfo="skip",
                    name="Selected counties",
                )
            )

        fig.update_geos(scope="usa", visible=False)
        if state != ALL_STATES:
            fig.update_geos(fitbounds="locations")
        style_figure(fig, height=550)
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, theme=None)

        st.caption(
            "Darker means a higher percentage. Selected counties are outlined in orange. "
            "Connecticut and two Alaska areas (Chugach and Copper River) show blank: the "
            "data uses their newer boundaries, which the map outlines don't have yet."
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

    ranked = in_view.sort_values(indicator, ascending=(order == "Lowest")).head(top_n)
    # Reverse so the first county is drawn at the top of the chart
    ranked = ranked.iloc[::-1]
    is_selected = ranked["county_label"].isin(selected_labels)

    fig = go.Figure()
    for name, rows, color in [
        ("Counties", ranked[~is_selected], COUNTY_COLOR),
        ("Selected counties", ranked[is_selected], SELECTED_COLOR),
    ]:
        if rows.empty:
            continue
        fig.add_trace(
            go.Bar(
                name=name,
                y=rows["county_label"],
                x=rows[indicator],
                orientation="h",
                marker_color=color,
                marker_cornerradius=4,
                error_x=dict(
                    type="data",
                    array=rows[f"{indicator}_high"] - rows[indicator],
                    arrayminus=rows[indicator] - rows[f"{indicator}_low"],
                    color="#666666",
                    thickness=1,
                ),
                customdata=rows[[f"{indicator}_low", f"{indicator}_high"]],
                hovertemplate="<b>%{y}</b><br>%{x:.1f}% (95% CI %{customdata[0]:.1f} to "
                "%{customdata[1]:.1f})<extra></extra>",
            )
        )

    fig.update_yaxes(categoryorder="array", categoryarray=ranked["county_label"].tolist())
    fig.update_xaxes(title=axis_label, rangemode="tozero")
    add_reference_lines(fig, avg_value, avg_label, national_line)
    style_figure(fig, height=max(350, 26 * top_n + 120))
    fig.update_layout(showlegend=bool(is_selected.any()))
    st.plotly_chart(fig, theme=None)
    st.caption("Black whiskers show each county's 95% confidence interval.")

# ----------------------------------------------------------------------------
# Distribution
# ----------------------------------------------------------------------------
with tab_dist:
    st.subheader(f"How {indicator_label.lower()} varies across counties")

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.2, 0.8], vertical_spacing=0.03)
    fig.add_trace(
        go.Box(
            x=in_view[indicator],
            name="",
            marker_color=COUNTY_COLOR,
            boxpoints=False,
            hoverinfo="x",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Histogram(
            x=in_view[indicator],
            nbinsx=30,
            marker_color=COUNTY_COLOR,
            marker_line_color="white",
            marker_line_width=1,
            name="Counties",
            hovertemplate="%{x}%<br>%{y} counties<extra></extra>",
        ),
        row=2,
        col=1,
    )
    if not selected.empty:
        fig.add_trace(
            go.Scatter(
                x=selected[indicator],
                y=[0] * len(selected),
                mode="markers",
                marker=dict(color=SELECTED_COLOR, size=11, symbol="triangle-up",
                            line=dict(color="white", width=2)),
                name="Selected counties",
                customdata=selected["county_label"],
                hovertemplate="<b>%{customdata}</b><br>%{x:.1f}%<extra></extra>",
            ),
            row=2,
            col=1,
        )

    add_reference_lines(fig, avg_value, avg_label, national_line, row=2, col=1)
    fig.update_xaxes(title=axis_label, row=2, col=1)
    fig.update_yaxes(title="Number of counties", row=2, col=1)
    fig.update_yaxes(showticklabels=False, row=1, col=1)
    style_figure(fig, height=480)
    fig.update_layout(showlegend=not selected.empty)
    st.plotly_chart(fig, theme=None)

    if len(in_view) >= 4:
        q1, median, q3 = in_view[indicator].quantile([0.25, 0.5, 0.75])
        st.write(
            f"The median county is at **{median:.1f}%**, and the middle half of counties fall "
            f"between **{q1:.1f}%** and **{q3:.1f}%**."
        )

# ----------------------------------------------------------------------------
# Compare two indicators
# ----------------------------------------------------------------------------
with tab_scatter:
    st.subheader("Compare two indicators")

    left, right = st.columns(2)
    x_col = left.selectbox("X axis", list(INDICATORS), index=1, format_func=INDICATORS.get)
    y_col = right.selectbox("Y axis", list(INDICATORS), index=0, format_func=INDICATORS.get)

    others = in_view[~in_view["county_label"].isin(selected_labels)]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=others[x_col],
            y=others[y_col],
            mode="markers",
            name="Counties",
            marker=dict(color=COUNTY_COLOR, size=8, opacity=0.55, line=dict(color="white", width=1)),
            customdata=others["county_label"],
            hovertemplate="<b>%{customdata}</b><br>"
            + f"{SHORT_LABELS[x_col]}: "
            + "%{x:.1f}<br>"
            + f"{SHORT_LABELS[y_col]}: "
            + "%{y:.1f}<extra></extra>",
        )
    )

    # Straight line of best fit
    if len(in_view) >= 3 and x_col != y_col:
        slope, intercept = np.polyfit(in_view[x_col], in_view[y_col], 1)
        x_line = np.array([in_view[x_col].min(), in_view[x_col].max()])
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=slope * x_line + intercept,
                mode="lines",
                name="Trend line",
                line=dict(color=TREND_LINE_COLOR, width=2, dash="dash"),
                hoverinfo="skip",
            )
        )

    if not selected.empty:
        fig.add_trace(
            go.Scatter(
                x=selected[x_col],
                y=selected[y_col],
                mode="markers+text",
                name="Selected counties",
                text=selected["county_label"],
                textposition="top center",
                marker=dict(color=SELECTED_COLOR, size=12, line=dict(color="white", width=2)),
                hovertemplate="<b>%{text}</b><br>"
                + f"{SHORT_LABELS[x_col]}: "
                + "%{x:.1f}<br>"
                + f"{SHORT_LABELS[y_col]}: "
                + "%{y:.1f}<extra></extra>",
            )
        )

    fig.update_xaxes(title=SHORT_LABELS[x_col])
    fig.update_yaxes(title=SHORT_LABELS[y_col])
    style_figure(fig, height=520)
    st.plotly_chart(fig, theme=None)

    r = correlation(in_view, x_col, y_col)
    if x_col == y_col:
        st.info("Pick two different indicators to compare.")
    elif len(in_view) < MIN_COUNTIES_FOR_CORRELATION:
        st.write("There are too few counties here for a meaningful correlation.")
    elif r is not None:
        strength = "strong" if abs(r) >= 0.6 else "moderate" if abs(r) >= 0.3 else "weak"
        direction = "positive" if r > 0 else "negative"
        st.write(
            f"Correlation across these {len(in_view):,} counties: **r = {r:.2f}** "
            f"({strength} {direction}). This shows the two move together, not that one causes the other."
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

        # One panel per indicator: county estimate with its 95% CI,
        # plus the state average for that county's state
        fig = make_subplots(
            rows=1,
            cols=len(INDICATORS),
            shared_yaxes=True,
            subplot_titles=list(SHORT_LABELS.values()),
            horizontal_spacing=0.04,
        )
        for i, col in enumerate(INDICATORS, start=1):
            state_avg_col = f"{SHORT_LABELS[col]} state avg"
            fig.add_trace(
                go.Scatter(
                    x=selected[col],
                    y=selected["county_label"],
                    mode="markers",
                    name="County estimate (95% CI)",
                    legendgroup="county",
                    showlegend=(i == 1),
                    marker=dict(color=SELECTED_COLOR, size=11),
                    error_x=dict(
                        type="data",
                        array=selected[f"{col}_high"] - selected[col],
                        arrayminus=selected[col] - selected[f"{col}_low"],
                        color=SELECTED_COLOR,
                        thickness=2,
                    ),
                    hovertemplate="<b>%{y}</b><br>%{x:.1f}%<extra></extra>",
                ),
                row=1,
                col=i,
            )
            fig.add_trace(
                go.Scatter(
                    x=table[state_avg_col],
                    y=table["County"],
                    mode="markers",
                    name="State average",
                    legendgroup="state",
                    showlegend=(i == 1),
                    marker=dict(color=STATE_LINE_COLOR, size=10, symbol="diamond-open", line_width=2),
                    hovertemplate="State average: %{x:.1f}%<extra></extra>",
                ),
                row=1,
                col=i,
            )
            if col in national_values:
                fig.add_vline(
                    x=national_values[col],
                    line_dash="dot",
                    line_color=NATIONAL_LINE_COLOR,
                    row=1,
                    col=i,
                )

        fig.update_xaxes(ticksuffix="%")
        style_figure(fig, height=max(300, 45 * len(selected) + 160))
        fig.update_layout(margin=dict(t=70))
        st.plotly_chart(fig, theme=None)
        st.caption(
            "Orange dots are the county estimates with their 95% confidence intervals. "
            "Gray diamonds are the average for that county's state. "
            "The dotted line is the U.S. average."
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
    st.subheader(f"Summary for {area_name if state != ALL_STATES else 'all states'}")
    st.dataframe(scope_summary(in_view, national), hide_index=True)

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
            sentence += f" Its counties range from {row['lowest']:.1f}% to {row['highest']:.1f}%."
        st.write(sentence)

    is_current = states["state"] == state
    fig = go.Figure()
    for name, rows, color in [
        ("States", states[~is_current], COUNTY_COLOR),
        (state, states[is_current], SELECTED_COLOR),
    ]:
        if rows.empty:
            continue
        fig.add_trace(
            go.Bar(
                name=name,
                x=rows["abbr"],
                y=rows["average"],
                marker_color=color,
                marker_cornerradius=4,
                customdata=rows[["state", "counties", "median"]],
                hovertemplate="<b>%{customdata[0]}</b><br>Average: %{y:.1f}%<br>"
                "Median county: %{customdata[2]:.1f}%<br>Counties: %{customdata[1]}<extra></extra>",
            )
        )
    fig.update_xaxes(categoryorder="array", categoryarray=states["abbr"].tolist(), tickangle=0)
    fig.update_yaxes(title=f"State average, {axis_label}", rangemode="tozero")
    if national_value is not None:
        fig.add_hline(
            y=national_value,
            line_dash="dot",
            line_color=NATIONAL_LINE_COLOR,
            annotation_text=f"U.S.: {national_value:.1f}%",
            annotation_position="top right",
        )
    style_figure(fig, height=420)
    fig.update_layout(showlegend=bool(is_current.any()), bargap=0.15)
    st.plotly_chart(fig, theme=None)

    st.dataframe(
        states,
        hide_index=True,
        column_config={
            "state": "State",
            "abbr": "Abbr",
            "counties": "Counties",
            "adults": st.column_config.NumberColumn("Adults (18+)", format="localized"),
            "average": st.column_config.NumberColumn("Average, weighted (%)", format="%.1f"),
            "county_average": st.column_config.NumberColumn("County average (%)", format="%.1f"),
            "median": st.column_config.NumberColumn("Median county (%)", format="%.1f"),
            "lowest": st.column_config.NumberColumn("Lowest county (%)", format="%.1f"),
            "highest": st.column_config.NumberColumn("Highest county (%)", format="%.1f"),
            "rank": "Rank",
        },
    )
    st.caption(
        "State and U.S. averages are county estimates weighted by adult population, so big "
        "counties count more. County average is the simple average, where every county "
        "counts the same."
    )

# ----------------------------------------------------------------------------
# Data table and download
# ----------------------------------------------------------------------------
with tab_data:
    st.subheader("County data")
    columns = ["locationid", "locationname", "statedesc", "totalpopulation", "totalpop18plus"] + [
        c for col in INDICATORS for c in (col, f"{col}_low", f"{col}_high")
    ]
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
