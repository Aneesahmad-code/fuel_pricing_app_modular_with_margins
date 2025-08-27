
import streamlit as st
import pandas as pd
from utils.state import get_suppliers, set_suppliers, SUPPLIER_COLS

def render_suppliers_tab():
    st.subheader("Supplier Base Prices")
    st.write("Upload CSV to set **supplier_price** per **product**.")
    st.code(", ".join(SUPPLIER_COLS), language="text")

    up = st.file_uploader("Upload supplier prices CSV", type=["csv"], key="supplier_csv")
    if up is not None:
        up.seek(0)
        pv = pd.read_csv(up, nrows=10)
        st.write("Preview:")
        st.dataframe(pv)
        if st.button("📥 Load supplier prices"):
            up.seek(0)
            df = pd.read_csv(up)
            missing = [c for c in SUPPLIER_COLS if c not in df.columns]
            if missing:
                st.error(f"Missing columns: {missing}")
            else:
                df["product"] = df["product"].astype(str).str.strip()
                df["supplier_price"] = pd.to_numeric(df["supplier_price"], errors="coerce").fillna(0.0)
                set_suppliers(df[SUPPLIER_COLS])
                st.success(f"Loaded {len(df)} supplier price rows.")
    st.download_button(
        "Download current supplier prices",
        data=get_suppliers().to_csv(index=False).encode("utf-8"),
        file_name="supplier_prices.csv",
        mime="text/csv"
    )
    st.write("Current supplier prices")
    st.dataframe(get_suppliers(), use_container_width=True)
