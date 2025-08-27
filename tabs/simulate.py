
import streamlit as st
import pandas as pd
from datetime import datetime
from utils.state import get_rules
from utils.pricing import compute_gross_amount, compute_discount_percent, row_match_breakdown, format_pct
from utils.period_rebates import compute_period_credits_single

def render_simulation_tab():
    st.subheader("Run a Transaction Simulation")
    left, right = st.columns([1,1])

    with left:
        customers = list(st.session_state["customers"].keys())
        customer = st.selectbox("Customer", customers, index=0 if customers else None)
        current_profile = st.session_state["customers"].get(customer, None)
        profile_options_all = sorted(get_rules()["profile_name"].dropna().unique().tolist())
        default_idx = profile_options_all.index(current_profile) if current_profile in profile_options_all else 0
        profile_override = st.selectbox("Profile to use", profile_options_all, index=default_idx)

        st.write("Transaction Inputs")
        t1,t2,t3 = st.columns(3)
        with t1:
            prod_group = st.text_input("Product group", value="All fuels")
            product = st.text_input("Product", value="E5")
            acquiring_country = st.text_input("Acquiring country", value="DE")
        with t2:
            card_brand = st.text_input("Card Brand", value="")
            card_bin = st.text_input("Card BIN", value="512345")
            location_group = st.text_input("Location Group", value="AA")
        with t3:
            location = st.text_input("Location", value="")
            qty = st.number_input("Quantity (L)", min_value=0.0, value=120.0, step=1.0)
            unit_price_tx = st.number_input("Unit price (from transaction)", min_value=0.0, value=1.8, step=0.01)
        eff_date = st.date_input("Effective Date", value=datetime.today())
        price_basis = st.radio("Price basis", ["Retail price", "Base price"], index=0,
                               help="Retail: use transaction unit price. Supplier: base = supplier + fixed uplift + segment uplift.")
        prior_mtd_qty = st.number_input("Prior Month-to-Date Quantity (same customer/product scope)", min_value=0.0, value=0.0, step=1.0,
                                        help="For bonus rebate preview, enter prior quantity already accrued this month.")
        show_diag = st.checkbox("Show diagnostics", value=True)
        run = st.button("▶️ Simulate")

    with right:
        def _blankish(v):
            return None if (v is None or (isinstance(v, str) and v.strip()=="")) else v
        if run:
            prof_rules = get_rules()[get_rules()["profile_name"]==profile_override].copy()
            trx = {
                "prod_group": _blankish(prod_group),
                "product": _blankish(product),
                "acquiring_country": _blankish(acquiring_country),
                "card_brand": _blankish(card_brand),
                "card_bin": _blankish(card_bin),
                "location_group": _blankish(location_group),
                "location": _blankish(location),
                "qty": float(qty),
            }

            gross, used_unit = compute_gross_amount(price_basis, float(qty), float(unit_price_tx), _blankish(product), customer)
            total_pct, matched_df, breakdown = compute_discount_percent(prof_rules, trx)
            discount_amount = gross * (total_pct/100.0)
            net = gross - discount_amount

            st.metric("Price basis", price_basis)
            st.metric("Unit price used", f"{used_unit:,.4f}")
            st.metric("Gross Amount", f"{gross:,.2f}")
            st.metric("Discount %", format_pct(total_pct))
            st.metric("Discount Amount", f"{discount_amount:,.2f}")
            st.metric("Net Amount", f"{net:,.2f}")

            st.write("Matched Rebate Rules")
            if not matched_df.empty:
                st.dataframe(matched_df, use_container_width=True)
            else:
                st.info("No rebate rules matched.")

            month_str = f"{eff_date.year:04d}-{eff_date.month:02d}"
            pr_preview = compute_period_credits_single(
                customer=customer,
                product=_blankish(product),
                price_basis=price_basis,
                prior_mtd_qty=float(prior_mtd_qty),
                this_qty=float(qty),
                unit_price_used=float(used_unit),
                month_str=month_str
            )
            st.write("Bonus Preview (Monthly)")
            if pr_preview:
                st.dataframe(pd.DataFrame(pr_preview), use_container_width=True)
            else:
                st.info("No bonus rebate credit expected for this month with the given transactions.")

            if show_diag:
                st.write("Diagnostics")
                diag_rows = []
                for idx, r in prof_rules.iterrows():
                    checks = row_match_breakdown(r, trx)
                    diag_rows.append({
                        "idx": idx,
                        "rebate_description": r.get("rebate_description"),
                        "eval": r.get("eval"),
                        "value_percent": r.get("value_percent"),
                        "min_qty": r.get("min_qty"),
                        **checks,
                        "overall_match": all(checks.values())
                    })
                st.dataframe(pd.DataFrame(diag_rows), use_container_width=True)
