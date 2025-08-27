
import streamlit as st

from utils.state import init_state
from tabs.profiles import render_profiles_tab
from tabs.simulate import render_simulation_tab
from tabs.bulk import render_bulk_tab
from tabs.suppliers import render_suppliers_tab
from tabs.uplifts import render_uplifts_tab
from tabs.margins import render_margins_tab
from utils.sidebar import render_sidebar
from utils.state import get_last_upload_info

st.set_page_config(page_title="Fuel Card Pricing Simulator", layout="wide")
st.title("⛽ Fuel Card Pricing Simulator")
st.caption(
    "Define pricing profiles, supplier prices, customer uplifts, and period rebates. "
    "Simulate single or bulk transactions using Retail or Supplier pricing. "
    "Supports min-quantity thresholds, Add/Best-of/Override logic, diagnostics, CSV upload, and monthly rebate credits."
)

init_state()

# Sidebar (rules upload, customers ↔ profiles)
render_sidebar()

# Upload info banner
info = get_last_upload_info()
if info:
    st.success(f"Rules upload: {info['when']} • {info['rows']} rows • Profiles: {', '.join(info['profiles'])}")

# Tabs
tab_profiles, tab_sim, tab_bulk, tab_suppliers, tab_uplifts, tab_margins = st.tabs([
    "📘 Pricing Profiles", "🧪 Transaction Simulation", "📦 Bulk Processing", "🏭 Supplier Prices", "📈 Customer Uplifts", "💹 Margin Analysis"
])

with tab_profiles:
    render_profiles_tab()

with tab_sim:
    render_simulation_tab()

with tab_bulk:
    render_bulk_tab()

with tab_suppliers:
    render_suppliers_tab()

with tab_uplifts:
    render_uplifts_tab()

with tab_margins:
    render_margins_tab()

st.divider()
st.caption(
    "Notes: Leave rule fields blank to match ALL values. Card BIN uses prefix matching. "
    "Rules with min_qty apply only when transaction quantity is strictly greater than min_qty. "
    "Supplier basis uses: base unit price = Supplier Price + Fixed Uplift + Segment Dynamic Uplift. "
    "Period rebates are computed monthly and create a credit when a threshold is exceeded. "
    "Margin analysis uses Supplier Prices as COGS and allocates period credits by month & scope."
)
