
from typing import Dict, Any, List, Optional
import pandas as pd
from datetime import datetime
from .state import get_period_rebates
from .pricing import _strip_or_none

def month_key(dt: datetime) -> str:
    return dt.strftime("%Y-%m")

def parse_effective_date(val):
    if val is None or (isinstance(val, float) and pd.isna(val)) or (isinstance(val, str) and val.strip() == ""):
        return None
    try:
        return pd.to_datetime(val, dayfirst=True, errors="coerce").to_pydatetime()
    except Exception:
        return None

def normalize_period_rebate_row(row: pd.Series) -> pd.Series:
    row = row.copy()
    row["customer"] = _strip_or_none(row.get("customer"))
    row["product"] = _strip_or_none(row.get("product"))
    per = _strip_or_none(row.get("period")) or "Monthly"
    row["period"] = per
    try:
        row["threshold_qty"] = float(row.get("threshold_qty") or 0.0)
    except:
        row["threshold_qty"] = 0.0
    try:
        rp = row.get("rebate_percent", 0)
        if isinstance(rp, str): rp = rp.replace("%","").strip()
        row["rebate_percent"] = float(rp or 0.0)
    except:
        row["rebate_percent"] = 0.0
    return row

def eligible_period_rules(customer: str, product: Optional[str]) -> pd.DataFrame:
    pr = get_period_rebates()
    if pr.empty: return pr
    mask_c = pr["customer"].str.strip().str.lower() == customer.strip().lower()
    if product is None or product == "":
        mask_p = (pr["product"].isna()) | (pr["product"]=="")
    else:
        mask_p = (pr["product"].str.strip().str.lower() == product.strip().lower()) | (pr["product"]=="") | (pr["product"].isna())
    return pr[mask_c & mask_p]

def compute_period_credits_single(customer: str, product: Optional[str], price_basis: str,
                                  prior_mtd_qty: float, this_qty: float, unit_price_used: float,
                                  month_str: str) -> List[Dict[str, Any]]:
    rules = eligible_period_rules(customer, product)
    if rules.empty: return []
    monthly = rules[rules["period"].str.lower()=="monthly"].copy()
    if monthly.empty: return []
    best_idx = monthly["rebate_percent"].astype(float).idxmax()
    best_row = monthly.loc[best_idx]

    threshold = float(best_row["threshold_qty"])
    pct = float(best_row["rebate_percent"])
    prod_scope = best_row.get("product") or "(all products)"

    total_qty = float(prior_mtd_qty or 0.0) + float(this_qty or 0.0)
    credits = []
    if total_qty > threshold and pct > 0:
        base_amount = total_qty * float(unit_price_used)
        credit_amt = base_amount * (pct/100.0)
        credits.append({
            "customer": customer,
            "product_scope": prod_scope,
            "period": "Monthly",
            "month": month_str,
            "threshold_qty": threshold,
            "total_qty": total_qty,
            "rebate_percent": pct,
            "credit_amount": credit_amt
        })
    return credits

def compute_period_credits_bulk(customer: str, price_basis: str, tx_rows: pd.DataFrame) -> pd.DataFrame:
    prules = get_period_rebates()
    if prules.empty or tx_rows.empty:
        return pd.DataFrame(columns=["customer","product_scope","period","month","threshold_qty","total_qty","rebate_percent","credit_amount"])

    tx_rows = tx_rows.copy()
    tx_rows["eff_dt"] = tx_rows["effective_date"].apply(parse_effective_date)
    tx_rows = tx_rows[~tx_rows["eff_dt"].isna()]
    if tx_rows.empty:
        return pd.DataFrame(columns=["customer","product_scope","period","month","threshold_qty","total_qty","rebate_percent","credit_amount"])
    tx_rows["month"] = tx_rows["eff_dt"].apply(month_key)
    tx_rows["base_amount"] = tx_rows["qty"].astype(float) * tx_rows["unit_price_used"].astype(float)

    by_month_product = tx_rows.groupby(["month","product"], as_index=False).agg(total_qty=("qty","sum"),
                                                                               base_amount=("base_amount","sum"))
    by_month_all = tx_rows.groupby(["month"], as_index=False).agg(total_qty=("qty","sum"),
                                                                  base_amount=("base_amount","sum"))

    credits: List[Dict[str, Any]] = []
    cust = customer.strip().lower()

    rules = prules[(prules["customer"].str.strip().str.lower()==cust) & (prules["period"].str.lower()=="monthly")].copy()
    for _, r in rules.iterrows():
        r_prod = _strip_or_none(r.get("product"))
        threshold = float(r.get("threshold_qty") or 0.0)
        pct = float(r.get("rebate_percent") or 0.0)
        if pct <= 0:
            continue

        if r_prod and r_prod != "":
            g = by_month_product[by_month_product["product"].str.strip().str.lower() == r_prod.strip().lower()]
            for _, row in g.iterrows():
                if row["total_qty"] > threshold:
                    credits.append({
                        "customer": customer,
                        "product_scope": r_prod,
                        "period": "Monthly",
                        "month": row["month"],
                        "threshold_qty": threshold,
                        "total_qty": float(row["total_qty"]),
                        "rebate_percent": pct,
                        "credit_amount": float(row["base_amount"]) * (pct/100.0)
                    })
        else:
            for _, row in by_month_all.iterrows():
                if row["total_qty"] > threshold:
                    credits.append({
                        "customer": customer,
                        "product_scope": "(all products)",
                        "period": "Monthly",
                        "month": row["month"],
                        "threshold_qty": threshold,
                        "total_qty": float(row["total_qty"]),
                        "rebate_percent": pct,
                        "credit_amount": float(row["base_amount"]) * (pct/100.0)
                    })

    if not credits:
        return pd.DataFrame(columns=["customer","product_scope","period","month","threshold_qty","total_qty","rebate_percent","credit_amount"])
    return pd.DataFrame(credits)

# -------------- Allocation of monthly credits back to transactions --------------
def allocate_monthly_credits_to_transactions(tx_rows: pd.DataFrame, credits_df: pd.DataFrame, method: str = "qty") -> pd.DataFrame:
    """
    tx_rows: DataFrame containing at least columns: effective_date, product, qty, unit_price_used,
             and preferably revenue_before_period, cogs.
    credits_df: output of compute_period_credits_bulk (columns: product_scope, month, credit_amount).
    method: "qty" (default) or "revenue" (uses revenue_before_period if present else qty).
    Returns a copy of tx_rows with new columns:
      - period_credit_alloc
      - revenue_after_period
      - margin_after_period (if cogs & revenue_before_period present)
    """
    df = tx_rows.copy()
    if df.empty or credits_df is None or credits_df.empty:
        df["period_credit_alloc"] = 0.0
        if "revenue_before_period" in df.columns:
            df["revenue_after_period"] = df["revenue_before_period"]
        if "cogs" in df.columns and "revenue_after_period" in df.columns:
            df["margin_after_period"] = df["revenue_after_period"] - df["cogs"]
        return df

    # Parse month
    df["eff_dt"] = df["effective_date"].apply(parse_effective_date)
    df = df[~df["eff_dt"].isna()].copy()
    df["month"] = df["eff_dt"].apply(month_key)
    if "revenue_before_period" not in df.columns:
        # Compute a proxy revenue_before_period if missing
        df["revenue_before_period"] = df["qty"].astype(float) * df["unit_price_used"].astype(float)

    df["period_credit_alloc"] = 0.0

    # Iterate credits and spread
    for _, cr in credits_df.iterrows():
        month = str(cr.get("month"))
        scope = str(cr.get("product_scope") or "").strip()
        credit_amt = float(cr.get("credit_amount") or 0.0)
        if credit_amt <= 0: 
            continue

        if scope and scope != "(all products)":
            mask = (df["month"] == month) & (df["product"].astype(str).str.strip().str.lower() == scope.strip().lower())
        else:
            mask = (df["month"] == month)

        pool = df[mask]
        if pool.empty:
            continue

        if method == "revenue" and "revenue_before_period" in pool.columns:
            weights = pool["revenue_before_period"].astype(float).clip(lower=0.0)
        else:
            weights = pool["qty"].astype(float).clip(lower=0.0)

        total_w = float(weights.sum())
        if total_w <= 0:
            continue

        alloc = credit_amt * (weights / total_w)
        df.loc[pool.index, "period_credit_alloc"] += alloc.values

    # Post fields
    df["revenue_after_period"] = df["revenue_before_period"] - df["period_credit_alloc"]
    if "cogs" in df.columns:
        df["margin_after_period"] = df["revenue_after_period"] - df["cogs"]

    return df
