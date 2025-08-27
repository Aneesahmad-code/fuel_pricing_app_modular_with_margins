
from typing import Dict, Any, List, Tuple, Optional
import pandas as pd
from .state import get_suppliers, get_uplifts, EVAL_CHOICES

def _blankish_to_none(v):
    if v is None: return None
    if isinstance(v, float) and (pd.isna(v) or v != v): return None
    if isinstance(v, str) and v.strip() == "": return None
    return v

def _strip_or_none(v):
    v = _blankish_to_none(v)
    if isinstance(v, str): return v.strip()
    return v

def _parse_min_qty(v):
    v = _strip_or_none(v)
    if v is None: return None
    try: return float(v)
    except: return None

def normalize_rule_row(row: pd.Series) -> pd.Series:
    row = row.copy()
    for c in ["profile_name","rebate_description","prod_group","product","acquiring_country",
              "card_brand","card_bin","location_group","location","eval"]:
        row[c] = _strip_or_none(row.get(c))
    row["min_qty"] = _parse_min_qty(row.get("min_qty"))
    ev = (row.get("eval") or "Add")
    if ev not in EVAL_CHOICES: ev = "Add"
    row["eval"] = ev
    try:
        vp = row.get("value_percent", 0)
        if isinstance(vp, str): vp = vp.replace("%","").strip()
        row["value_percent"] = float(vp or 0)
    except: row["value_percent"] = 0.0
    return row

def bin_matches(rule_bin: str, trx_bin: str) -> bool:
    if rule_bin is None: return True
    if trx_bin is None: return False
    return str(trx_bin).startswith(str(rule_bin))

def field_matches(rule_val, trx_val) -> bool:
    rule_val = _blankish_to_none(rule_val)
    trx_val = _blankish_to_none(trx_val)
    if rule_val is None: return True
    if trx_val is None: return False
    return str(rule_val).strip().lower() == str(trx_val).strip().lower()

def volume_ok(rule_min_qty, trx_qty) -> bool:
    if rule_min_qty is None: return True
    try: return float(trx_qty) > float(rule_min_qty)
    except: return False

def row_match_breakdown(rule: pd.Series, trx: Dict[str, Any]) -> Dict[str, bool]:
    return {
        "prod_group": field_matches(rule.get("prod_group"), trx.get("prod_group")),
        "product": field_matches(rule.get("product"), trx.get("product")),
        "acquiring_country": field_matches(rule.get("acquiring_country"), trx.get("acquiring_country")),
        "card_brand": field_matches(rule.get("card_brand"), trx.get("card_brand")),
        "card_bin": bin_matches(rule.get("card_bin"), trx.get("card_bin")),
        "location_group": field_matches(rule.get("location_group"), trx.get("location_group")),
        "location": field_matches(rule.get("location"), trx.get("location")),
        "min_qty_ok": volume_ok(rule.get("min_qty"), trx.get("qty")),
    }

def row_matches_rule(rule: pd.Series, trx: Dict[str, Any]) -> bool:
    bd = row_match_breakdown(rule, trx)
    return all(bd.values())

def compute_discount_and_applied(
    rules: pd.DataFrame, trx: Dict[str, Any]
) -> Tuple[float, pd.DataFrame, Dict[str, float], List[int]]:
    if rules.empty: 
        return 0.0, rules, {"Add":0.0,"Best of":0.0,"Best of Override":0.0}, []
    matched_rows = []
    for idx, r in rules.iterrows():
        if row_matches_rule(r, trx):
            rr = r.copy()
            rr["_orig_idx"] = idx
            matched_rows.append(rr)
    if not matched_rows:
        return 0.0, pd.DataFrame(columns=list(rules.columns)+["_orig_idx"]), \
               {"Add":0.0,"Best of":0.0,"Best of Override":0.0}, []
    matched_df = pd.DataFrame(matched_rows)
    applied_indices: List[int] = []

    add_mask = matched_df["eval"]=="Add"
    add_sum = matched_df.loc[add_mask,"value_percent"].sum()
    applied_indices += matched_df.loc[add_mask,"_orig_idx"].tolist()

    best_mask = matched_df["eval"]=="Best of"
    bestof_max = 0.0
    if best_mask.any():
        best_idx = matched_df.loc[best_mask,"value_percent"].astype(float).idxmax()
        bestof_max = float(matched_df.loc[best_idx,"value_percent"])
        applied_indices.append(int(matched_df.loc[best_idx,"_orig_idx"]))

    ov_mask = matched_df["eval"]=="Best of Override"
    override_max = 0.0
    if ov_mask.any():
        ov_idx = matched_df.loc[ov_mask,"value_percent"].astype(float).idxmax()
        override_max = float(matched_df.loc[ov_idx,"value_percent"])
        applied_indices = [int(matched_df.loc[ov_idx,"_orig_idx"])]

    if override_max > 0:
        total = override_max
        breakdown = {"Add":0.0,"Best of":0.0,"Best of Override":override_max}
    else:
        total = float(add_sum + bestof_max)
        breakdown = {"Add":float(add_sum),"Best of":float(bestof_max),"Best of Override":0.0}
    return float(round(total,6)), matched_df, breakdown, applied_indices

def compute_discount_percent(rules: pd.DataFrame, trx: Dict[str, Any]):
    pct, matched_df, breakdown, _ = compute_discount_and_applied(rules, trx)
    return pct, matched_df, breakdown

def format_pct(x): return f"{x:.3f}%"

# ---------------- Supplier price / cost helpers ----------------
def lookup_supplier_price(product: Optional[str]) -> float:
    df = get_suppliers()
    if product is None: return 0.0
    try:
        row = df[df["product"].str.strip().str.lower() == str(product).strip().lower()]
        if row.empty: 
            row = df[df["product"].str.strip().str.lower() == "ff all fuels"]
            if row.empty: return 0.0
        return float(row.iloc[0]["supplier_price"])
    except:
        return 0.0

def lookup_customer_uplifts(customer: str):
    df = get_uplifts()
    try:
        row = df[df["customer"].str.strip().str.lower() == str(customer).strip().lower()]
        if row.empty: return 0.0, 0.0
        return float(row.iloc[0]["fixed_uplift"]), float(row.iloc[0]["segment_dynamic_uplift"])
    except:
        return 0.0, 0.0

def compute_unit_price_by_basis(price_basis: str, unit_price_tx: float, product: Optional[str], customer: str) -> float:
    if price_basis == "Retail price":
        return unit_price_tx
    sup = lookup_supplier_price(product)
    f_upl, seg_upl = lookup_customer_uplifts(customer)
    return sup + f_upl + seg_upl

def compute_gross_amount(price_basis: str, qty: float, unit_price_tx: float, product: Optional[str], customer: str):
    unit_used = compute_unit_price_by_basis(price_basis, unit_price_tx, product, customer)
    return qty * unit_used, unit_used
