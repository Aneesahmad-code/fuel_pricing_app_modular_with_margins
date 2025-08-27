
import streamlit as st
import pandas as pd
from utils.state import get_uplifts, set_uplifts

def render_uplifts_tab():
    st.subheader("Customer Uplifts")
    st.write("Define **Fixed Uplift** and **Segment-specific Dynamic Uplift** per customer.")
    cur_df = get_uplifts()
    st.dataframe(cur_df, use_container_width=True)

    st.write("---")
    st.write("Add or update an entry")
    cu1, cu2, cu3 = st.columns(3)
    with cu1:
        cust = st.text_input("Customer", value="ACME Logistics")
    with cu2:
        fixed_up = st.number_input("Fixed uplift", value=0.10, step=0.01, format="%.4f")
    with cu3:
        seg_up = st.number_input("Segment dynamic uplift", value=0.05, step=0.01, format="%.4f")
    if st.button("💾 Save uplift"):
        df = get_uplifts().copy()
        mask = df["customer"].str.strip().str.lower() == cust.strip().lower()
        if mask.any():
            df.loc[mask, ["fixed_uplift","segment_dynamic_uplift"]] = [fixed_up, seg_up]
        else:
            df = pd.concat([df, pd.DataFrame([{"customer":cust,"fixed_uplift":fixed_up,"segment_dynamic_uplift":seg_up}])], ignore_index=True)
        set_uplifts(df)
        st.success("Uplift saved.")
