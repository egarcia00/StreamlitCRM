"""
Reusable Streamlit theming module.

─────────────────────────────────────────────────────────────────────────────
DROP-IN USAGE IN A NEW PROJECT
─────────────────────────────────────────────────────────────────────────────
1. Copy this file (utils/theme.py) and .streamlit/config.toml into the project.
2. Edit the hex values in THEME below (and mirror them in config.toml).
3. In app.py, add at the very top (after st import):

       from utils.theme import THEME, apply_theme
       apply_theme()

4. Use THEME["chart_colors"] in Plotly figures so charts match the UI.
─────────────────────────────────────────────────────────────────────────────

THEME TOKENS
────────────
All colour/sizing decisions live in the THEME dict — this is the single
source of truth.  config.toml mirrors the most important values for the
Streamlit chrome layer; everything else is handled by apply_theme().
"""

from __future__ import annotations
import streamlit as st

# ---------------------------------------------------------------------------
# Design tokens — edit these to rebrand
# ---------------------------------------------------------------------------

THEME: dict[str, object] = {
    # Core palette
    "primary":          "#0066CC",   # Buttons, active borders, links
    "primary_light":    "#E8F0FB",   # Fill behind AuM area chart
    "primary_dark":     "#004A99",   # Hover states

    # Semantic colours
    "accent":           "#00A878",   # Positive changes (green)
    "danger":           "#E63946",   # Negative changes, alerts (red)
    "warning":          "#F4A261",   # Warning states (orange)

    # Neutral surfaces
    "bg":               "#FFFFFF",   # Main canvas
    "bg_secondary":     "#F4F6F9",   # Cards, sidebar widgets
    "bg_hover":         "#EBF2FF",   # Hover over interactive items

    # Typography
    "text":             "#1A1A2E",   # Primary body text
    "text_muted":       "#6B7280",   # Secondary / label text
    "text_on_primary":  "#FFFFFF",   # Text on primary-coloured backgrounds

    # Borders & structure
    "border":           "#E2E8F0",   # Dividers, card outlines
    "border_focus":     "#0066CC",   # Input focus ring

    # Shape
    "card_radius":      "10px",
    "btn_radius":       "6px",

    # Chart colour sequence — used in charts.py and any Plotly figure
    "chart_colors": [
        "#0066CC",   # primary blue
        "#00A878",   # accent green
        "#F4A261",   # orange
        "#E63946",   # red
        "#9B5DE5",   # purple
        "#118AB2",   # teal
        "#FFD166",   # yellow
    ],
}


# ---------------------------------------------------------------------------
# CSS injector
# ---------------------------------------------------------------------------

def apply_theme() -> None:
    """Inject custom CSS into the Streamlit app.

    Call this function once, at the very top of app.py, right after the
    page config:

        st.set_page_config(...)
        apply_theme()

    What this covers (beyond what config.toml can reach):
    - KPI metric card styling
    - Comment bubble styling
    - Sidebar section headers
    - Scrollable comment container
    - Dataframe / table header tint
    - General spacing tweaks
    """
    p  = THEME["primary"]
    pl = THEME["primary_light"]
    pd_ = THEME["primary_dark"]
    acc = THEME["accent"]
    bg  = THEME["bg"]
    bgs = THEME["bg_secondary"]
    bgh = THEME["bg_hover"]
    txt = THEME["text"]
    muted = THEME["text_muted"]
    brd = THEME["border"]
    brd_f = THEME["border_focus"]
    cr  = THEME["card_radius"]
    br  = THEME["btn_radius"]

    st.markdown(
        f"""
        <style>
        /* ── Global reset ──────────────────────────────────────────────── */
        html, body, [class*="css"] {{
            font-family: "Inter", "Segoe UI", sans-serif;
        }}

        /* ── Main container padding ─────────────────────────────────────── */
        .main .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }}

        /* ── Sidebar — wider + tighter padding ──────────────────────────── */
        section[data-testid="stSidebar"] {{
            width: 420px !important;
            min-width: 420px !important;
        }}
        [data-testid="stSidebar"] > div:first-child {{
            background-color: {bgs};
            border-right: 1px solid {brd};
            padding-top: 1.2rem;
            padding-left: 0.8rem;
            padding-right: 0.8rem;
        }}
        /* Tighten multiselect vertical spacing inside sidebar */
        [data-testid="stSidebar"] [data-testid="stMultiSelect"] {{
            margin-bottom: 0.1rem;
        }}
        .sidebar-section-title {{
            font-size: 0.68rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {muted};
            margin: 0.8rem 0 0.2rem 0;
        }}

        /* ── KPI metric cards ────────────────────────────────────────────── */
        [data-testid="metric-container"] {{
            background-color: {bg};
            border: 1px solid {brd};
            border-radius: {cr};
            padding: 1rem 1.2rem;
            box-shadow: 0 1px 4px rgba(0,0,0,0.06);
        }}
        [data-testid="metric-container"] label {{
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {muted};
        }}
        [data-testid="metric-container"] [data-testid="stMetricValue"] {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {txt};
        }}
        [data-testid="metric-container"] [data-testid="stMetricDelta"] {{
            font-size: 0.82rem;
        }}

        /* ── Section headers ─────────────────────────────────────────────── */
        h2, h3 {{
            color: {txt};
        }}
        .section-divider {{
            border: none;
            border-top: 1px solid {brd};
            margin: 1rem 0;
        }}

        /* ── Buttons ─────────────────────────────────────────────────────── */
        .stButton > button {{
            border-radius: {br};
            font-weight: 600;
        }}
        .stButton > button:focus:not(:active) {{
            border-color: {brd_f};
            box-shadow: 0 0 0 3px {pl};
        }}

        /* ── Inputs & selects ────────────────────────────────────────────── */
        [data-testid="stTextInput"] input:focus,
        [data-testid="stTextArea"] textarea:focus {{
            border-color: {brd_f} !important;
            box-shadow: 0 0 0 3px {pl} !important;
        }}

        /* ── Comment bubbles ─────────────────────────────────────────────── */
        .comment-bubble {{
            background: {bgs};
            border-left: 3px solid {p};
            border-radius: 0 {cr} {cr} 0;
            padding: 0.65rem 0.9rem;
            margin-bottom: 0.75rem;
        }}
        .comment-meta {{
            font-size: 0.72rem;
            color: {muted};
            margin-bottom: 0.25rem;
        }}
        .comment-text {{
            font-size: 0.88rem;
            color: {txt};
            line-height: 1.5;
        }}
        .comment-author {{
            font-size: 0.72rem;
            font-weight: 600;
            color: {p};
        }}

        /* ── Scrollable comment container ────────────────────────────────── */
        .comments-scroll {{
            max-height: 420px;
            overflow-y: auto;
            padding-right: 0.25rem;
        }}
        .comments-scroll::-webkit-scrollbar {{
            width: 4px;
        }}
        .comments-scroll::-webkit-scrollbar-thumb {{
            background: {brd};
            border-radius: 4px;
        }}

        /* ── Empty state placeholder ─────────────────────────────────────── */
        .empty-state {{
            text-align: center;
            color: {muted};
            font-size: 0.9rem;
            padding: 2rem 0;
        }}

        /* ── Dataframe header tint ───────────────────────────────────────── */
        [data-testid="stDataFrame"] thead tr th {{
            background-color: {pl} !important;
            color: {txt} !important;
            font-weight: 600;
        }}

        /* ── Tabs — visible border container ────────────────────────────── */
        [data-testid="stTabs"] [data-baseweb="tab-list"] {{
            background-color: {bgs};
            border: 1px solid {brd};
            border-radius: 8px;
            padding: 4px;
            gap: 3px;
        }}
        [data-testid="stTabs"] [role="tab"] {{
            border-radius: 6px;
            padding: 5px 14px;
            font-size: 0.83rem;
            font-weight: 500;
            color: {muted};
            border: 1px solid transparent;
        }}
        [data-testid="stTabs"] [role="tab"][aria-selected="true"] {{
            background-color: {bg};
            border: 1px solid {brd} !important;
            color: {p};
            font-weight: 700;
        }}
        [data-testid="stTabs"] [role="tab"]:hover:not([aria-selected="true"]) {{
            background-color: {bgh};
            color: {txt};
        }}
        /* Tab content panel — subtle top border */
        [data-testid="stTabs"] [data-baseweb="tab-panel"] {{
            border: 1px solid {brd};
            border-top: none;
            border-radius: 0 0 8px 8px;
            padding: 1rem 0.5rem 0.5rem 0.5rem;
        }}

        /* ── Customer list panel ─────────────────────────────────────────── */
        .clist-header {{
            font-size: 0.82rem;
            font-weight: 700;
            color: {txt};
            margin-bottom: 0.3rem;
        }}
        .clist-count {{
            font-size: 0.72rem;
            color: {muted};
            margin-bottom: 0.6rem;
        }}
        /* data_editor inside the customer list — remove extra padding */
        [data-testid="stDataEditor"] {{
            border: 1px solid {brd};
            border-radius: {cr};
        }}

        /* ── Right-panel card wrapper ────────────────────────────────────── */
        .right-panel-card {{
            background: {bg};
            border: 1px solid {brd};
            border-radius: {cr};
            padding: 1rem;
            box-shadow: 0 1px 4px rgba(0,0,0,0.06);
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
