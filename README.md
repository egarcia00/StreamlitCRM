# Streamlit CRM Dashboard

A three-panel CRM app built with Streamlit, featuring customer AuM timeline tracking and a per-customer comments system.

## Quick Start (Demo — CSV mode)

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

---

## Project Structure

```
0007_StreamlitCRM/
├── app.py                        # Main Streamlit entry point
├── utils/
│   ├── theme.py                  # Design tokens + CSS injector (reusable)
│   ├── data_loader.py            # CSV read/write + Snowflake SQL stubs
│   └── charts.py                 # Plotly chart builders
├── data/
│   ├── customers.csv             # Sample customer position snapshots
│   └── comments.csv              # Append-only comments log
├── .streamlit/
│   └── config.toml               # Streamlit native theme palette
├── requirements.txt
└── README.md
```

---

## Connecting to Snowflake

### Step 1 — Install Snowflake dependencies

```bash
pip install snowflake-connector-python snowflake-sqlalchemy
```

Or add to `requirements.txt`:

```
snowflake-connector-python>=3.6
snowflake-sqlalchemy>=1.5
```

### Step 2 — Store credentials in Streamlit Secrets

Create `.streamlit/secrets.toml` (never commit this file — add it to `.gitignore`):

```toml
[snowflake]
account   = "your_account_identifier"   # e.g. "abc123.us-east-1"
user      = "your_username"
password  = "your_password"
role      = "SYSADMIN"
warehouse = "COMPUTE_WH"
database  = "CRM_DB"
schema    = "PUBLIC"
```

> **Tip:** You can also use key-pair authentication or OAuth — see the [Snowflake connector docs](https://docs.snowflake.com/en/developer-guide/python-connector/python-connector-connect).

### Step 3 — Create the Snowflake tables

Run this DDL in a Snowflake worksheet:

```sql
-- Customer positions table (one row per CustomerID × reporting date)
CREATE TABLE IF NOT EXISTS CRM_DB.PUBLIC.CUSTOMERS (
    CustomerID            VARCHAR(50)    NOT NULL,
    BP_ID                 VARCHAR(50),
    Customer_Type         VARCHAR(50),
    Legal_Status          VARCHAR(50),
    Date_of_Position      DATE           NOT NULL,
    AuM                   NUMBER(18, 2),
    Relationship_Manager  VARCHAR(100),
    BP_Domicile           VARCHAR(100),
    BP_Country            VARCHAR(100),
    Business_Unit         VARCHAR(100),
    PRIMARY KEY (CustomerID, Date_of_Position)
);

-- Comments table (append-only log)
CREATE TABLE IF NOT EXISTS CRM_DB.PUBLIC.COMMENTS (
    CustomerID        VARCHAR(50)    NOT NULL,
    Date_of_Comment   TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP(),
    Comment           TEXT,
    Author            VARCHAR(100),
    PRIMARY KEY (CustomerID, Date_of_Comment)
);

-- (Optional) Load initial data from the CSV demo files
-- COPY INTO CRM_DB.PUBLIC.CUSTOMERS
--   FROM @my_stage/customers.csv
--   FILE_FORMAT = (TYPE = 'CSV' FIELD_OPTIONALLY_ENCLOSED_BY = '"' SKIP_HEADER = 1);
```

### Step 4 — Migrate `data_loader.py` to Snowflake (3 steps)

Open `utils/data_loader.py`. Every function has a `# SNOWFLAKE:` comment block showing the exact SQL replacement. Here is a summary:

#### Option A — Streamlit native connector (recommended for Streamlit Cloud)

```python
import streamlit as st

# In app.py, replace the _load_customers() call with:
conn = st.connection("snowflake")
customers_df = conn.query("SELECT * FROM CRM_DB.PUBLIC.CUSTOMERS")
```

The native connector uses `.streamlit/secrets.toml` automatically and caches results with `@st.cache_data`.

#### Option B — snowflake-connector-python directly

```python
import snowflake.connector
import pandas as pd

conn = snowflake.connector.connect(
    account   = st.secrets["snowflake"]["account"],
    user      = st.secrets["snowflake"]["user"],
    password  = st.secrets["snowflake"]["password"],
    warehouse = st.secrets["snowflake"]["warehouse"],
    database  = st.secrets["snowflake"]["database"],
    schema    = st.secrets["snowflake"]["schema"],
)

# Pass this conn object to every data_loader function:
customers_df = load_customers(conn=conn)
comments_df  = load_comments(conn=conn)
save_comment("C001", "My note", "Alice", conn=conn)
```

The `conn` parameter on every `data_loader` function is already wired — switching from CSV to Snowflake is a one-liner.

#### Option C — SQLAlchemy engine (useful with pandas `read_sql`)

```python
from sqlalchemy import create_engine
from snowflake.sqlalchemy import URL

engine = create_engine(URL(
    account   = "...",
    user      = "...",
    password  = "...",
    database  = "CRM_DB",
    schema    = "PUBLIC",
    warehouse = "COMPUTE_WH",
    role      = "SYSADMIN",
))

customers_df = pd.read_sql("SELECT * FROM CUSTOMERS", engine)
```

---

## Theming — Reusing in a New Project

The theming system lives in two files that are fully self-contained:

| File | Purpose |
|---|---|
| `.streamlit/config.toml` | Streamlit chrome palette (sidebar, buttons, header) |
| `utils/theme.py` | Design tokens dictionary + CSS injector for custom components |

### Steps to reuse in another Streamlit project

1. Copy `.streamlit/config.toml` and `utils/theme.py` into the new project.
2. Edit the hex values in the `THEME` dict inside `theme.py`.
3. Mirror the key colours in `config.toml` (`primaryColor`, `backgroundColor`, etc.).
4. Add two lines at the top of your `app.py`:

```python
from utils.theme import THEME, apply_theme
apply_theme()
```

5. Import `THEME["chart_colors"]` inside your Plotly chart functions to keep charts consistent with the UI palette.

### Available THEME tokens

| Token | Default | Usage |
|---|---|---|
| `primary` | `#0066CC` | Buttons, links, active borders |
| `primary_light` | `#E8F0FB` | Chart area fill, focus rings |
| `primary_dark` | `#004A99` | Hover states |
| `accent` | `#00A878` | Positive delta indicators |
| `danger` | `#E63946` | Negative deltas, alerts |
| `warning` | `#F4A261` | Warning states |
| `bg` | `#FFFFFF` | Main canvas background |
| `bg_secondary` | `#F4F6F9` | Cards, sidebar widgets |
| `text` | `#1A1A2E` | Primary body text |
| `text_muted` | `#6B7280` | Labels, captions |
| `border` | `#E2E8F0` | Dividers, card outlines |
| `chart_colors` | list of 7 | Plotly color sequence |

---

## Data Model

### `customers.csv` / `CUSTOMERS` table

One row per (CustomerID, Date_of_Position) snapshot. Multiple rows per customer enable timeline charting.

| Column | Type | Description |
|---|---|---|
| CustomerID | string | Unique customer identifier |
| BP_ID | string | Business Partner ID |
| Customer_Type | string | Private / Institutional / Corporate |
| Legal_Status | string | Active / Inactive / Pending |
| Date_of_Position | date | Reporting date for this snapshot |
| AuM | float | Assets under Management (USD) |
| Relationship_Manager | string | Assigned RM name |
| BP_Domicile | string | City of domicile |
| BP_Country | string | Country of domicile |
| Business_Unit | string | Internal business unit |

### `comments.csv` / `COMMENTS` table

Append-only log of notes added per customer.

| Column | Type | Description |
|---|---|---|
| CustomerID | string | Links to CUSTOMERS |
| Date_of_Comment | datetime | Timestamp of the comment |
| Comment | text | Free-text note |
| Author | string | Name of person who wrote it |
