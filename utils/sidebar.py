
import streamlit as st
import pandas as pd
from datetime import datetime
from .state import PROFILE_COLS, get_rules, set_rules, set_last_upload_info
from .state import get_rules as _get_rules
from .state import get_period_rebates, set_period_rebates, PERIOD_REBATE_COLS
from .pricing import normalize_rule_row
from .period_rebates import normalize_period_rebate_row

def render_sidebar():
    with st.sidebar:
        st.header("Discount Rules (Pricing Profiles)")
        st.write("Upload CSV to overwrite rules. Required columns:")
        st.code(", ".join(PROFILE_COLS), language="text")

        uploaded = st.file_uploader("Upload rules CSV", type=["csv"], key="profiles_csv")
        if uploaded is not None:
            st.caption(f"Selected: {uploaded.name}")
            try:
                uploaded.seek(0)
                _preview = pd.read_csv(uploaded, nrows=10)
                if "min_qty" not in _preview.columns:
                    st.info("Note: No 'min_qty' column found; treated as blank (no threshold).")
                st.dataframe(_preview)
            except Exception as e:
                st.warning(f"Preview error: {e}")

            if st.button("📥 Load rules CSV"):
                try:
                    uploaded.seek(0)
                    df_raw = pd.read_csv(uploaded, dtype=str)
                    if "min_qty" not in df_raw.columns:
                        df_raw["min_qty"] = None
                    missing = [c for c in PROFILE_COLS if c not in df_raw.columns]
                    if missing:
                        st.error(f"Missing columns: {missing}")
                    else:
                        df_norm = df_raw[PROFILE_COLS].apply(normalize_rule_row, axis=1)
                        set_rules(df_norm)
                        profiles_now = set(_get_rules()["profile_name"].dropna().unique().tolist())
                        for cust, prof in list(st.session_state["customers"].items()):
                            if prof not in profiles_now and profiles_now:
                                st.session_state["customers"][cust] = sorted(profiles_now)[0]
                        set_last_upload_info({
                            "when": datetime.now().isoformat(timespec="seconds"),
                            "rows": len(df_norm),
                            "profiles": sorted(list(profiles_now)),
                        })
                        st.success(f"✅ Loaded {len(df_norm)} rules.")
                except Exception as e:
                    st.error(f"Failed to read: {e}")

        st.download_button(
            "Download current rules CSV",
            data=get_rules().to_csv(index=False).encode("utf-8"),
            file_name="pricing_profiles.csv",
            mime="text/csv"
        )

        st.divider()
        st.header("Customers ↔ Profiles")
        cust_name = st.text_input("Add/Update Customer", value="ACME Logistics")
        profile_options = sorted(get_rules()["profile_name"].dropna().unique().tolist())
        sel_profile = st.selectbox("Attach Profile", profile_options, index=0 if profile_options else None)
        if st.button("Save Mapping"):
            st.session_state["customers"][cust_name] = sel_profile
            st.success(f"Mapped '{cust_name}' → '{sel_profile}'")
        if st.session_state["customers"]:
            st.dataframe(pd.DataFrame([{"customer":k,"profile":v} for k,v in st.session_state["customers"].items()]))
