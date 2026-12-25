"""Plotly figures. Each takes plain data and returns a figure; none of them read the database."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from oss_community_agent.ui.styles import ACCENT, BORDER, CANVAS, CHART, MUTED

_DAY_MS = 24 * 60 * 60 * 1000
_GAP = {"color": CANVAS, "width": 1}  # a sliver of canvas separates touching marks


def _layout(figure: go.Figure, height: int, counts: Sequence[float] = (), **options: Any) -> go.Figure:
    figure.update_layout(
        height=height,
        margin={"l": 0, "r": 8, "t": 8, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        barcornerradius=3,
        showlegend=False,
        font={"color": MUTED},
        **options,
    )
    figure.update_xaxes(showgrid=False, zeroline=False, linecolor=BORDER, automargin=True)
    figure.update_yaxes(gridcolor=BORDER, zeroline=False, automargin=True, rangemode="tozero")
    if len(counts) and max(counts) <= 5:
        figure.update_yaxes(dtick=1)  # whole questions only
    return figure


def _date_range(dates: pd.Series, days: int) -> list[pd.Timestamp]:
    last = dates.max()
    first = min(dates.min(), last - pd.Timedelta(days=days - 1))
    return [first - pd.Timedelta(hours=14), last + pd.Timedelta(hours=14)]


def daily_status(daily: pd.DataFrame, days: int = 30) -> go.Figure:
    """Questions per day, split by outcome. Needs date, total_requests, approved and rejected."""
    dates = pd.to_datetime(daily["date"])
    waiting = daily["total_requests"] - daily["approved"] - daily["rejected"]
    figure = go.Figure()
    for name, values, colour in (
        ("Approved", daily["approved"], CHART["approved"]),
        ("Rejected", daily["rejected"], CHART["rejected"]),
        ("Not decided", waiting, CHART["pending"]),
    ):
        figure.add_bar(
            x=dates,
            y=values,
            name=name,
            width=0.7 * _DAY_MS,
            marker={"color": colour, "line": _GAP},
            hovertemplate=f"%{{x|%d %b}}<br>{name}: %{{y}}<extra></extra>",
        )
    _layout(figure, 240, daily["total_requests"], barmode="stack")
    figure.update_layout(
        showlegend=True, legend={"orientation": "h", "traceorder": "normal", "y": 1.02, "yanchor": "bottom", "x": 0}
    )
    figure.update_xaxes(range=_date_range(dates, days), tickformat="%d %b", nticks=6)
    return figure


def approval_rate(daily: pd.DataFrame) -> go.Figure:
    """Share of each day's questions that were approved."""
    dates = pd.to_datetime(daily["date"])
    figure = go.Figure(
        go.Scatter(
            x=dates,
            y=daily["approved"] / daily["total_requests"] * 100,
            mode="lines+markers",
            line={"color": ACCENT, "width": 2},
            marker={"size": 8, "line": {"color": CANVAS, "width": 2}},
            hovertemplate="%{x|%d %b}<br>%{y:.0f}% approved<extra></extra>",
        )
    )
    _layout(figure, 240)
    figure.update_xaxes(range=_date_range(dates, 14), tickformat="%d %b", nticks=6)
    figure.update_yaxes(range=[-4, 104], ticksuffix="%", tickvals=[0, 50, 100])
    return figure


def confidence_histogram(scores: Sequence[float]) -> go.Figure:
    """How many drafts fall in each ten-point confidence range."""
    counts = [0] * 10
    for score in scores:
        counts[min(9, max(0, int(score * 10)))] += 1
    ranges = [f"{low * 10}\u2013{low * 10 + 10}%" for low in range(10)]
    figure = go.Figure(
        go.Bar(
            x=[low * 10 + 5 for low in range(10)],
            y=counts,
            width=9,
            marker_color=ACCENT,
            customdata=ranges,
            hovertemplate="%{customdata}<br>%{y} drafts<extra></extra>",
        )
    )
    _layout(figure, 240, counts)
    figure.update_xaxes(range=[0, 100], ticksuffix="%", tickvals=[0, 25, 50, 75, 100])
    return figure


def ranked_bars(counts: Mapping[str, int], colours: Mapping[str, str] | None = None) -> go.Figure:
    """Horizontal bars, largest first, each labelled with its count."""
    items = sorted(counts.items(), key=lambda item: item[1])
    figure = go.Figure(
        go.Bar(
            x=[count for _, count in items],
            y=[name for name, _ in items],
            orientation="h",
            width=0.55,
            marker_color=[(colours or {}).get(name, CHART["other"] if colours else ACCENT) for name, _ in items],
            text=[f"{count:,}" for _, count in items],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x}<extra></extra>",
        )
    )
    _layout(figure, 40 + 36 * max(1, len(items)))
    figure.update_layout(margin={"l": 0, "r": 32, "t": 8, "b": 0})
    figure.update_xaxes(visible=False)
    figure.update_yaxes(type="category", showgrid=False)
    return figure
