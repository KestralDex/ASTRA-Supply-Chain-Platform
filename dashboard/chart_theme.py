"""
Reusable chart styling for the ASTRA dashboard (Plotly).

WHY THIS FILE EXISTS
--------------------
Chart styling used to live inside individual pages, so every chart was styled
by hand and small inconsistencies crept in. This module centralizes the visual
language: one palette, one typography scale, one grid/axis style, one tooltip
style. Pages keep building their figures with Plotly Express exactly as before
(data and calculations are untouched) and then pass them through the helpers
below.

DESIGN RULES
------------
* Muted, harmonious colors. Semantic colors are used consistently:
  blue = neutral volume, teal = on-time / second metric, red = late / risk.
* Meaning never depends on color alone: bars carry direct value labels, the
  donut carries percent + name labels, lines carry markers, and every chart
  has a formatted tooltip.
* Light, low-contrast gridlines on the value axis only. No axis box.
* Value axes never truncate: bars and percentages always start at zero.

SCOPE
-----
The template is registered under its own name ("astra") and is applied per
figure. It does NOT change Plotly's global default, so other dashboard pages
(Scenario Lab, Governance) are unaffected.
"""

from __future__ import annotations

import math
from typing import Sequence

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


# -----------------------------------------------------------------------------
# Palette and typography
# -----------------------------------------------------------------------------

FONT_FAMILY = (
    "Inter, 'Segoe UI', ui-sans-serif, system-ui, -apple-system, "
    "BlinkMacSystemFont, sans-serif"
)

INK = "#0f172a"       # titles (deep slate)
TEXT = "#334155"      # axis titles, legend
MUTED = "#64748b"     # tick labels, subtitles
GRID = "#f1f5f9"      # subtle horizontal gridlines
AXIS_LINE = "#e2e8f0"  # crisp hairline baseline
SURFACE = "#ffffff"    # pure white card surface

BLUE = "#2563eb"       # primary / volume (cobalt blue)
BLUE_SOFT = "#94a3b8"  # de-emphasized slate
TEAL = "#059669"       # secondary metric / on-time (emerald)
RED = "#dc2626"        # late / risk emphasis (crisp rose-red)
AMBER = "#d97706"      # warning / intermediate (industrial amber)

# Ordered, colorblind-aware qualitative sequence (Industrial Intelligence variant).
COLORWAY = [BLUE, TEAL, AMBER, RED, "#6e7780", "#2d3135"]

PERCENT_TICKVALS = [0, 20, 40, 60, 80, 100]
PERCENT_TICKTEXT = [f"{v}%" for v in PERCENT_TICKVALS]

SEMANTIC_OUTCOME_COLORS = {"Not Late": TEAL, "Late": RED}

PLOTLY_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    # Lasso/box select and auto-scale are not useful on these charts.
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
    # Presentation-quality PNG export from the modebar camera button.
    "toImageButtonOptions": {"format": "png", "scale": 2},
}

ASTRA_TEMPLATE = "astra"


def _build_template() -> go.layout.Template:
    axis_common = dict(
        showgrid=True,
        gridcolor=GRID,
        gridwidth=1,
        zeroline=False,
        showline=False,
        ticks="",
        tickfont=dict(size=12, color=MUTED),
        title=dict(font=dict(size=12, color=TEXT), standoff=12),
        automargin=True,
    )
    return go.layout.Template(
        layout=go.Layout(
            font=dict(family=FONT_FAMILY, size=12, color=TEXT),
            paper_bgcolor=SURFACE,
            plot_bgcolor=SURFACE,
            colorway=COLORWAY,
            title=dict(
                x=0.0,
                xanchor="left",
                pad=dict(l=10),
                font=dict(size=16, color=INK),
                subtitle=dict(font=dict(size=12, color=MUTED)),
            ),
            xaxis=axis_common,
            yaxis=axis_common,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                title=dict(text=""),
                font=dict(size=12, color=TEXT),
                bgcolor="rgba(0,0,0,0)",
            ),
            hoverlabel=dict(
                bgcolor="#ffffff",
                bordercolor=AXIS_LINE,
                font=dict(family=FONT_FAMILY, size=12, color=INK),
                align="left",
            ),
            margin=dict(l=24, r=24, t=64, b=48),
            bargap=0.38,
        )
    )


pio.templates[ASTRA_TEMPLATE] = _build_template()


# -----------------------------------------------------------------------------
# Streamlit container styling (CSS only for the *surroundings* of the chart)
# -----------------------------------------------------------------------------


def apply_chart_container_css() -> None:
    """
    Give every Plotly chart on the current page a subtle card surface.

    Only the container is styled here, through Streamlit's stable
    ``data-testid`` hook. Everything inside the chart (text, axes, legend,
    tooltips) is configured natively through the Plotly template because CSS
    cannot reach inside the rendered chart.

    Call this only from pages that want the card treatment, so other pages
    keep their current look.
    """

    st.markdown(
        """
        <style>
        [data-testid="stPlotlyChart"] {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            margin: 0 !important;
            overflow: hidden;
            max-width: 100%;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# -----------------------------------------------------------------------------
# Generic figure styling
# -----------------------------------------------------------------------------


def style_figure(
    figure: go.Figure,
    *,
    subtitle: str | None = None,
    unified_hover: bool = False,
    height: int = 440,
    show_legend: bool = False,
) -> go.Figure:
    """
    Apply the shared ASTRA layout to a Plotly figure.

    ``unified_hover`` and ``height`` keep the signature of the previous
    page-local helper, so existing call sites keep working.
    """

    figure.update_layout(
        template=ASTRA_TEMPLATE,
        autosize=True,
        height=height,
        margin=dict(l=24, r=24, t=84 if subtitle else 60, b=48),
        showlegend=show_legend,
        legend_title_text="",
    )

    if subtitle:
        figure.update_layout(title=dict(subtitle=dict(text=subtitle)))

    if unified_hover:
        figure.update_layout(hovermode="x unified")

    return figure


# -----------------------------------------------------------------------------
# Bar charts
# -----------------------------------------------------------------------------


def style_bar(
    figure: go.Figure,
    *,
    height: int = 440,
    subtitle: str | None = None,
    orientation: str = "v",
    kind: str = "count",
    highlight_max: bool = False,
    category_title: str | None = None,
    value_title: str | None = None,
) -> go.Figure:
    """
    Style a bar chart.

    kind="count"   -> integer values, direct labels like 52,340
    kind="percent" -> 0-100 values, labels like 38.4 %, axis fixed 0-100
    highlight_max  -> the largest bar gets the risk accent (red); the others
                      use the neutral blue. Values are always labelled, so the
                      emphasis never relies on color alone.
    """

    horizontal = orientation == "h"
    figure = style_figure(figure, height=height, subtitle=subtitle)

    label_axis = "x" if horizontal else "y"
    if kind == "percent":
        text_template = f"%{{{label_axis}:.1f}}%"
        hover_value = f"%{{{label_axis}:.1f}}%"
        hover_name = "Late rate"
    else:
        text_template = f"%{{{label_axis}:,}}"
        hover_value = f"%{{{label_axis}:,}}"
        hover_name = "Records"

    category_axis = "y" if horizontal else "x"
    hover_template = (
        f"<b>%{{{category_axis}}}</b><br>{hover_name}: {hover_value}"
        "<extra></extra>"
    )

    for trace in figure.data:
        if trace.type != "bar":
            continue

        values = list(trace.x if horizontal else trace.y)
        colors: str | list[str] = BLUE
        if highlight_max and values:
            peak = max(range(len(values)), key=lambda i: values[i])
            colors = [RED if i == peak else BLUE for i in range(len(values))]

        trace.update(
            marker=dict(color=colors, line=dict(width=0)),
            texttemplate=text_template,
            textposition="outside",
            textfont=dict(size=12, color=TEXT),
            cliponaxis=False,
            hovertemplate=hover_template,
        )

    value_axis = dict(
        showgrid=True,
        gridcolor=GRID,
        zeroline=False,
        showline=False,
    )
    category_axis_style = dict(
        showgrid=False,
        showline=True,
        linecolor=AXIS_LINE,
        tickfont=dict(size=12, color=TEXT),
        ticks="outside",
        ticklen=8,
        tickcolor="rgba(0,0,0,0)",
    )

    if kind == "percent":
        value_axis.update(
            range=[0, 110],  # headroom so a 100 % label is never clipped
            tickvals=PERCENT_TICKVALS,
            ticktext=PERCENT_TICKTEXT,
        )
    else:
        value_axis.update(tickformat="~s" if not horizontal else ",")

    if horizontal:
        figure.update_xaxes(title=value_title, **value_axis)
        figure.update_yaxes(title=category_title, **category_axis_style)
    else:
        figure.update_yaxes(title=value_title, **value_axis)
        figure.update_xaxes(title=category_title, **category_axis_style)

    return figure


# -----------------------------------------------------------------------------
# Donut / pie
# -----------------------------------------------------------------------------


def style_donut(
    figure: go.Figure,
    *,
    total: int | float,
    center_caption: str = "records",
    height: int = 440,
    subtitle: str | None = None,
) -> go.Figure:
    """Style a donut chart and print the total in the hole."""

    figure = style_figure(figure, height=height, subtitle=subtitle)

    figure.update_traces(
        hole=0.62,
        sort=False,
        textinfo="percent+label",
        textposition="outside",
        textfont=dict(size=13, color=TEXT),
        marker=dict(line=dict(color=SURFACE, width=3)),
        hovertemplate=(
            "<b>%{label}</b><br>%{value:,} records<br>%{percent}"
            "<extra></extra>"
        ),
        showlegend=False,
    )

    figure.update_layout(
        margin=dict(l=40, r=40, t=96 if subtitle else 72, b=40),
        annotations=[
            dict(
                text=f"<b>{total:,.0f}</b><br><span style='font-size:12px;"
                f"color:{MUTED}'>{center_caption}</span>",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=22, color=INK),
            )
        ],
    )
    return figure


# -----------------------------------------------------------------------------
# Time series
# -----------------------------------------------------------------------------

_TICK_FORMATS = {"Month": "%b %Y", "Quarter": "%b %Y", "Year": "%Y"}


def period_labels(periods, granularity: str) -> list[str]:
    """Human-readable tooltip labels: 'Mar 2017', 'Q1 2017' or '2017'."""

    labels: list[str] = []
    for period in periods:
        if granularity == "Year":
            labels.append(f"{period.year}")
        elif granularity == "Quarter":
            labels.append(f"Q{(period.month - 1) // 3 + 1} {period.year}")
        else:
            labels.append(period.strftime("%b %Y"))
    return labels


def style_line(
    figure: go.Figure,
    *,
    granularity: str,
    kind: str = "count",
    color: str = BLUE,
    metric_name: str = "Value",
    height: int = 440,
    subtitle: str | None = None,
    value_title: str | None = None,
) -> go.Figure:
    """
    Style a time-series line chart.

    kind="count"    -> thousands-separated integers
    kind="currency" -> $ prefix, compact axis ($1M), exact $ in tooltip
    kind="percent"  -> 0-100 axis with % suffix

    The trace must carry a display label as customdata[0] (see
    ``period_labels``) so quarters read as "Q2 2017" in the tooltip.
    """

    figure = style_figure(figure, height=height, subtitle=subtitle)

    if kind == "currency":
        hover_value = "$%{y:,.0f}"
    elif kind == "percent":
        hover_value = "%{y:.1f}%"
    else:
        hover_value = "%{y:,.0f}"

    for trace in figure.data:
        if trace.type != "scatter":
            continue
        trace.update(
            mode="lines+markers",
            line=dict(color=color, width=2.5),
            marker=dict(
                size=7,
                color=color,
                line=dict(color=SURFACE, width=1.5),
            ),
            hovertemplate=(
                f"<b>%{{customdata[0]}}</b><br>{metric_name}: {hover_value}"
                "<extra></extra>"
            ),
        )

    # Thin the tick labels so a long monthly history never overlaps itself.
    x_values: Sequence = []
    for trace in figure.data:
        if trace.type == "scatter" and trace.x is not None:
            x_values = list(trace.x)
            break

    x_axis = dict(
        showgrid=False,
        showline=True,
        linecolor=AXIS_LINE,
        tickformat=_TICK_FORMATS.get(granularity, "%b %Y"),
        title=None,
    )
    if x_values:
        step = max(1, math.ceil(len(x_values) / 10))
        x_axis["tickvals"] = x_values[::step]
    figure.update_xaxes(**x_axis)

    y_axis = dict(
        showgrid=True,
        gridcolor=GRID,
        zeroline=False,
        showline=False,
        title=value_title,
    )
    if kind == "currency":
        y_axis.update(tickprefix="$", tickformat="~s", rangemode="tozero")
    elif kind == "percent":
        y_axis.update(
            range=[0, 105],
            tickvals=PERCENT_TICKVALS,
            ticktext=PERCENT_TICKTEXT,
        )
    else:
        y_axis.update(tickformat="~s", rangemode="tozero")
    figure.update_yaxes(**y_axis)

    figure.update_layout(hovermode="x")
    return figure


# -----------------------------------------------------------------------------
# Bklit UI Visualisation Engines (Image 2 Reference Style)
# -----------------------------------------------------------------------------

def build_bklit_radial_gauge(
    value: float = 25.5,
    max_val: float = 30.0,
    display_value: str = "$25.5 M",
    label: str = "VALUE AT RISK",
    arc_color: str = "#dc2626",
    height: int = 260,
) -> go.Figure:
    """
    Bklit UI Half-Donut Radial Arch Gauge (Reference Card 1 & Image 2).
    Renders an upright top-hemisphere arc gauge on the left and horizontal route bars on the right.
    """
    from plotly.subplots import make_subplots

    fig = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "domain"}, {"type": "xy"}]],
        column_widths=[0.42, 0.58],
        horizontal_spacing=0.10,
    )

    # 1. Half-donut arc gauge (180 degree sweep across the TOP: 9 o'clock to 3 o'clock)
    # Total top hemisphere = max_val (30.0)
    # Multi-tier resilience colorway: 0-10 Green (#10b981), 10-20 Amber (#f59e0b), 20-30 Coral (#f43f5e)
    pct_val = min(max(value, 0.0), max_val)
    s1 = min(pct_val, 10.0)
    s2 = max(0.0, min(pct_val - 10.0, 10.0))
    s3 = max(0.0, min(pct_val - 20.0, 10.0))
    rem = max(0.0, max_val - pct_val)

    fig.add_trace(
        go.Pie(
            values=[s1, s2, s3, rem, max_val],
            hole=0.78,
            rotation=-90,
            direction="clockwise",
            marker=dict(
                colors=["#10b981", "#f59e0b", "#f43f5e", "#f1f5f9", "rgba(0,0,0,0)"],
                line=dict(color="rgba(0,0,0,0)", width=0),
            ),
            textinfo="none",
            hoverinfo="none",
            showlegend=False,
            domain=dict(x=[0.0, 0.42], y=[0.08, 0.96]),
        ),
        row=1,
        col=1,
    )

    # Center value annotation inside the top arch
    fig.add_annotation(
        text=f"<b style='font-size:1.65rem; color:#0f172a; font-family:{FONT_FAMILY};'>{display_value}</b><br><span style='font-size:0.62rem; color:#64748b; font-weight:700; letter-spacing:0.08em; font-family:{FONT_FAMILY};'>{label}</span>",
        x=0.21,
        y=0.55,
        xref="paper",
        yref="paper",
        showarrow=False,
        align="center",
    )

    # 2. Horizontal route progress breakdown on the right (matching Image 2)
    routes = [
        {"name": "US-WEST", "val": "$12.4M", "pct": 49.0, "color": "#2563eb"},
        {"name": "EU-CENTRAL", "val": "$8.2M", "pct": 32.0, "color": "#10b981"},
        {"name": "ASIA PAC", "val": "$4.9M", "pct": 19.0, "color": "#f59e0b"},
    ]

    r_names = [f"● {r['name']}" for r in routes][::-1]
    r_pcts = [r["pct"] for r in routes][::-1]
    r_colors = [r["color"] for r in routes][::-1]
    r_vals = [r["val"] for r in routes][::-1]

    # Background grey track bars
    fig.add_trace(
        go.Bar(
            y=r_names,
            x=[100] * len(r_names),
            orientation="h",
            marker=dict(color="#f1f5f9", line=dict(width=0)),
            hoverinfo="none",
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    # Filled progress bars
    fig.add_trace(
        go.Bar(
            y=r_names,
            x=r_pcts,
            orientation="h",
            marker=dict(color=r_colors, line=dict(width=0)),
            text=[f"{v} ({p:.0f}%)" for v, p in zip(r_vals, r_pcts)],
            textposition="outside",
            textfont=dict(size=11, color="#334155", family="JetBrains Mono, monospace"),
            cliponaxis=False,
            hoverinfo="none",
            showlegend=False,
        ),
        row=1,
        col=2,
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        showticklabels=False,
        range=[0, 155],
        row=1,
        col=2,
    )
    fig.update_yaxes(
        showgrid=False,
        showline=False,
        ticks="",
        tickfont=dict(size=11, color="#0f172a", family=FONT_FAMILY, weight=600),
        row=1,
        col=2,
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        barmode="overlay",
        margin=dict(l=10, r=20, t=10, b=10),
        height=height,
        bargap=0.38,
    )
    return fig


def build_bklit_trajectory_map(
    twin=None,
    disruption_node: str = "PORT-US-LAX",
    height: int = 290,
) -> go.Figure:
    """
    Bklit UI Global Multi-Modal Network Map with curved trajectory arcs (Reference Card 2 & Image 3).
    """
    fig = go.Figure()

    if twin is None:
        try:
            from tests.fixtures.synthetic_network import create_demo_supply_chain
            twin = create_demo_supply_chain()
        except Exception:
            twin = None

    if twin is not None:
        all_lanes = twin.get_all_lanes()
        all_nodes = twin.get_all_nodes()

        # Generate curved trajectory bezier arcs for each lane
        for lane in all_lanes:
            orig = twin.get_node(lane.origin_node_id)
            dest = twin.get_node(lane.destination_node_id)
            if orig and dest:
                lon1, lat1 = orig.coordinates.lon, orig.coordinates.lat
                lon2, lat2 = dest.coordinates.lon, dest.coordinates.lat

                # Bezier curved arc interpolation
                n_pts = 16
                arc_lons = []
                arc_lats = []
                arc_height = min(15.0, max(5.0, abs(lon2 - lon1) * 0.12))

                for step in range(n_pts + 1):
                    t = step / n_pts
                    interp_lon = (1 - t) * lon1 + t * lon2
                    interp_lat = (1 - t) * lat1 + t * lat2 + arc_height * math.sin(math.pi * t)
                    arc_lons.append(interp_lon)
                    arc_lats.append(interp_lat)

                is_disrupted = (
                    orig.node_id == disruption_node
                    or dest.node_id == disruption_node
                    or not lane.is_active
                )
                line_color = "#dc2626" if is_disrupted else ("#d97706" if lane.congestion_factor > 1.2 else "#2563eb")
                line_width = 2.2 if is_disrupted else 1.4
                line_opacity = 0.85 if is_disrupted else 0.55

                fig.add_trace(
                    go.Scattergeo(
                        lon=arc_lons,
                        lat=arc_lats,
                        mode="lines",
                        line=dict(width=line_width, color=line_color),
                        opacity=line_opacity,
                        hoverinfo="text",
                        text=f"{lane.lane_id} ({lane.mode.value}) · {lane.transit_time_days:.1f}d · ${lane.cost_per_unit_usd:.2f}/u",
                        showlegend=False,
                    )
                )

        type_colors = {
            "SUPPLIER": "#2563eb",
            "PORT": "#d97706",
            "DISTRIBUTION_CENTER": "#059669",
            "CUSTOMER_MARKET": "#0f172a",
        }

        for ntype, color in type_colors.items():
            subset = [n for n in all_nodes if n.node_type.value == ntype]
            if subset:
                fig.add_trace(
                    go.Scattergeo(
                        lon=[n.coordinates.lon for n in subset],
                        lat=[n.coordinates.lat for n in subset],
                        mode="markers+text",
                        marker=dict(
                            size=9,
                            color=[
                                "#dc2626" if n.node_id == disruption_node else color
                                for n in subset
                            ],
                            line=dict(width=1.8, color="#ffffff"),
                        ),
                        text=[n.city for n in subset],
                        textposition="top center",
                        textfont=dict(size=9, color="#0f172a", family=FONT_FAMILY),
                        name=ntype.replace("_", " ").title(),
                        hovertext=[
                            f"<b>{n.name}</b> ({n.node_id})<br>{n.city}, {n.country}<br>Status: {n.operating_status}"
                            for n in subset
                        ],
                        hoverinfo="text",
                        showlegend=False,
                    )
                )

    # Floating dark badge annotation (matching Image 2 & 3 callout chips)
    fig.add_annotation(
        text="<span style='background:#0f172a; color:#ffffff; padding:5px 10px; border-radius:6px; font-size:10px; font-weight:600; font-family:JetBrains Mono, monospace;'>● PORT-US-LAX · DELAY: +4.0d · 3 SHP</span>",
        x=0.04,
        y=0.92,
        xref="paper",
        yref="paper",
        showarrow=False,
        align="left",
    )

    fig.update_layout(
        geo=dict(
            projection_type="natural earth",
            showland=True,
            landcolor="#f8fafc",
            showocean=True,
            oceancolor="#eef3f7",
            showcountries=True,
            countrycolor="#e2e8f0",
            showcoastlines=True,
            coastlinecolor="#cbd5e1",
            bgcolor="rgba(0,0,0,0)",
            lataxis_range=[-12, 65],
            lonaxis_range=[-135, 135],
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=0, b=0),
        height=height,
    )
    return fig


def build_bklit_cascade_stream(height: int = 240) -> go.Figure:
    """
    Bklit UI Cascading Disruption Fluid Flow Wave (Reference Card 3 & Image 2).
    Renders an organic, symmetrical streamgraph wave with vertical milestone markers (0%, 25%, 50%, 75%).
    """
    x_stages = [
        "Tier 0: Origin",
        "Tier 1: Port",
        "Tier 2: Regional DC",
        "Tier 3: Retail Market",
    ]
    # Smooth wave boundary points: narrow origin -> swelling bottleneck -> tapered market
    y_upper = [12.0, 28.5, 22.0, 8.5]
    y_lower = [-12.0, -28.5, -22.0, -8.5]

    fig = go.Figure()

    # Trace 0: Upper boundary line with warm coral glow
    fig.add_trace(
        go.Scatter(
            x=x_stages,
            y=y_upper,
            mode="lines",
            line=dict(color="rgba(239, 68, 68, 0.85)", width=2.5, shape="spline", smoothing=1.3),
            hoverinfo="none",
            showlegend=False,
        )
    )

    # Trace 1: Lower boundary line with warm amber-orange fill
    fig.add_trace(
        go.Scatter(
            x=x_stages,
            y=y_lower,
            mode="lines",
            fill="tonexty",
            fillcolor="rgba(245, 158, 11, 0.35)",
            line=dict(color="rgba(249, 115, 22, 0.85)", width=2.5, shape="spline", smoothing=1.3),
            hoverinfo="none",
            showlegend=False,
        )
    )

    # Trace 2: Centerline stream with multi-echelon severity markers
    fig.add_trace(
        go.Scatter(
            x=x_stages,
            y=[0.0, 0.0, 0.0, 0.0],
            mode="lines+markers+text",
            line=dict(color="#0f172a", width=1.5, dash="dot"),
            marker=dict(
                size=10,
                color=["#10b981", "#f43f5e", "#f59e0b", "#64748b"],
                line=dict(color="#ffffff", width=2),
            ),
            text=["0% Origin", "25% Bottleneck", "50% Buffer Deficit", "75% SLA Risk"],
            textposition="top center",
            textfont=dict(size=10, color="#0f172a", family="JetBrains Mono, monospace"),
            hoverinfo="text",
            showlegend=False,
        )
    )

    # Vertical milestone lines at the 4 echelons
    for x_val in x_stages:
        fig.add_shape(
            type="line",
            x0=x_val,
            x1=x_val,
            y0=-24,
            y1=24,
            line=dict(color="#e2e8f0", width=1.2, dash="dot"),
        )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        tickfont=dict(size=11, color="#334155", family=FONT_FAMILY, weight=600),
    )
    fig.update_yaxes(
        showgrid=False,
        zeroline=False,
        showticklabels=False,
        range=[-36, 36],
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=15, r=15, t=15, b=25),
        height=height,
    )
    return fig


def build_bklit_interregional_trend(height: int = 240) -> go.Figure:
    """
    Bklit UI Multi-Line S-Curve Trend & MILP Recovery (Reference Card 4 & Image 2).
    Renders smooth sigmoid recovery curves with vertical crosshair [ 72 hrs / Zero-Delay ] annotation.
    """
    import numpy as np

    # Time axis: 0 to 120 hours (5 days)
    hours = np.linspace(0, 120, 49)

    # Sigmoid recovery curves (S-curves matching Image 2)
    # Baseline shock (stays elevated at 100%)
    baseline = 100.0 / (1.0 + np.exp(-(hours - 40.0) / 14.0))

    # Balanced MILP recovery (crosses at 72 hours down to 0)
    balanced = 100.0 / (1.0 + np.exp((hours - 60.0) / 10.0))

    # Max velocity / Air express (rapid recovery by 36 hours)
    velocity = 100.0 / (1.0 + np.exp((hours - 32.0) / 7.0))

    # Min cost / Rail detour (gradual smooth recovery by 96 hours)
    min_cost = 100.0 / (1.0 + np.exp((hours - 84.0) / 12.0))

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=hours,
            y=baseline,
            mode="lines",
            name="Disruption Wave",
            line=dict(color="#f43f5e", width=2.5),
            hovertemplate="Disruption: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=balanced,
            mode="lines",
            name="Balanced (MILP)",
            line=dict(color="#f59e0b", width=3),
            hovertemplate="Balanced: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=velocity,
            mode="lines",
            name="Max Velocity",
            line=dict(color="#10b981", width=2.5),
            hovertemplate="Max Velocity: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hours,
            y=min_cost,
            mode="lines",
            name="Min Cost",
            line=dict(color="#94a3b8", width=2, dash="dash"),
            hovertemplate="Min Cost: %{y:.1f}%<extra></extra>",
        )
    )

    # Vertical crosshair milestone at 72 hrs (matching Image 2)
    fig.add_shape(
        type="line",
        x0=72,
        x1=72,
        y0=0,
        y1=100,
        line=dict(color="#0f172a", width=1.8, dash="dot"),
    )

    # Black pill callout badge [ 72 hrs / Zero-Delay ]
    fig.add_annotation(
        text="<span style='background:#0f172a; color:#ffffff; padding:4px 8px; border-radius:12px; font-size:10px; font-weight:700; font-family:JetBrains Mono, monospace;'>72 hrs · Zero-Delay</span>",
        x=72,
        y=46,
        showarrow=True,
        arrowhead=2,
        arrowsize=1,
        arrowcolor="#0f172a",
        ax=42,
        ay=-28,
    )

    fig.update_xaxes(
        showgrid=True,
        gridcolor="#f1f5f9",
        linecolor="#e2e8f0",
        tickvals=[0, 24, 48, 72, 96, 120],
        ticktext=["0h", "24h", "48h", "72h", "96h", "120h"],
        tickfont=dict(size=10, color="#64748b", family="JetBrains Mono, monospace"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#f1f5f9",
        zeroline=False,
        tickvals=[0, 25, 50, 75, 100],
        ticktext=["0%", "25%", "50%", "75%", "100%"],
        tickfont=dict(size=10, color="#64748b", family="JetBrains Mono, monospace"),
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=20, b=25),
        height=height,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            xanchor="right",
            x=1.0,
            font=dict(size=10, color="#334155"),
        ),
    )
    return fig

