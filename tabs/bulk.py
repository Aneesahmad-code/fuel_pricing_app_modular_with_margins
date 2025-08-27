
import streamlit as st
import pandas as pd
from utils.state import get_rules, get_period_rebates
from utils.pricing import compute_gross_amount, compute_discount_percent, lookup_supplier_price
from utils.period_rebates import compute_period_credits_bulk, parse_effective_date, allocate_monthly_credits_to_transactions

def render_bulk_tab():
    st.subheader("Bulk Transaction Processing")

    customers = list(st.session_state["customers"].keys())
    customer = st.selectbox(
        "Customer (bulk)",
        customers,
        index=0 if customers else None,
        key="bulk_customer_w"
    )
    current_profile = st.session_state["customers"].get(customer, None)

    profile_options_all = sorted(get_rules()["profile_name"].dropna().unique().tolist())
    default_idx = profile_options_all.index(current_profile) if current_profile in profile_options_all else 0
    profile_override = st.selectbox(
        "Profile to use (bulk)",
        profile_options_all,
        index=default_idx,
        key="bulk_profile_w"
    )
    price_basis_bulk = st.radio(
        "Price basis for bulk",
        ["Retail price", "Base price"],
        index=0,
        key="bulk_basis_w"
    )

    st.write("Required columns:")
    st.code(
        "prod_group, product, acquiring_country, card_brand, card_bin, "
        "location_group, location, qty, unit_price, effective_date",
        language="text"
    )

    bulk_file = st.file_uploader(
        "Upload transactions CSV (up to ~10k rows)",
        type=["csv"],
        key="bulk_csv"
    )

    cached = st.session_state.get("bulk_results", None)
    if cached is not None and len(cached) > 0:
        st.info(
            f"Cached bulk results: {len(cached):,} rows • "
            f"Customer='{st.session_state.get('bulk_customer_cached','?')}', "
            f"Basis='{st.session_state.get('bulk_basis_cached','Retail price')}'"
        )

    if bulk_file is not None:
        bulk_file.seek(0)
        preview_trx = pd.read_csv(bulk_file, nrows=10)
        st.write("Preview:")
        st.dataframe(preview_trx, use_container_width=True)

        if st.button("🚀 Process Bulk Transactions"):
            bulk_file.seek(0)
            tx_df = pd.read_csv(bulk_file)

            required_cols = ["prod_group","product","acquiring_country","card_brand",
                             "card_bin","location_group","location","qty","unit_price","effective_date"]
            missing_tx = [c for c in required_cols if c not in tx_df.columns]
            if missing_tx:
                st.error(f"Missing transaction columns: {missing_tx}")
            else:
                def _norm_str(s):
                    if pd.isna(s): return None
                    if isinstance(s, str):
                        s = s.strip()
                        return s if s != "" else None
                    return s

                for c in required_cols:
                    if c in ["qty","unit_price","effective_date"]: continue
                    tx_df[c] = tx_df[c].apply(_norm_str)
                tx_df["qty"] = pd.to_numeric(tx_df["qty"], errors="coerce").fillna(0.0)
                tx_df["unit_price"] = pd.to_numeric(tx_df["unit_price"], errors="coerce").fillna(0.0)

                prof_rules = get_rules()[get_rules()["profile_name"]==profile_override].copy()
                if prof_rules.empty:
                    st.warning("No rules found for the selected profile.")
                else:
                    results = []
                    rule_usage = {}

                    for _, r in tx_df.iterrows():
                        trx = {
                            "prod_group": r["prod_group"],
                            "product": r["product"],
                            "acquiring_country": r["acquiring_country"],
                            "card_brand": r["card_brand"],
                            "card_bin": r["card_bin"],
                            "location_group": r["location_group"],
                            "location": r["location"],
                            "qty": float(r["qty"]),
                        }
                        gross, used_unit = compute_gross_amount(
                            price_basis_bulk,
                            float(r["qty"]),
                            float(r["unit_price"]),
                            r["product"],
                            customer
                        )
                        pct, matched_df, _ = compute_discount_percent(prof_rules, trx)
                        disc_amt = gross * (pct/100.0)
                        net = gross - disc_amt

                        for _, mr in matched_df.iterrows():
                            rid = mr.get("rebate_description", "Unnamed Rule")
                            rule_usage[rid] = rule_usage.get(rid, 0) + 1

                        # Margin base fields
                        supplier_unit = lookup_supplier_price(r["product"])
                        cogs = float(r["qty"]) * float(supplier_unit)
                        revenue_before = net  # after transaction-time discount
                        margin_before = revenue_before - cogs

                        results.append({
                            "effective_date": r["effective_date"],
                            "product": r["product"],
                            "qty": float(r["qty"]),
                            "unit_price_tx": float(r["unit_price"]),
                            "price_basis": price_basis_bulk,
                            "unit_price_used": float(used_unit),
                            "gross": float(gross),
                            "discount_pct": float(pct),
                            "discount_amount": float(disc_amt),
                            "net": float(net),
                            "revenue_before_period": float(revenue_before),
                            "supplier_cost_unit": float(supplier_unit),
                            "cogs": float(cogs),
                            "margin_before_period": float(margin_before),
                            "prod_group": r["prod_group"],
                            "acquiring_country": r["acquiring_country"],
                            "card_brand": r["card_brand"],
                            "card_bin": r["card_bin"],
                            "location_group": r["location_group"],
                            "location": r["location"],
                        })

                    res_df = pd.DataFrame(results)

                    st.session_state["bulk_results"] = res_df
                    st.session_state["bulk_customer_cached"] = customer
                    st.session_state["bulk_basis_cached"] = price_basis_bulk

                    total_gross = res_df["gross"].sum()
                    total_discount = res_df["discount_amount"].sum()
                    total_revenue = res_df["revenue_before_period"].sum()
                    total_cogs = res_df["cogs"].sum()
                    total_margin_before = res_df["margin_before_period"].sum()
                    weighted_avg_pct = (total_discount/total_gross*100.0) if total_gross>0 else 0.0
                    margin_pct_before = (total_margin_before/total_revenue*100.0) if total_revenue>0 else 0.0

                    c1,c2,c3,c4,c5,c6 = st.columns(6)
                    c1.metric("Transactions", f"{len(res_df):,}")
                    c2.metric("Total Gross", f"{total_gross:,.2f}")
                    c3.metric("Total Discount", f"{total_discount:,.2f}")
                    c4.metric("Weighted Avg Discount %", f"{weighted_avg_pct:.3f}%")
                    c5.metric("Total COGS", f"{total_cogs:,.2f}")
                    c6.metric("Margin % (before bonus)", f"{margin_pct_before:.2f}%")

                    st.write("Per-transaction results incl. margins (first 1,000 rows shown):")
                    st.dataframe(res_df.head(1000), use_container_width=True)

                    if rule_usage:
                        top_rules = sorted(rule_usage.items(), key=lambda x: x[1], reverse=True)[:5]
                        st.subheader("Top 5 Rebate Rules by Times Used")
                        st.dataframe(pd.DataFrame(top_rules, columns=["Rule","Times Used"]), use_container_width=True)

                    st.download_button(
                        "⬇️ Download results (CSV)",
                        data=res_df.to_csv(index=False).encode("utf-8"),
                        file_name="bulk_results.csv",
                        mime="text/csv"
                    )

    st.write("---")
    st.subheader("📆 Calculate Bonus (Monthly)")
    st.caption("Aggregates monthly quantities and creates **credit** rows when thresholds are met. Also allocates credits back to transactions to show post-credit margins.")
    allocation_method = st.selectbox("Allocation method for credits", ["qty","revenue"], index=0,
                                     help="How to spread monthly credits across the month's transactions within the scope.")
    if st.button("Calculate & Allocate Bonus Rebates Now"):
        cached_df = st.session_state.get("bulk_results", None)
        if cached_df is None or len(cached_df) == 0:
            st.warning("No processed bulk results available. Click 'Process Bulk Transactions' first.")
        else:
            if get_period_rebates().empty:
                st.warning("No period rebate rules found. Add one in the Pricing Profiles tab.")
            else:
                credits_df = compute_period_credits_bulk(
                    customer=st.session_state.get("bulk_customer_cached", ""),
                    price_basis=st.session_state.get("bulk_basis_cached", "Retail price"),
                    tx_rows=cached_df[["effective_date","product","qty","unit_price_used"]].copy()
                )
                dbg = cached_df.copy()
                dbg["eff_dt"] = dbg["effective_date"].apply(parse_effective_date)
                dbg = dbg[~dbg["eff_dt"].isna()]
                dbg["month"] = dbg["eff_dt"].dt.strftime("%Y-%m")
                st.write("Parsed month distribution (after date parsing):")
                st.dataframe(dbg.groupby("month", as_index=False)["qty"].sum().rename(columns={"qty":"total_qty"}))

                if credits_df.empty:
                    st.info("No credits computed. Check effective_date format, thresholds, and rules match.")
                else:
                    st.success(f"Computed {len(credits_df)} credit rows.")
                    st.dataframe(credits_df, use_container_width=True)

                    # Allocate credits back to cached transactions (uses revenue_before_period/cogs if present)
                    allocated_df = allocate_monthly_credits_to_transactions(cached_df, credits_df, method=allocation_method)
                    total_rev_after = allocated_df["revenue_after_period"].sum()
                    total_margin_after = allocated_df["margin_after_period"].sum()
                    credits_total = allocated_df["period_credit_alloc"].sum()
                    margin_pct_after = (total_margin_after/total_rev_after*100.0) if total_rev_after>0 else 0.0

                    c1, c2, c3 = st.columns(3)
                    c1.metric("Allocated Credits (total)", f"{credits_total:,.2f}")
                    c2.metric("Margin % (after Bonus)", f"{margin_pct_after:.2f}%")
                    c3.metric("Net Margin After", f"{total_margin_after:,.2f}")

                    st.write("Per-transaction after allocation (first 1,000 rows):")
                    st.dataframe(allocated_df.head(1000), use_container_width=True)

                    st.download_button(
                        "⬇️ Download after-credit results (CSV)",
                        data=allocated_df.to_csv(index=False).encode("utf-8"),
                        file_name="bulk_results_after_credits.csv",
                        mime="text/csv"
                    )
