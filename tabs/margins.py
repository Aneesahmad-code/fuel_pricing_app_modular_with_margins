
import streamlit as st
import pandas as pd
from utils.state import get_period_rebates
from utils.period_rebates import compute_period_credits_bulk, allocate_monthly_credits_to_transactions

def render_margins_tab():
    st.subheader("💹 Margin Analysis (by month & product)")

    cached_df = st.session_state.get("bulk_results", None)
    if cached_df is None or len(cached_df) == 0:
        st.info("No bulk results found. Please process transactions in the '📦 Bulk Processing' tab first.")
        return

    customer = st.session_state.get("bulk_customer_cached","")
    basis = st.session_state.get("bulk_basis_cached","Retail price")

    st.caption(f"Using cached results for customer **{customer}** with basis **{basis}**.")
    allocation_method = st.selectbox("Allocation method for credits", ["qty","revenue"], index=0)

    if get_period_rebates().empty:
        st.warning("No period rebate rules found. Add them in the Pricing Profiles tab.")
        df_after = cached_df.copy()
        df_after["period_credit_alloc"] = 0.0
        df_after["revenue_after_period"] = df_after.get("revenue_before_period", df_after["net"])
        df_after["margin_after_period"] = df_after["revenue_after_period"] - df_after["cogs"]
    else:
        credits_df = compute_period_credits_bulk(
            customer=customer,
            price_basis=basis,
            tx_rows=cached_df[["effective_date","product","qty","unit_price_used"]].copy()
        )
        if credits_df.empty:
            st.info("No credits computed for the cached data. Showing margin before period only.")
            df_after = cached_df.copy()
            df_after["period_credit_alloc"] = 0.0
            df_after["revenue_after_period"] = df_after.get("revenue_before_period", df_after["net"])
            df_after["margin_after_period"] = df_after["revenue_after_period"] - df_after["cogs"]
        else:
            st.success(f"Computed {len(credits_df)} monthly credit rows for allocation.")
            st.dataframe(credits_df, use_container_width=True)
            df_after = allocate_monthly_credits_to_transactions(cached_df, credits_df, method=allocation_method)

    # Summaries
    by_month = df_after.copy()
    by_month["month"] = pd.to_datetime(by_month["effective_date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m")
    by_month = by_month.groupby("month", as_index=False).agg(
        transactions=("qty","count"),
        qty=("qty","sum"),
        revenue_before=("revenue_before_period","sum"),
        credits=("period_credit_alloc","sum"),
        revenue_after=("revenue_after_period","sum"),
        cogs=("cogs","sum"),
        margin_before=("margin_before_period","sum"),
        margin_after=("margin_after_period","sum"),
    )
    by_month["margin_pct_after"] = by_month.apply(
        lambda r: (r["margin_after"]/r["revenue_after"]*100.0) if r["revenue_after"]>0 else 0.0, axis=1
    )

    by_product = df_after.groupby("product", as_index=False).agg(
        transactions=("qty","count"),
        qty=("qty","sum"),
        revenue_before=("revenue_before_period","sum"),
        credits=("period_credit_alloc","sum"),
        revenue_after=("revenue_after_period","sum"),
        cogs=("cogs","sum"),
        margin_before=("margin_before_period","sum"),
        margin_after=("margin_after_period","sum"),
    )
    by_product["margin_pct_after"] = by_product.apply(
        lambda r: (r["margin_after"]/r["revenue_after"]*100.0) if r["revenue_after"]>0 else 0.0, axis=1
    )

    st.subheader("Summary by Month")
    st.dataframe(by_month, use_container_width=True)

    st.subheader("Summary by Product")
    st.dataframe(by_product, use_container_width=True)

    st.subheader("Per-transaction (first 1,000 rows)")
    st.dataframe(df_after.head(1000), use_container_width=True)

    st.download_button(
        "⬇️ Download Per-transaction After-credit (CSV)",
        data=df_after.to_csv(index=False).encode("utf-8"),
        file_name="margin_after_credit_transactions.csv",
        mime="text/csv"
    )
    st.download_button(
        "⬇️ Download Summary by Month (CSV)",
        data=by_month.to_csv(index=False).encode("utf-8"),
        file_name="margin_summary_by_month.csv",
        mime="text/csv"
    )
    st.download_button(
        "⬇️ Download Summary by Product (CSV)",
        data=by_product.to_csv(index=False).encode("utf-8"),
        file_name="margin_summary_by_product.csv",
        mime="text/csv"
    )
