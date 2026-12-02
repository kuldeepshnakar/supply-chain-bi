from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "raw_plant_logs.csv"
OUT_DIR = ROOT / "data" / "processed"

PLANT_CAPACITY = {"PL-WAW": 120_000, "PL-LDZ": 75_000, "CZ-PRG": 100_000, "HU-BUD": 78_000}


def parse_dates(s):
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    eu = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(eu)


def clean(raw):
    df = raw.copy()
    df["sku_code"] = df["sku_code"].str.strip()
    df["log_date"] = parse_dates(df["log_date"])

    bad_dates = df["log_date"].isna().sum()
    if bad_dates:
        raise ValueError(f"{bad_dates} log dates could not be parsed")

    df = df.drop_duplicates(subset="log_id", keep="first")

    # impute missing weights from the SKU's median kg per unit
    kg_per_unit = (df["batch_weight_kg"] / df["units_produced"]).groupby(df["sku_code"]).transform("median")
    missing = df["batch_weight_kg"].isna()
    df["weight_imputed"] = missing.astype(int)
    df.loc[missing, "batch_weight_kg"] = (df.loc[missing, "units_produced"] * kg_per_unit[missing]).round(2)

    df["on_time_dispatch"] = (df["dispatched_on_time"] == "Y").astype(int)
    return df.sort_values(["log_date", "log_id"]).reset_index(drop=True)


def build_dim_plant(df):
    dim = (
        df[["plant_code", "plant_city", "country"]]
        .drop_duplicates()
        .sort_values("plant_code")
        .rename(columns={"plant_city": "plant_name"})
        .reset_index(drop=True)
    )
    dim["region"] = "Central Europe"
    dim["daily_capacity_units"] = dim["plant_code"].map(PLANT_CAPACITY)
    dim.insert(0, "plant_key", dim.index + 1)
    return dim


def build_dim_product(df):
    dim = (
        df[["sku_code", "product_name", "category", "brand", "pack_size"]]
        .drop_duplicates()
        .sort_values("sku_code")
        .reset_index(drop=True)
    )
    dim["business_unit"] = dim["sku_code"].str[:2].map({"HC": "Home Care", "PC": "Personal Care"})
    dim.insert(0, "product_key", dim.index + 1)
    return dim


def build_dim_date(df):
    dates = pd.date_range(f"{df['log_date'].min().year}-01-01", f"{df['log_date'].max().year}-12-31", freq="D")
    return pd.DataFrame({
        "date_key": dates.strftime("%Y%m%d").astype(int),
        "date": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter": "Q" + dates.quarter.astype(str),
        "month_number": dates.month,
        "month_name": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"),
        "iso_week": dates.isocalendar().week.to_numpy(),
        "day_of_week": dates.strftime("%a"),
        "is_weekend": (dates.dayofweek >= 5).astype(int),
    })


def build_fact(df, dim_plant, dim_product):
    fact = (
        df.merge(dim_plant[["plant_key", "plant_code"]], on="plant_code", how="left")
        .merge(dim_product[["product_key", "sku_code"]], on="sku_code", how="left")
    )
    fact["date_key"] = fact["log_date"].dt.strftime("%Y%m%d").astype(int)
    return fact[[
        "log_id", "batch_id", "date_key", "plant_key", "product_key", "line_id", "shift",
        "units_planned", "units_produced", "units_defective", "batch_weight_kg",
        "weight_imputed", "on_time_dispatch",
    ]]


def main():
    raw = pd.read_csv(RAW_PATH)
    df = clean(raw)

    dim_plant = build_dim_plant(df)
    dim_product = build_dim_product(df)
    dim_date = build_dim_date(df)
    fact = build_fact(df, dim_plant, dim_product)

    orphans = fact[["plant_key", "product_key"]].isna().any(axis=1).sum()
    orphans += (~fact["date_key"].isin(dim_date["date_key"])).sum()
    if orphans:
        raise ValueError(f"{orphans} fact rows have no matching dimension key")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fact.to_csv(OUT_DIR / "fact_production.csv", index=False)
    dim_product.to_csv(OUT_DIR / "dim_product.csv", index=False)
    dim_plant.to_csv(OUT_DIR / "dim_plant.csv", index=False)
    dim_date.to_csv(OUT_DIR / "dim_date.csv", index=False)

    padded = (raw["sku_code"] != raw["sku_code"].str.strip()).sum()
    print("Reconciliation")
    print(f"  raw rows:               {len(raw):>9,}")
    print(f"  duplicates removed:     {len(raw) - len(fact):>9,}")
    print(f"  fact rows:              {len(fact):>9,}")
    print(f"  DD/MM/YYYY dates fixed: {raw['log_date'].str.contains('/').sum():>9,}")
    print(f"  SKU codes trimmed:      {padded:>9,}")
    print(f"  weights imputed:        {fact['weight_imputed'].sum():>9,}")
    print(f"  plants / SKUs / days:   {len(dim_plant)} / {len(dim_product)} / {len(dim_date)}")
    print(f"  units produced:         {fact['units_produced'].sum():>13,}")
    print(f"Outputs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
