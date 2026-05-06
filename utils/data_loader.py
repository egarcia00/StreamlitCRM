"""
Data loading and persistence layer.

DEMO MODE  : All functions read/write local CSV files under data/.
SNOWFLAKE  : See the commented # SNOWFLAKE: blocks and README.md for
             step-by-step migration instructions.

All public functions accept an optional `conn` parameter.
When conn=None  → CSV mode (demo).
When conn=<obj> → pass a live Snowflake / SQLAlchemy connection and the
                  Snowflake code paths activate automatically.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Paths (CSV demo)
# ---------------------------------------------------------------------------
_BASE_DIR = Path(__file__).parent.parent
_CUSTOMERS_CSV = _BASE_DIR / "data" / "customers.csv"
_COMMENTS_CSV  = _BASE_DIR / "data" / "comments.csv"

# ---------------------------------------------------------------------------
# Table / column name constants
# ---------------------------------------------------------------------------
CUSTOMERS_TABLE = "CRM_DB.PUBLIC.CUSTOMERS"
COMMENTS_TABLE  = "CRM_DB.PUBLIC.COMMENTS"

CUSTOMER_COLS = [
    "CustomerID",
    "BP_ID",
    "Customer_Type",
    "Legal_Status",
    "Date_of_Position",
    "AuM",
    "Relationship_Manager",
    "BP_Domicile",
    "BP_Country",
    "Business_Unit",
    "BP_Open_Date",
    "BP_Close_Date",
]

COMMENT_COLS = [
    "CustomerID",
    "Date_of_Comment",
    "Comment",
    "Author",
    "Comment_Type",
]

# Predefined comment type taxonomy — used in the form dropdown and for
# filtering/colouring bubbles in the UI.
COMMENT_TYPES: list[str] = [
    "Complex Situation",
    "Portfolio Review",
    "Client Request",
    "Compliance / KYC",
    "Follow-up",
    "Meeting Notes",
    "Internal Note",
    "Alert",
]


# ---------------------------------------------------------------------------
# Customer data
# ---------------------------------------------------------------------------

def load_customers(conn=None) -> pd.DataFrame:
    """Return the full customer positions table.

    Each row is one (CustomerID, Date_of_Position) snapshot, so a single
    customer has multiple rows — one per reporting period.

    Args:
        conn: Optional Snowflake / SQLAlchemy connection object.
              Pass None (default) to use local CSV files.

    Returns:
        pd.DataFrame with columns defined in CUSTOMER_COLS.
    """
    if conn is None:
        # ── CSV demo ────────────────────────────────────────────────────────
        df = pd.read_csv(
            _CUSTOMERS_CSV,
            parse_dates=["Date_of_Position", "BP_Open_Date", "BP_Close_Date"],
        )
        return df

    # ── SNOWFLAKE ────────────────────────────────────────────────────────────
    # Replace the CSV block above with these two lines when going live:
    #
    #   query = f"SELECT * FROM {CUSTOMERS_TABLE} ORDER BY CustomerID, Date_of_Position"
    #   return pd.read_sql(query, conn)
    #
    # If you use the Streamlit native connector (st.connection):
    #   conn_obj = st.connection("snowflake")
    #   return conn_obj.query(f"SELECT * FROM {CUSTOMERS_TABLE}")
    # ─────────────────────────────────────────────────────────────────────────

    raise NotImplementedError("Pass a valid Snowflake connection object.")


def get_latest_snapshot(df: pd.DataFrame, customer_id: str) -> pd.Series | None:
    """Return the most recent row for a given CustomerID."""
    subset = df[df["CustomerID"] == customer_id]
    if subset.empty:
        return None
    return subset.sort_values("Date_of_Position").iloc[-1]


def get_customer_history(df: pd.DataFrame, customer_id: str) -> pd.DataFrame:
    """Return all rows for a CustomerID sorted chronologically."""
    return (
        df[df["CustomerID"] == customer_id]
        .sort_values("Date_of_Position")
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------------------
# Comments
# ---------------------------------------------------------------------------

def load_comments(conn=None) -> pd.DataFrame:
    """Return all comments, newest first.

    Args:
        conn: Optional Snowflake / SQLAlchemy connection object.

    Returns:
        pd.DataFrame with columns defined in COMMENT_COLS.
    """
    if conn is None:
        # ── CSV demo ────────────────────────────────────────────────────────
        if not _COMMENTS_CSV.exists() or _COMMENTS_CSV.stat().st_size == 0:
            return pd.DataFrame(columns=COMMENT_COLS)
        df = pd.read_csv(_COMMENTS_CSV, parse_dates=["Date_of_Comment"])
        # Ensure Comment_Type column exists even for older CSV files without it
        if "Comment_Type" not in df.columns:
            df["Comment_Type"] = "Internal Note"
        return df.sort_values("Date_of_Comment", ascending=False).reset_index(drop=True)

    # ── SNOWFLAKE ────────────────────────────────────────────────────────────
    #   query = f"""
    #       SELECT CustomerID, Date_of_Comment, Comment, Author, Comment_Type
    #       FROM {COMMENTS_TABLE}
    #       ORDER BY Date_of_Comment DESC
    #   """
    #   return pd.read_sql(query, conn)
    # ─────────────────────────────────────────────────────────────────────────

    raise NotImplementedError("Pass a valid Snowflake connection object.")


def get_comments_for_customer(customer_id: str, conn=None) -> pd.DataFrame:
    """Return all comments for a specific CustomerID, newest first."""
    all_comments = load_comments(conn=conn)
    subset = all_comments[all_comments["CustomerID"] == customer_id]
    return subset.reset_index(drop=True)


def save_comment(
    customer_id: str,
    comment: str,
    author: str,
    comment_type: str = "Internal Note",
    conn=None,
) -> None:
    """Persist a new comment.

    Args:
        customer_id:  The CustomerID this comment belongs to.
        comment:      The comment text.
        author:       Name of the person making the comment.
        comment_type: Category from COMMENT_TYPES (defaults to "Internal Note").
        conn:         Optional Snowflake / SQLAlchemy connection object.
    """
    if conn is None:
        # ── CSV demo ────────────────────────────────────────────────────────
        new_row = pd.DataFrame(
            [
                {
                    "CustomerID":      customer_id,
                    "Date_of_Comment": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Comment":         comment,
                    "Author":          author,
                    "Comment_Type":    comment_type,
                }
            ]
        )
        write_header = (
            not _COMMENTS_CSV.exists() or _COMMENTS_CSV.stat().st_size == 0
        )
        new_row.to_csv(_COMMENTS_CSV, mode="a", header=write_header, index=False)
        return

    # ── SNOWFLAKE ────────────────────────────────────────────────────────────
    # Option A — snowflake-connector-python cursor:
    #
    #   sql = f"""
    #       INSERT INTO {COMMENTS_TABLE}
    #           (CustomerID, Date_of_Comment, Comment, Author, Comment_Type)
    #       VALUES (%s, CURRENT_TIMESTAMP(), %s, %s, %s)
    #   """
    #   conn.cursor().execute(sql, (customer_id, comment, author, comment_type))
    #
    # Option B — SQLAlchemy (works with snowflake-sqlalchemy):
    #
    #   from sqlalchemy import text
    #   with conn.begin():
    #       conn.execute(
    #           text(f"""INSERT INTO {COMMENTS_TABLE}
    #                    VALUES (:cid, CURRENT_TIMESTAMP(), :cmt, :auth, :ctype)"""),
    #           {"cid": customer_id, "cmt": comment,
    #            "auth": author, "ctype": comment_type},
    #       )
    # ─────────────────────────────────────────────────────────────────────────

    raise NotImplementedError("Pass a valid Snowflake connection object.")
