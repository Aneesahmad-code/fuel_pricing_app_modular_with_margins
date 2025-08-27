
import streamlit as st
import pandas as pd
from utils.state import get_rules, set_rules, EVAL_CHOICES
from utils.state import get_period_rebates, set_period_rebates, PERIOD_REBATE_COLS
from utils.pricing import normalize_rule_row
from utils.period_rebates import normalize_period_rebate_row

def _parse_min_qty(val: str):
    try:
        if val is None or val.strip()=="": return None
        return float(val)
    except:
        return None

def render_profiles_tab():
    st.subheader("Manage Pricing Profiles & Bonuses")
    with st.form("add_rule_form", clear_on_submit=True):
        profile_name = st.selectbox(
            "Profile Name",
            sorted(get_rules()["profile_name"].dropna().unique().tolist() + ["New Profile"]),
            index=0
        )
        if profile_name == "New Profile":
            profile_name = st.text_input("New Profile Name", value="Price Profile X")
        rebate_description = st.text_input("Rebate description", value="New rebate")
        c1,c2,c3 = st.columns(3)
        with c1:
            prod_group = st.text_input("Product group (optional)")
            product = st.text_input("Product (optional)")
            acquiring_country = st.text_input("Acquiring country (e.g., RO)", value="")
        with c2:
            card_brand = st.text_input("Card Brand (optional)")
            card_bin = st.text_input("Card BIN prefix (optional)")
            location_group = st.text_input("Location Group (optional)")
        with c3:
            location = st.text_input("Location (optional)")
            min_qty_txt = st.text_input("Minimum Quantity to qualify (blank = none)", value="")
            eval_choice = st.selectbox("Evaluation", EVAL_CHOICES, index=0)
            value_percent = st.number_input("Value (% discount)", min_value=0.0, max_value=100.0, value=1.0, step=0.1)
        submitted = st.form_submit_button("➕ Add rule")
    if submitted:
        min_qty_val = _parse_min_qty(min_qty_txt)
        new_row = pd.Series({
            "profile_name": profile_name,
            "rebate_description": rebate_description,
            "prod_group": prod_group or None,
            "product": product or None,
            "acquiring_country": acquiring_country or None,
            "card_brand": card_brand or None,
            "card_bin": card_bin or None,
            "location_group": location_group or None,
            "location": location or None,
            "min_qty": min_qty_val,
            "eval": eval_choice,
            "value_percent": value_percent,
        })
        new_row = normalize_rule_row(new_row)
        set_rules(pd.concat([get_rules(), pd.DataFrame([new_row])], ignore_index=True))
        st.success("Rule added.")

    st.write("Current rules")
    st.dataframe(get_rules(), use_container_width=True)

    st.write("---")
    st.subheader("Bonuses")
    st.caption("Define monthly aggregated thresholds that create a **credit transaction** when met.")
    pr = get_period_rebates()
    st.dataframe(pr, use_container_width=True)

    with st.form("add_period_rebate", clear_on_submit=True):
        cpr1, cpr2, cpr3, cpr4, cpr5 = st.columns(5)
        with cpr1:
            pr_customer = st.text_input("Customer", value="ACME Logistics")
        with cpr2:
            pr_product = st.text_input("Product (blank = all products)", value="")
        with cpr3:
            pr_period = st.selectbox("Period", ["Monthly"], index=0)
        with cpr4:
            pr_threshold = st.number_input("Threshold Qty", min_value=0.0, value=1000.0, step=10.0)
        with cpr5:
            pr_pct = st.number_input("Bonus %", min_value=0.0, max_value=100.0, value=1.0, step=0.1)
        pr_submit = st.form_submit_button("➕ Add Bonus")
    if pr_submit:
        newr = pd.Series({
            "customer": pr_customer,
            "product": pr_product,
            "period": pr_period,
            "threshold_qty": pr_threshold,
            "bonus_percent": pr_pct
        })
        newr = normalize_period_rebate_row(newr)
        set_period_rebates(pd.concat([get_period_rebates(), pd.DataFrame([newr])], ignore_index=True))
        st.success("Period rebate added.")

    with st.expander("Upload/Download Period Rebates (CSV)"):
        up_pr = st.file_uploader("Upload period rebates CSV", type=["csv"], key="period_rebates_csv")
        if up_pr is not None:
            try:
                up_pr.seek(0)
                dfpr_raw = pd.read_csv(up_pr, dtype=str)
                missing = [c for c in PERIOD_REBATE_COLS if c not in dfpr_raw.columns]
                if missing:
                    st.error(f"Missing columns: {missing}")
                else:
                    dfpr_norm = dfpr_raw[PERIOD_REBATE_COLS].apply(normalize_period_rebate_row, axis=1)
                    set_period_rebates(dfpr_norm)
                    st.success(f"Loaded {len(dfpr_norm)} period rebate rows.")
            except Exception as e:
                st.error(f"Failed to read CSV: {e}")

        st.download_button(
            "Download current period rebates",
            data=get_period_rebates().to_csv(index=False).encode("utf-8"),
            file_name="period_rebates.csv",
            mime="text/csv"
        )
