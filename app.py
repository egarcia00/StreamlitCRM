"""
Streamlit CRM App
─────────────────
Four-area layout:
  Sidebar  (wider, 2-col filters) → Relationship & classification filters
  col_list (intermediate panel)   → Customer list with checkboxes
  col_main                        → KPI metrics + 4 chart tabs (always same)
  col_comments                    → Comments viewer + add-comment form

Run:
    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st
import pandas as pd

# ── Must be the very first Streamlit call ─────────────────────────────────
st.set_page_config(
    page_title="CRM Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

from utils.theme import THEME, apply_theme
from utils.data_loader import (
    load_customers,
    load_comments,
    get_latest_snapshot,
    get_customer_history,
    save_comment,
    COMMENT_TYPES,
)
from utils.charts import (
    aum_timeline,
    aum_multi_timeline,
    aum_change_bars,
    aum_waterfall,
)

apply_theme()


# ── Comment-type colour badges ────────────────────────────────────────────
_TYPE_COLORS: dict[str, tuple[str, str]] = {
    "Complex Situation": ("#FEE2E2", "#991B1B"),
    "Portfolio Review":  ("#DBEAFE", "#1E40AF"),
    "Client Request":    ("#D1FAE5", "#065F46"),
    "Compliance / KYC":  ("#FEF3C7", "#92400E"),
    "Follow-up":         ("#EDE9FE", "#5B21B6"),
    "Meeting Notes":     ("#E0F2FE", "#0369A1"),
    "Internal Note":     ("#F3F4F6", "#374151"),
    "Alert":             ("#FFE4E6", "#BE123C"),
}

def _type_badge(comment_type: str) -> str:
    bg, fg = _TYPE_COLORS.get(comment_type, ("#F3F4F6", "#374151"))
    return (
        f"<span style='background:{bg}; color:{fg}; font-size:0.68rem; "
        f"font-weight:700; padding:2px 7px; border-radius:20px; "
        f"display:inline-block; margin-bottom:4px;'>{comment_type}</span>"
    )


# ──────────────────────────────────────────────────────────────────────────
# Data loading
# ──────────────────────────────────────────────────────────────────────────

@st.cache_data(ttl=60)
def _load_customers() -> pd.DataFrame:
    return load_customers()


def _load_comments() -> pd.DataFrame:
    return load_comments()


customers_df = _load_customers()


# ──────────────────────────────────────────────────────────────────────────
# ① SIDEBAR — Filters (wider, split into 2 sub-columns)
# ──────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 📊 CRM Dashboard")
    st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)
    st.markdown("<p class='sidebar-section-title'>Filters</p>", unsafe_allow_html=True)

    fc1, fc2 = st.columns(2, gap="small")

    with fc1:
        st.markdown("<p class='sidebar-section-title'>Customer Type</p>", unsafe_allow_html=True)
        types = sorted(customers_df["Customer_Type"].unique().tolist())
        sel_types = st.multiselect(
            "Customer Type", options=types, default=types,
            label_visibility="collapsed", key="f_types",
        )

        st.markdown("<p class='sidebar-section-title'>Business Unit</p>", unsafe_allow_html=True)
        units = sorted(customers_df["Business_Unit"].unique().tolist())
        sel_units = st.multiselect(
            "Business Unit", options=units, default=units,
            label_visibility="collapsed", key="f_units",
        )

        st.markdown("<p class='sidebar-section-title'>Legal Status</p>", unsafe_allow_html=True)
        statuses = sorted(customers_df["Legal_Status"].unique().tolist())
        sel_statuses = st.multiselect(
            "Legal Status", options=statuses, default=statuses,
            label_visibility="collapsed", key="f_statuses",
        )

    with fc2:
        st.markdown("<p class='sidebar-section-title'>Rel. Manager</p>", unsafe_allow_html=True)
        rms = sorted(customers_df["Relationship_Manager"].unique().tolist())
        sel_rms = st.multiselect(
            "Relationship Manager", options=rms, default=rms,
            label_visibility="collapsed", key="f_rms",
        )

        st.markdown("<p class='sidebar-section-title'>BP Country</p>", unsafe_allow_html=True)
        countries = sorted(customers_df["BP_Country"].unique().tolist())
        sel_countries = st.multiselect(
            "BP Country", options=countries, default=countries,
            label_visibility="collapsed", key="f_countries",
        )

    st.markdown("<p class='sidebar-section-title'>Date of Position</p>", unsafe_allow_html=True)
    min_date = customers_df["Date_of_Position"].min().date()
    max_date = customers_df["Date_of_Position"].max().date()
    date_range = st.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        label_visibility="collapsed",
    )

    st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()


# ──────────────────────────────────────────────────────────────────────────
# Apply filters
# ──────────────────────────────────────────────────────────────────────────

filtered = customers_df.copy()
if sel_types:
    filtered = filtered[filtered["Customer_Type"].isin(sel_types)]
if sel_units:
    filtered = filtered[filtered["Business_Unit"].isin(sel_units)]
if sel_rms:
    filtered = filtered[filtered["Relationship_Manager"].isin(sel_rms)]
if sel_countries:
    filtered = filtered[filtered["BP_Country"].isin(sel_countries)]
if sel_statuses:
    filtered = filtered[filtered["Legal_Status"].isin(sel_statuses)]

if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
    start_date, end_date = date_range
    filtered = filtered[
        (filtered["Date_of_Position"].dt.date >= start_date)
        & (filtered["Date_of_Position"].dt.date <= end_date)
    ]

# Latest snapshot per customer (for the list panel and aggregate KPIs)
latest_per_customer = (
    filtered.sort_values("Date_of_Position")
    .groupby("CustomerID", as_index=False)
    .last()
)
visible_ids: list[str] = sorted(latest_per_customer["CustomerID"].tolist())


# ──────────────────────────────────────────────────────────────────────────
# Customer selection state (drives col_list checkboxes)
# ──────────────────────────────────────────────────────────────────────────

# Reset selections whenever the visible customer set changes
_vis_sig = ",".join(visible_ids)
if st.session_state.get("_vis_sig") != _vis_sig:
    st.session_state["_vis_sig"]      = _vis_sig
    st.session_state["_selected_ids"] = set(visible_ids)
    # Remove stale editor state so data_editor rebuilds cleanly
    st.session_state.pop("clist_editor", None)

# Initialise on first run
if "_selected_ids" not in st.session_state:
    st.session_state["_selected_ids"] = set(visible_ids)

selected_ids: list[str] = sorted(st.session_state["_selected_ids"])
single_mode = len(selected_ids) == 1
active_id   = selected_ids[0] if single_mode else None


# ──────────────────────────────────────────────────────────────────────────
# Main 3-column layout
# ──────────────────────────────────────────────────────────────────────────

col_list, col_main, col_comments = st.columns([1.1, 2.5, 1], gap="medium")


# ──────────────────────────────────────────────────────────────────────────
# ② CUSTOMER LIST PANEL
# ──────────────────────────────────────────────────────────────────────────

with col_list:
    st.markdown(
        f"<div class='clist-header'>Customers</div>"
        f"<div class='clist-count'>{len(visible_ids)} visible  ·  "
        f"{len(selected_ids)} selected</div>",
        unsafe_allow_html=True,
    )

    # ── All / None quick-select buttons ─────────────────────────────────
    ba, bn = st.columns(2, gap="small")
    with ba:
        if st.button("All", key="btn_all", use_container_width=True):
            st.session_state["_selected_ids"] = set(visible_ids)
            st.session_state.pop("clist_editor", None)
            st.rerun()
    with bn:
        if st.button("None", key="btn_none", use_container_width=True):
            st.session_state["_selected_ids"] = set()
            st.session_state.pop("clist_editor", None)
            st.rerun()

    # ── Build display DataFrame ──────────────────────────────────────────
    list_df = latest_per_customer[
        ["CustomerID", "Customer_Type", "AuM", "Legal_Status"]
    ].copy().sort_values("CustomerID").reset_index(drop=True)
    list_df.rename(columns={
        "Customer_Type": "Type",
        "Legal_Status":  "Status",
    }, inplace=True)
    list_df.insert(0, "✓", list_df["CustomerID"].apply(
        lambda c: c in st.session_state["_selected_ids"]
    ))

    # ── Render interactive editor ────────────────────────────────────────
    edited_df = st.data_editor(
        list_df,
        column_config={
            "✓":          st.column_config.CheckboxColumn("✓",    width="small"),
            "CustomerID": st.column_config.TextColumn("Customer", width="small"),
            "Type":       st.column_config.TextColumn("Type",     width="small"),
            "AuM":        st.column_config.NumberColumn("AuM",    format="%,.0f", width="medium"),
            "Status":     st.column_config.TextColumn("Status",   width="small"),
        },
        disabled=["CustomerID", "Type", "AuM", "Status"],
        hide_index=True,
        use_container_width=True,
        height=min(60 + len(list_df) * 35, 520),
        key="clist_editor",
    )

    # Sync session state from editor result
    st.session_state["_selected_ids"] = set(
        edited_df[edited_df["✓"] == True]["CustomerID"].tolist()
    )
    # Recalculate derived values after sync
    selected_ids = sorted(st.session_state["_selected_ids"])
    single_mode  = len(selected_ids) == 1
    active_id    = selected_ids[0] if single_mode else None


# ──────────────────────────────────────────────────────────────────────────
# ③ MAIN PANEL — KPIs + 4-tab charts (always same tabs)
# ──────────────────────────────────────────────────────────────────────────

with col_main:

    # Scope the chart data to selected customers (fall back to all if none)
    chart_ids = selected_ids if selected_ids else visible_ids
    chart_df  = filtered[filtered["CustomerID"].isin(chart_ids)]

    # Customer history for single-selection mode
    if single_mode and active_id:
        history = get_customer_history(chart_df, active_id)
        latest  = get_latest_snapshot(chart_df, active_id)
    else:
        history = pd.DataFrame()
        latest  = None

    # ── Page header ──────────────────────────────────────────────────────
    if single_mode and latest is not None:
        st.markdown(f"## Customer `{active_id}`")
        open_date  = pd.to_datetime(latest.get("BP_Open_Date"))
        close_date = pd.to_datetime(latest.get("BP_Close_Date"))
        open_str   = open_date.strftime("%d %b %Y")  if pd.notna(open_date)  else "—"
        close_str  = close_date.strftime("%d %b %Y") if pd.notna(close_date) else "Open"
        st.caption(
            f"BP ID: **{latest.get('BP_ID', '—')}**  ·  "
            f"Type: **{latest['Customer_Type']}**  ·  "
            f"Status: **{latest['Legal_Status']}**  ·  "
            f"Unit: **{latest['Business_Unit']}**  ·  "
            f"Since: **{open_str}**  ·  Closed: **{close_str}**"
        )
    else:
        n = len(chart_ids)
        st.markdown(f"## {'All Customers' if n == len(visible_ids) else f'{n} Customers Selected'}")
        st.caption(
            f"Showing **{n}** of **{len(visible_ids)}** visible customers."
        )

    st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

    # ── KPI row ───────────────────────────────────────────────────────────
    if single_mode and latest is not None:
        sorted_hist = history.sort_values("Date_of_Position")
        prev_aum  = sorted_hist["AuM"].iloc[-2] if len(sorted_hist) >= 2 else None
        prev_date = sorted_hist["Date_of_Position"].iloc[-2] if len(sorted_hist) >= 2 else None
        delta_aum = (latest["AuM"] - prev_aum) if prev_aum is not None else None
        delta_str = f"{delta_aum:+,.0f}" if delta_aum is not None else None
        vs_label  = (
            f"vs {pd.Timestamp(prev_date).strftime('%b %Y')}"
            if prev_date is not None else ""
        )
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("Latest AuM", f"{latest['AuM']:,.0f}", delta=delta_str,
                      help=f"Most recent AuM. {vs_label}")
            if vs_label:
                st.caption(vs_label)
        with k2:
            st.metric("Rel. Manager", latest["Relationship_Manager"])
        with k3:
            st.metric("BP Country", latest["BP_Country"])
        with k4:
            st.metric("BP Domicile", latest["BP_Domicile"])
    else:
        agg = latest_per_customer[latest_per_customer["CustomerID"].isin(chart_ids)]
        total_aum     = agg["AuM"].sum()
        active_count  = agg[agg["Legal_Status"] == "Active"]["CustomerID"].nunique()
        avg_aum       = agg["AuM"].mean() if len(agg) else 0
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("Total AuM", f"{total_aum:,.0f}",
                      help="Sum of latest AuM across selected customers")
        with k2:
            st.metric("Selected", len(chart_ids))
        with k3:
            st.metric("Active", active_count)
        with k4:
            st.metric("Avg AuM", f"{avg_aum:,.0f}")

    st.markdown("")

    # ── 4 tabs — always the same regardless of selection ─────────────────
    if chart_df.empty:
        st.info("No data matches the current filters / selection.")
    else:
        tab_tl, tab_pc, tab_wf, tab_tbl = st.tabs(
            ["📈 Timeline", "📊 Period Changes", "🌊 Waterfall", "📋 Table"]
        )

        with tab_tl:
            if single_mode and not history.empty:
                st.plotly_chart(aum_timeline(history, active_id),
                                use_container_width=True)
            else:
                st.plotly_chart(aum_multi_timeline(chart_df),
                                use_container_width=True)

        with tab_pc:
            if single_mode and not history.empty:
                st.plotly_chart(aum_change_bars(history),
                                use_container_width=True)
            else:
                # Show multi-customer change bars; group by customer for readability
                st.plotly_chart(aum_change_bars(
                    chart_df.sort_values(["CustomerID", "Date_of_Position"])
                ), use_container_width=True)

        with tab_wf:
            if single_mode and not history.empty:
                st.plotly_chart(aum_waterfall(history, active_id),
                                use_container_width=True)
            else:
                st.markdown(
                    "<div class='empty-state' style='padding:3rem 0;'>"
                    "Select <b>exactly one customer</b> in the list panel<br>"
                    "to view the waterfall chart.</div>",
                    unsafe_allow_html=True,
                )

        with tab_tbl:
            if single_mode and not history.empty:
                disp_cols = [
                    "Date_of_Position", "AuM", "Legal_Status",
                    "Relationship_Manager", "BP_Country", "Business_Unit",
                    "BP_Open_Date", "BP_Close_Date",
                ]
                disp_cols = [c for c in disp_cols if c in history.columns]
                st.dataframe(
                    history[disp_cols]
                    .sort_values("Date_of_Position", ascending=False)
                    .reset_index(drop=True),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                disp_cols = [
                    "CustomerID", "BP_ID", "Customer_Type", "Legal_Status",
                    "Date_of_Position", "AuM", "Relationship_Manager",
                    "BP_Country", "Business_Unit", "BP_Open_Date", "BP_Close_Date",
                ]
                agg_disp = latest_per_customer[
                    latest_per_customer["CustomerID"].isin(chart_ids)
                ]
                disp_cols = [c for c in disp_cols if c in agg_disp.columns]
                st.dataframe(
                    agg_disp[disp_cols]
                    .sort_values("AuM", ascending=False)
                    .reset_index(drop=True),
                    use_container_width=True,
                    hide_index=True,
                )


# ──────────────────────────────────────────────────────────────────────────
# ④ COMMENTS PANEL
# ──────────────────────────────────────────────────────────────────────────

with col_comments:
    st.markdown("### 💬 Comments")

    if not single_mode:
        msg = (
            "Select <b>exactly one customer</b><br>to view and add comments."
            if len(selected_ids) > 1 else
            "Select a customer<br>to view and add comments."
        )
        st.markdown(f"<div class='empty-state'>{msg}</div>", unsafe_allow_html=True)
    else:
        comments_df   = _load_comments()
        cust_comments = comments_df[
            comments_df["CustomerID"] == active_id
        ].reset_index(drop=True)

        # ── Filter by Comment Type ───────────────────────────────────────
        avail_types = sorted(
            cust_comments["Comment_Type"].dropna().unique().tolist()
        ) if not cust_comments.empty else []

        if avail_types:
            filter_types = st.multiselect(
                "Filter by type", options=avail_types, default=avail_types,
                key="comment_type_filter", label_visibility="collapsed",
            )
            if filter_types:
                cust_comments = cust_comments[
                    cust_comments["Comment_Type"].isin(filter_types)
                ].reset_index(drop=True)

        total = len(comments_df[comments_df["CustomerID"] == active_id])
        shown = len(cust_comments)
        cnt   = f"{shown} of {total}" if shown != total else str(total)
        st.markdown(
            f"<p style='font-size:0.8rem; color:{THEME['text_muted']}; "
            f"margin-bottom:0.5rem;'>{cnt} comment{'s' if total != 1 else ''} "
            f"for <b>{active_id}</b></p>",
            unsafe_allow_html=True,
        )

        # ── Comment list ─────────────────────────────────────────────────
        if cust_comments.empty:
            st.markdown(
                "<div class='empty-state'>No comments yet.<br>"
                "Be the first to add one.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown("<div class='comments-scroll'>", unsafe_allow_html=True)
            for _, row in cust_comments.iterrows():
                date_str = (
                    pd.to_datetime(row["Date_of_Comment"]).strftime("%d %b %Y · %H:%M")
                    if pd.notna(row["Date_of_Comment"]) else "—"
                )
                ctype = row.get("Comment_Type", "Internal Note") or "Internal Note"
                st.markdown(
                    f"""
                    <div class="comment-bubble">
                        {_type_badge(ctype)}
                        <div class="comment-meta">{date_str}</div>
                        <div class="comment-text">{row['Comment']}</div>
                        <div class="comment-author">— {row['Author']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            st.markdown("</div>", unsafe_allow_html=True)

        # ── Add comment form ─────────────────────────────────────────────
        st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)
        st.markdown(
            f"<p style='font-size:0.8rem; font-weight:600; color:{THEME['text']}; "
            f"margin-bottom:0.4rem;'>Add a Comment</p>",
            unsafe_allow_html=True,
        )

        with st.form(key="comment_form", clear_on_submit=True):
            author_input = st.text_input(
                "Your Name", placeholder="e.g. Alice Moreau", key="comment_author",
            )
            type_input = st.selectbox(
                "Comment Type", options=COMMENT_TYPES,
                index=6, key="comment_type_select",
            )
            comment_input = st.text_area(
                "Comment", placeholder="Write your note here…",
                height=95, key="comment_text",
            )
            submitted = st.form_submit_button("Submit Comment", use_container_width=True)

        if submitted:
            if not author_input.strip():
                st.warning("Please enter your name before submitting.")
            elif not comment_input.strip():
                st.warning("Comment cannot be empty.")
            else:
                save_comment(
                    customer_id=active_id,
                    comment=comment_input.strip(),
                    author=author_input.strip(),
                    comment_type=type_input,
                )
                st.success("Comment saved!")
                st.rerun()
