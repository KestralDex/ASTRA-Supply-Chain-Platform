"""Tests for the shared ASTRA chart styling (dashboard/chart_theme.py)."""

import pandas as pd
import plotly.express as px
import plotly.io as pio

from dashboard import chart_theme as ct


def test_template_registered_without_changing_global_default():
    """The 'astra' template exists but must not leak into other pages."""
    assert ct.ASTRA_TEMPLATE in pio.templates
    assert pio.templates.default != ct.ASTRA_TEMPLATE


def test_period_labels_are_readable():
    periods = pd.to_datetime(["2017-01-01", "2017-04-01", "2017-12-01"])
    assert ct.period_labels(periods, "Quarter") == ["Q1 2017", "Q2 2017", "Q4 2017"]
    assert ct.period_labels(periods, "Year") == ["2017", "2017", "2017"]
    assert ct.period_labels(periods, "Month")[0] == "Jan 2017"


def test_style_bar_highlights_only_the_largest_bar_and_keeps_values():
    frame = pd.DataFrame({"Mode": ["A", "B", "C"], "Late Rate (%)": [40.0, 100.0, 55.5]})
    fig = px.bar(frame, x="Mode", y="Late Rate (%)")
    ct.style_bar(fig, kind="percent", highlight_max=True)

    assert list(fig.data[0].y) == [40.0, 100.0, 55.5]  # data untouched
    assert list(fig.data[0].marker.color) == [ct.BLUE, ct.RED, ct.BLUE]
    assert fig.layout.yaxis.range[0] == 0  # never truncated
    assert fig.layout.yaxis.range[1] > 100  # headroom for a 100% label
    assert fig.layout.yaxis.ticktext[-1] == "100%"


def test_style_line_starts_counts_at_zero_and_sets_tooltip():
    frame = pd.DataFrame(
        {"Period": pd.to_datetime(["2017-01-01", "2017-02-01"]), "Records": [10, 20]}
    )
    frame["Period Label"] = ct.period_labels(frame["Period"], "Month")
    fig = px.line(frame, x="Period", y="Records", custom_data=["Period Label"])
    ct.style_line(fig, granularity="Month", kind="count", metric_name="Records")

    assert fig.layout.yaxis.rangemode == "tozero"
    assert "customdata[0]" in fig.data[0].hovertemplate
    assert list(fig.data[0].y) == [10, 20]


def test_style_donut_shows_total_in_center():
    frame = pd.DataFrame({"Outcome": ["Late", "Not Late"], "Records": [60, 40]})
    fig = px.pie(frame, names="Outcome", values="Records")
    ct.style_donut(fig, total=100)

    assert "100" in fig.layout.annotations[0].text
    assert list(fig.data[0].values) == [60, 40]


def test_bklit_radial_gauge_structure():
    fig = ct.build_bklit_radial_gauge(value=25.5, max_val=30.0, display_value="$25.5 M")
    assert len(fig.data) >= 3  # Pie gauge + track bar + progress bar
    assert fig.data[0].type == "pie"
    assert fig.data[1].type == "bar"
    assert "$25.5 M" in fig.layout.annotations[0].text


def test_bklit_trajectory_map_structure():
    fig = ct.build_bklit_trajectory_map()
    assert len(fig.data) >= 2
    # At least one trace is curved scattergeo lines
    assert any(t.type == "scattergeo" and t.mode == "lines" for t in fig.data)
    assert any("PORT-US-LAX" in a.text for a in fig.layout.annotations)


def test_bklit_cascade_stream_structure():
    fig = ct.build_bklit_cascade_stream()
    assert len(fig.data) == 3
    # Has filled wave area
    assert fig.data[1].fill == "tonexty"
    assert "Tier 0: Origin" in fig.data[0].x


def test_bklit_interregional_trend_structure():
    fig = ct.build_bklit_interregional_trend()
    assert len(fig.data) == 4
    names = [t.name for t in fig.data]
    assert "Balanced (MILP)" in names
    assert "Max Velocity" in names
