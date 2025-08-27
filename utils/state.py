
import streamlit as st
import pandas as pd
from datetime import datetime

PROFILE_COLS = [
    "profile_name","rebate_description","prod_group","product","acquiring_country",
    "card_brand","card_bin","location_group","location","min_qty","eval","value_percent"
]
EVAL_CHOICES = ["Add","Best of","Best of Override"]

SUPPLIER_COLS = ["product", "supplier_price"]
UPLIFT_COLS = ["customer", "fixed_uplift", "segment_dynamic_uplift"]

PERIOD_REBATE_COLS = ["customer","product","period","threshold_qty","rebate_percent"]

DEFAULT_RULES = pd.DataFrame([
    {
        "profile_name": "Price Profile 1",
        "rebate_description": "1 - std fuel discount",
        "prod_group":"All fuels","product":None,"acquiring_country":"DE","card_brand":None,"card_bin":None,
        "location_group":None,"location":None,"min_qty":None,"eval":"Add","value_percent":2.0
    },
    {
        "profile_name": "Price Profile 1",
        "rebate_description": "2 - std fuel discount",
        "prod_group":"All fuels","product":"E5","acquiring_country":"DE","card_brand":"OMV","card_bin":None,
        "location_group":None,"location":None,"min_qty":None,"eval":"Add","value_percent":2.0
    },
    {
        "profile_name": "Price Profile 1",
        "rebate_description": "3 - std incr discount @ (qty>100)",
        "prod_group":"All fuels","product":None,"acquiring_country":"DE","card_brand":None,"card_bin":None,
        "location_group":None,"location":None,"min_qty":100.0,"eval":"Add","value_percent":2.0
    }
])[PROFILE_COLS]

DEFAULT_SUPPLIERS = pd.DataFrame([
    {"product":"E5","supplier_price":1.50},
    {"product":"E10","supplier_price":1.48},
    {"product":"Diesel A","supplier_price":1.55},
    {"product":"Diesel B","supplier_price":1.60},
    {"product":"All fuels","supplier_price":1.52},
])[SUPPLIER_COLS]

DEFAULT_UPLIFTS = pd.DataFrame([
    {"customer":"ACME Logistics","fixed_uplift":0.10,"segment_dynamic_uplift":0.05}
])[UPLIFT_COLS]

DEFAULT_PERIOD_REBATES = pd.DataFrame([
    {"customer":"ACME Logistics","product":"E5","period":"Monthly","threshold_qty":1000.0,"rebate_percent":1.0},
    {"customer":"ACME Logistics","product":"",  "period":"Monthly","threshold_qty":3000.0,"rebate_percent":0.6},
])[PERIOD_REBATE_COLS]

def init_state():
    if "rules" not in st.session_state:
        st.session_state["rules"] = DEFAULT_RULES.copy()
    if "customers" not in st.session_state:
        st.session_state["customers"] = {"ACME Logistics": "Price Profile 1"}
    if "supplier_prices" not in st.session_state:
        st.session_state["supplier_prices"] = DEFAULT_SUPPLIERS.copy()
    if "uplifts" not in st.session_state:
        st.session_state["uplifts"] = DEFAULT_UPLIFTS.copy()
    if "period_rebates" not in st.session_state:
        st.session_state["period_rebates"] = DEFAULT_PERIOD_REBATES.copy()
    st.session_state.setdefault("bulk_results", None)
    st.session_state.setdefault("bulk_customer_cached", None)
    st.session_state.setdefault("bulk_basis_cached", "Retail price")

def get_rules(): return st.session_state["rules"]
def set_rules(df): st.session_state["rules"] = df.reset_index(drop=True)
def get_suppliers(): return st.session_state["supplier_prices"]
def set_suppliers(df): st.session_state["supplier_prices"] = df.reset_index(drop=True)
def get_uplifts(): return st.session_state["uplifts"]
def set_uplifts(df): st.session_state["uplifts"] = df.reset_index(drop=True)
def get_period_rebates(): return st.session_state["period_rebates"]
def set_period_rebates(df): st.session_state["period_rebates"] = df.reset_index(drop=True)

def set_last_upload_info(info): st.session_state["last_upload_info"] = info
def get_last_upload_info(): return st.session_state.get("last_upload_info")

__all__ = [
    "PROFILE_COLS","EVAL_CHOICES","SUPPLIER_COLS","UPLIFT_COLS","PERIOD_REBATE_COLS",
    "init_state","get_rules","set_rules","get_suppliers","set_suppliers",
    "get_uplifts","set_uplifts","get_period_rebates","set_period_rebates",
    "set_last_upload_info","get_last_upload_info"
]
