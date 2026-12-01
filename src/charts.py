"""
Chart functions for the CDC PLACES dashboard.

Each function takes the data it needs and returns a Plotly figure, so app.py
only has to handle the page layout, filters and text.
"""

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.dashboard_helpers import INDICATORS, SHORT_LABELS

# ----------------------------------------------------------------------------
# Colors
# ----------------------------------------------------------------------------
COUNTY_COLOR = "#257de0"         # every county
SELECTED_COLOR = "#f47230"       # counties picked in the sidebar
STATE_LINE_COLOR = "#666666"     # state average line
NATIONAL_LINE_COLOR = "#191919"  # U.S. average line
TREND_LINE_COLOR = "#9c9c9c"
WHISKER_COLOR = "#666666"        # confidence interval whiskers
MAP_COLORS = [
    "#cce3fd",
    "#9dc8f7",
    "#6aabf1",
    "#338ced",
    "#2370cd",
    "#1757ac",
    "#0e3d7e",
]

# Two counties were renamed and got new FIPS codes after the map outlines were
# made, so point them at their old codes when drawing the map.
MAP_FIPS_FIXES = {
    "02158": "02270",  # Kusilvak Census Area, AK (was Wade Hampton)
    "46102": "46113",  # Oglala Lakota County, SD (was Shannon)
}


# ----------------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------------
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
    Draw a dashed line at the area average and a dotted line at the U.S.
    average. Pass national_value=None to skip the U.S. line. Extra arguments
    (like row=2, col=1) pick the subplot.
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


def _ci_whiskers(rows, col, color, thickness):
    """Error bar settings that draw each county's 95% confidence interval."""
    return dict(
        type="data",
        array=rows[f"{col}_high"] - rows[col],
        arrayminus=rows[col] - rows[f"{col}_low"],
        color=color,
        thickness=thickness,
    )


def _pair_hover(x_col, y_col, name_ref):
    """Hover text that shows a county name and its values on two indicators."""
    return (
        f"<b>{name_ref}</b><br>"
        f"{SHORT_LABELS[x_col]}: " + "%{x:.1f}<br>"
        f"{SHORT_LABELS[y_col]}: " + "%{y:.1f}<extra></extra>"
    )


# ----------------------------------------------------------------------------
# Charts
# ----------------------------------------------------------------------------
def county_map(in_view, selected, indicator, shapes, zoom_to_counties=False):
    """
    Choropleth of one indicator by county, with the selected counties
    outlined in orange. shapes is the county GeoJSON.
    """
    hover = (
        "<b>%{customdata[0]}</b><br>"
        f"{INDICATORS[indicator]}: "
        "%{z:.1f}%<br>95% CI: %{customdata[1]:.1f} to %{customdata[2]:.1f}"
        "<extra></extra>"
    )
    fig = go.Figure(
        go.Choropleth(
            geojson=shapes,
            locations=in_view["locationid"].replace(MAP_FIPS_FIXES),
            z=in_view[indicator],
            colorscale=MAP_COLORS,
            colorbar_title=SHORT_LABELS[indicator],
            marker_line_color="white",
            marker_line_width=0.3,
            customdata=in_view[
                ["county_label", f"{indicator}_low", f"{indicator}_high"]
            ],
            hovertemplate=hover,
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
    if zoom_to_counties:
        fig.update_geos(fitbounds="locations")
    style_figure(fig, height=550)
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
    return fig


def ranking_chart(ranked, selected_labels, indicator, reference):
    """
    Horizontal bars for the ranked counties, first county at the top, with
    95% CI whiskers. reference is (avg_value, avg_label, national_value) for
    the average lines.
    """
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
                error_x=_ci_whiskers(rows, indicator, WHISKER_COLOR, thickness=1),
                customdata=rows[[f"{indicator}_low", f"{indicator}_high"]],
                hovertemplate="<b>%{y}</b><br>%{x:.1f}% "
                "(95% CI %{customdata[0]:.1f} to %{customdata[1]:.1f})<extra></extra>",
            )
        )

    fig.update_yaxes(
        categoryorder="array", categoryarray=ranked["county_label"].tolist()
    )
    fig.update_xaxes(title=SHORT_LABELS[indicator], rangemode="tozero")
    add_reference_lines(fig, *reference)
    style_figure(fig, height=max(350, 26 * len(ranked) + 120))
    fig.update_layout(showlegend=bool(is_selected.any()))
    return fig


def distribution_chart(in_view, selected, indicator, reference):
    """
    Box plot over a histogram of one indicator, with selected counties
    marked as triangles. reference is (avg_value, avg_label, national_value).
    """
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.2, 0.8],
        vertical_spacing=0.03,
    )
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
                marker=dict(
                    color=SELECTED_COLOR,
                    size=11,
                    symbol="triangle-up",
                    line=dict(color="white", width=2),
                ),
                name="Selected counties",
                customdata=selected["county_label"],
                hovertemplate="<b>%{customdata}</b><br>%{x:.1f}%<extra></extra>",
            ),
            row=2,
            col=1,
        )

    add_reference_lines(fig, *reference, row=2, col=1)
    fig.update_xaxes(title=SHORT_LABELS[indicator], row=2, col=1)
    fig.update_yaxes(title="Number of counties", row=2, col=1)
    fig.update_yaxes(showticklabels=False, row=1, col=1)
    style_figure(fig, height=480)
    fig.update_layout(showlegend=not selected.empty)
    return fig


def scatter_chart(in_view, selected, x_col, y_col):
    """
    Scatter plot of two indicators across counties, with a straight trend
    line and the selected counties labeled.
    """
    others = in_view[~in_view["county_label"].isin(selected["county_label"])]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=others[x_col],
            y=others[y_col],
            mode="markers",
            name="Counties",
            marker=dict(
                color=COUNTY_COLOR,
                size=8,
                opacity=0.55,
                line=dict(color="white", width=1),
            ),
            customdata=others["county_label"],
            hovertemplate=_pair_hover(x_col, y_col, "%{customdata}"),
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
                marker=dict(
                    color=SELECTED_COLOR, size=12, line=dict(color="white", width=2)
                ),
                hovertemplate=_pair_hover(x_col, y_col, "%{text}"),
            )
        )

    fig.update_xaxes(title=SHORT_LABELS[x_col])
    fig.update_yaxes(title=SHORT_LABELS[y_col])
    style_figure(fig, height=520)
    return fig


def selected_counties_chart(selected, table, national_values):
    """
    One panel per indicator: each selected county's estimate with its 95% CI,
    the average for that county's state, and a dotted U.S. line.
    table is the output of comparison_table() for the same counties.
    """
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
                error_x=_ci_whiskers(selected, col, SELECTED_COLOR, thickness=2),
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
                marker=dict(
                    color=STATE_LINE_COLOR, size=10, symbol="diamond-open", line_width=2
                ),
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
    return fig


def state_bar_chart(states, current_state, indicator, national_value):
    """
    Bars of each state's average, highest first, with the current state in
    orange and a dotted U.S. line. states is the output of state_summary().
    """
    is_current = states["state"] == current_state
    fig = go.Figure()
    for name, rows, color in [
        ("States", states[~is_current], COUNTY_COLOR),
        (current_state, states[is_current], SELECTED_COLOR),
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
                "Median county: %{customdata[2]:.1f}%<br>"
                "Counties: %{customdata[1]}<extra></extra>",
            )
        )
    fig.update_xaxes(
        categoryorder="array", categoryarray=states["abbr"].tolist(), tickangle=0
    )
    fig.update_yaxes(
        title=f"State average, {SHORT_LABELS[indicator]}", rangemode="tozero"
    )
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
    return fig
