from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_ROWS = 50_000
N_DUPLICATES = 150
NULL_WEIGHT_RATE = 0.02
DDMMYYYY_RATE = 0.30
TRAILING_SPACE_RATE = 0.05

OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "raw_plant_logs.csv"

PLANTS = [
    # code, city, country, lines, efficiency, on-time base rate
    ("PL-WAW", "Warsaw", "Poland", 6, 0.97, 0.94),
    ("PL-LDZ", "Lodz", "Poland", 4, 0.93, 0.89),
    ("CZ-PRG", "Prague", "Czech Republic", 5, 0.95, 0.92),
    ("HU-BUD", "Budapest", "Hungary", 4, 0.91, 0.86),
]

SKUS = [
    # sku, name, category, brand, pack size, unit weight (g), base batch units
    ("HC-LDT-001", "Liquid Laundry Detergent 2L", "Laundry", "Brightwash", "2L", 2100, 4800),
    ("HC-LDT-002", "Liquid Laundry Detergent 4L", "Laundry", "Brightwash", "4L", 4150, 2600),
    ("HC-PWD-003", "Powder Detergent 3kg", "Laundry", "Brightwash", "3kg", 3050, 3000),
    ("HC-CAP-004", "Laundry Capsules 30ct", "Laundry", "Brightwash", "30ct", 780, 6000),
    ("HC-SOF-005", "Fabric Softener 1.5L", "Laundry", "SoftNest", "1.5L", 1560, 5200),
    ("HC-DSH-006", "Dishwashing Liquid 500ml", "Dishwash", "Gleam", "500ml", 530, 9000),
    ("HC-DSH-007", "Dishwashing Liquid 1L", "Dishwash", "Gleam", "1L", 1050, 6500),
    ("HC-DWT-008", "Dishwasher Tablets 40ct", "Dishwash", "Gleam", "40ct", 820, 5500),
    ("HC-SUR-009", "Multi-Surface Spray 750ml", "Surface Care", "Purely", "750ml", 810, 7200),
    ("HC-SUR-010", "Kitchen Degreaser 500ml", "Surface Care", "Purely", "500ml", 560, 7000),
    ("HC-BLE-011", "Thick Bleach 1L", "Surface Care", "Purely", "1L", 1120, 6800),
    ("HC-TLT-012", "Toilet Cleaner Gel 750ml", "Surface Care", "Purely", "750ml", 830, 7100),
    ("HC-GLS-013", "Glass Cleaner 500ml", "Surface Care", "Purely", "500ml", 540, 6900),
    ("PC-SHM-014", "Anti-Dandruff Shampoo 400ml", "Hair Care", "Verda", "400ml", 440, 8200),
    ("PC-SHM-015", "Repair Shampoo 250ml", "Hair Care", "Verda", "250ml", 280, 9500),
    ("PC-CND-016", "Smooth Conditioner 200ml", "Hair Care", "Verda", "200ml", 230, 9300),
    ("PC-SHG-017", "Shower Gel Citrus 250ml", "Body Care", "Aquella", "250ml", 275, 10000),
    ("PC-SHG-018", "Shower Gel Sensitive 500ml", "Body Care", "Aquella", "500ml", 540, 7600),
    ("PC-BAR-019", "Moisturising Bar Soap 100g", "Body Care", "Aquella", "100g", 110, 14000),
    ("PC-HWS-020", "Liquid Hand Wash 300ml", "Body Care", "Aquella", "300ml", 330, 9800),
    ("PC-DEO-021", "Roll-On Deodorant 50ml", "Deodorants", "Fresca", "50ml", 75, 15000),
    ("PC-DEO-022", "Aerosol Deodorant 150ml", "Deodorants", "Fresca", "150ml", 140, 12500),
    ("PC-TPS-023", "Whitening Toothpaste 75ml", "Oral Care", "Dentiq", "75ml", 120, 16000),
    ("PC-TPS-024", "Sensitive Toothpaste 100ml", "Oral Care", "Dentiq", "100ml", 150, 14500),
    ("PC-MWS-025", "Mouthwash 500ml", "Oral Care", "Dentiq", "500ml", 560, 7400),
]

SHIFTS = ["A", "B", "C"]
SHIFT_FACTOR = {"A": 1.00, "B": 0.98, "C": 0.93}

# mild seasonality: laundry and surface care peak in spring, body care in summer
MONTH_FACTOR = {
    1: 0.92, 2: 0.94, 3: 1.04, 4: 1.08, 5: 1.06, 6: 1.03,
    7: 0.97, 8: 0.90, 9: 1.02, 10: 1.05, 11: 1.07, 12: 0.95,
}


def main():
    rng = np.random.default_rng(SEED)
    n_base = N_ROWS - N_DUPLICATES

    dates = pd.date_range("2025-01-01", "2026-12-31", freq="D")
    log_dates = pd.to_datetime(rng.choice(dates, n_base))

    plant_idx = rng.choice(len(PLANTS), n_base, p=[0.32, 0.20, 0.27, 0.21])
    sku_idx = rng.integers(0, len(SKUS), n_base)
    shifts = rng.choice(SHIFTS, n_base, p=[0.38, 0.36, 0.26])

    plants = pd.DataFrame(PLANTS, columns=["plant_code", "city", "country", "lines", "eff", "otd"])
    skus = pd.DataFrame(
        SKUS,
        columns=["sku_code", "product_name", "category", "brand", "pack_size", "unit_weight_g", "base_units"],
    )

    p = plants.iloc[plant_idx].reset_index(drop=True)
    s = skus.iloc[sku_idx].reset_index(drop=True)

    line_no = (rng.random(n_base) * p["lines"].to_numpy()).astype(int) + 1
    line_id = p["plant_code"].str[-3:] + "-L" + pd.Series(line_no).astype(str).str.zfill(2)

    month_factor = log_dates.month.map(MONTH_FACTOR).to_numpy()
    shift_factor = pd.Series(shifts).map(SHIFT_FACTOR).to_numpy()
    year_growth = np.where(log_dates.year == 2026, 1.04, 1.0)

    planned = np.round(s["base_units"].to_numpy() * rng.uniform(0.85, 1.15, n_base), -1).astype(int)
    yield_rate = p["eff"].to_numpy() * shift_factor * rng.normal(1.0, 0.04, n_base)
    produced = planned * yield_rate * month_factor * year_growth
    produced = np.clip(np.round(produced), 0, planned * 1.12).astype(int)

    defect_rate = np.clip(rng.gamma(2.0, 0.006, n_base) * (2 - p["eff"].to_numpy()), 0, 0.12)
    defective = np.round(produced * defect_rate).astype(int)

    weight_kg = produced * s["unit_weight_g"].to_numpy() / 1000 * rng.normal(1.0, 0.01, n_base)
    weight_kg = np.round(weight_kg, 2)

    otd_prob = p["otd"].to_numpy() - np.where(shifts == "C", 0.03, 0) - np.where(log_dates.month == 12, 0.04, 0)
    on_time = np.where(rng.random(n_base) < otd_prob, "Y", "N")

    df = pd.DataFrame({
        "log_id": [f"LOG-{i:06d}" for i in range(1, n_base + 1)],
        "log_date": log_dates,
        "plant_code": p["plant_code"],
        "plant_city": p["city"],
        "country": p["country"],
        "line_id": line_id,
        "shift": shifts,
        "sku_code": s["sku_code"],
        "product_name": s["product_name"],
        "category": s["category"],
        "brand": s["brand"],
        "pack_size": s["pack_size"],
        "batch_id": "",
        "units_planned": planned,
        "units_produced": produced,
        "units_defective": defective,
        "batch_weight_kg": weight_kg,
        "dispatched_on_time": on_time,
    })

    df = df.sort_values(["log_date", "plant_code", "line_id", "shift"]).reset_index(drop=True)
    df["log_id"] = [f"LOG-{i:06d}" for i in range(1, n_base + 1)]
    df["batch_id"] = (
        df["plant_code"].str[-3:] + "-" + df["log_date"].dt.strftime("%y%m%d") + "-"
        + df.groupby(["plant_code", "log_date"]).cumcount().add(1).astype(str).str.zfill(3)
    )

    # anomalies
    null_mask = rng.random(n_base) < NULL_WEIGHT_RATE
    df.loc[null_mask, "batch_weight_kg"] = np.nan

    date_str = df["log_date"].dt.strftime("%Y-%m-%d")
    alt_mask = rng.random(n_base) < DDMMYYYY_RATE
    date_str[alt_mask] = df.loc[alt_mask, "log_date"].dt.strftime("%d/%m/%Y")
    df["log_date"] = date_str

    space_mask = rng.random(n_base) < TRAILING_SPACE_RATE
    df.loc[space_mask, "sku_code"] = df.loc[space_mask, "sku_code"] + rng.choice([" ", "  ", "   "], space_mask.sum())

    dupes = df.sample(N_DUPLICATES, random_state=SEED)
    df = pd.concat([df, dupes]).sample(frac=1, random_state=SEED).reset_index(drop=True)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_PATH, index=False)

    print(f"Wrote {len(df):,} rows to {OUT_PATH}")
    print(f"  null batch weights: {df['batch_weight_kg'].isna().sum():,}")
    print(f"  DD/MM/YYYY dates:   {df['log_date'].str.contains('/').sum():,}")
    print(f"  padded SKU codes:   {(df['sku_code'] != df['sku_code'].str.strip()).sum():,}")
    print(f"  duplicate rows:     {df.duplicated().sum():,}")


if __name__ == "__main__":
    main()
