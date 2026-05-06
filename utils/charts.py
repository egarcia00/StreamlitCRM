"""
Reusable Plotly chart builders.

All chart functions return a plotly.graph_objects.Figure so the caller
can further customise before rendering with st.plotly_chart().

Color palette is imported from theme.py so charts stay consistent with
the rest of the UI — change THEME["chart_colors"] once to restyle all charts.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from utils.theme import THEME


# ---------------------------------------------------------------------------
# Single-customer AuM timeline (line + area)
# ---------------------------------------------------------------------------

def aum_timeline(history: pd.DataFrame, customer_id: str) -> go.Figure:
    """Line chart of AuM evolution for a single customer.

    Args:
        history:     DataFrame already filtered to one CustomerID,
                     sorted by Date_of_Position.
        customer_id: Used in the chart title.

    Returns:
        Plotly Figure.
    """
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=history["Date_of_Position"],
            y=history["AuM"],
            mode="lines+markers",
            name="AuM",
            line=dict(color=THEME["primary"], width=2.5),
            marker=dict(size=7, color=THEME["primary"]),
            fill="tozeroy",
            fillcolor=THEME["primary_light"],
            hovertemplate="<b>%{x|%b %Y}</b><br>AuM: %{y:,.0f}<extra></extra>",
        )
    )

    fig.update_layout(
        title=dict(
            text=f"AuM Evolution — {customer_id}",
            font=dict(size=15, color=THEME["text"]),
        ),
        xaxis=dict(
            title="Date of Position",
            showgrid=False,
            tickformat="%b %Y",
            color=THEME["text_muted"],
        ),
        yaxis=dict(
            title="AuM (USD)",
            showgrid=True,
            gridcolor=THEME["border"],
            tickformat=",.0f",
            color=THEME["text_muted"],
        ),
        plot_bgcolor=THEME["bg"],
        paper_bgcolor=THEME["bg"],
        margin=dict(l=10, r=10, t=45, b=10),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig


# ---------------------------------------------------------------------------
# Multi-customer AuM timeline (one line per customer)
# Used for the "show all" view so the chart type stays consistent.
# ---------------------------------------------------------------------------

def aum_multi_timeline(df: pd.DataFrame) -> go.Figure:
    """Overlaid line chart — one line per CustomerID in the filtered dataset.

    Args:
        df: Full (or filtered) customers DataFrame with all snapshots.

    Returns:
        Plotly Figure.
    """
    fig = go.Figure()
    colors = THEME["chart_colors"]
    customer_ids = sorted(df["CustomerID"].unique())

    for idx, cid in enumerate(customer_ids):
        hist = df[df["CustomerID"] == cid].sort_values("Date_of_Position")
        color = colors[idx % len(colors)]
        fig.add_trace(
            go.Scatter(
                x=hist["Date_of_Position"],
                y=hist["AuM"],
                mode="lines+markers",
                name=cid,
                line=dict(color=color, width=2),
                marker=dict(size=6, color=color),
                hovertemplate=(
                    f"<b>{cid}</b><br>"
                    "%{x|%b %Y}<br>"
                    "AuM: %{y:,.0f}<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title=dict(
            text="AuM Evolution — All Customers",
            font=dict(size=15, color=THEME["text"]),
        ),
        xaxis=dict(
            title="Date of Position",
            showgrid=False,
            tickformat="%b %Y",
            color=THEME["text_muted"],
        ),
        yaxis=dict(
            title="AuM (USD)",
            showgrid=True,
            gridcolor=THEME["border"],
            tickformat=",.0f",
            color=THEME["text_muted"],
        ),
        plot_bgcolor=THEME["bg"],
        paper_bgcolor=THEME["bg"],
        margin=dict(l=10, r=10, t=45, b=10),
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
    )
    return fig


# ---------------------------------------------------------------------------
# AuM change bar chart (period-over-period)
# ---------------------------------------------------------------------------

def aum_change_bars(history: pd.DataFrame) -> go.Figure:
    """Bar chart of period-over-period AuM change.

    Positive changes are shown in accent green, negatives in danger red.
    """
    df = history.copy().sort_values("Date_of_Position")
    df["AuM_Change"] = df["AuM"].diff()
    df = df.dropna(subset=["AuM_Change"])

    colors = [
        THEME["accent"] if v >= 0 else THEME["danger"]
        for v in df["AuM_Change"]
    ]

    fig = go.Figure(
        go.Bar(
            x=df["Date_of_Position"],
            y=df["AuM_Change"],
            marker_color=colors,
            hovertemplate="<b>%{x|%b %Y}</b><br>Change: %{y:+,.0f}<extra></extra>",
        )
    )

    fig.update_layout(
        title=dict(
            text="Period-over-Period AuM Change",
            font=dict(size=15, color=THEME["text"]),
        ),
        xaxis=dict(
            showgrid=False,
            tickformat="%b %Y",
            color=THEME["text_muted"],
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=THEME["border"],
            tickformat="+,.0f",
            color=THEME["text_muted"],
        ),
        plot_bgcolor=THEME["bg"],
        paper_bgcolor=THEME["bg"],
        margin=dict(l=10, r=10, t=45, b=10),
    )
    return fig


# ---------------------------------------------------------------------------
# AuM waterfall chart
# X axis = dates; first & last = absolute AuM; middle = period deltas.
# ---------------------------------------------------------------------------

def aum_waterfall(history: pd.DataFrame, customer_id: str) -> go.Figure:
    """Waterfall chart combining absolute AuM (first/last) and period deltas.

    Structure:
    - First date  → "absolute" bar = initial AuM (anchor)
    - Middle dates → "relative" bars = delta from prior period (green / red)
    - Last date   → "total" bar = final AuM (anchor, shown in primary colour)

    Args:
        history:     DataFrame filtered to one CustomerID, sorted by date.
        customer_id: Used in the chart title.

    Returns:
        Plotly Figure.
    """
    df = history.copy().sort_values("Date_of_Position").reset_index(drop=True)

    if len(df) < 2:
        # Not enough points to build a meaningful waterfall — return timeline
        return aum_timeline(df, customer_id)

    x_labels: list[str] = []
    y_values: list[float] = []
    measures: list[str] = []
    text_labels: list[str] = []
    bar_colors: list[str] = []

    for i, row in df.iterrows():
        label = pd.Timestamp(row["Date_of_Position"]).strftime("%b %Y")
        x_labels.append(label)

        if i == 0:
            # First period — absolute starting value
            measures.append("absolute")
            y_values.append(row["AuM"])
            text_labels.append(f"{row['AuM']:,.0f}")
            bar_colors.append(THEME["primary"])

        elif i == len(df) - 1:
            # Last period — show as "total" (Plotly recomputes running sum)
            delta = row["AuM"] - df.loc[i - 1, "AuM"]
            measures.append("total")
            y_values.append(row["AuM"])
            text_labels.append(f"{row['AuM']:,.0f}")
            bar_colors.append(THEME["primary_dark"])

        else:
            # Middle periods — relative delta
            delta = row["AuM"] - df.loc[i - 1, "AuM"]
            measures.append("relative")
            y_values.append(delta)
            text_labels.append(f"{delta:+,.0f}")
            bar_colors.append(THEME["accent"] if delta >= 0 else THEME["danger"])

    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=x_labels,
            y=y_values,
            text=text_labels,
            textposition="outside",
            connector=dict(line=dict(color=THEME["border"], width=1, dash="dot")),
            # Colour overrides
            increasing=dict(marker=dict(color=THEME["accent"])),
            decreasing=dict(marker=dict(color=THEME["danger"])),
            totals=dict(marker=dict(color=THEME["primary_dark"])),
        )
    )

    fig.update_layout(
        title=dict(
            text=f"AuM Waterfall — {customer_id}",
            font=dict(size=15, color=THEME["text"]),
        ),
        xaxis=dict(
            showgrid=False,
            color=THEME["text_muted"],
        ),
        yaxis=dict(
            title="AuM (USD)",
            showgrid=True,
            gridcolor=THEME["border"],
            tickformat=",.0f",
            color=THEME["text_muted"],
        ),
        plot_bgcolor=THEME["bg"],
        paper_bgcolor=THEME["bg"],
        margin=dict(l=10, r=10, t=45, b=10),
        showlegend=False,
    )
    return fig
