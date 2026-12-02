# FMCG Supply Chain & Plant Operations BI

Production reporting model for a household and personal care manufacturer running four plants in Central Europe: Warsaw, Lodz, Prague and Budapest.

## Business Objective

Plant managers and the supply chain team need one view of output, quality and dispatch performance across plants, lines, shifts and SKUs. The model answers:

- How many units did each plant produce against plan?
- Where are defect rates above tolerance, by line, shift and product category?
- Which plants are missing dispatch slots, and is it getting worse?
- How is output trending month over month?

Raw shop-floor logs are inconsistent (mixed date formats, padded SKU codes, missing batch weights, duplicate entries). The pipeline cleans these and loads a star schema that Power BI can consume directly.

## Repository Layout

```
src/generate_raw_data.py    builds data/raw/raw_plant_logs.csv (50,000 rows, 2025-2026)
src/build_star_schema.py    cleans the raw logs and writes the star schema
data/raw/                   raw plant logs
data/processed/             fact_production, dim_product, dim_plant, dim_date
dax/measures.dax            KPI measures
```

## Data Quality Rules

| Issue in raw logs | Treatment |
|---|---|
| Dates in `YYYY-MM-DD` and `DD/MM/YYYY` | Parsed with explicit formats, stored as `date_key` (YYYYMMDD) |
| Trailing spaces in `sku_code` | Trimmed before joining to `dim_product` |
| Null `batch_weight_kg` (~2%) | Imputed as `units_produced` x SKU median kg per unit; flagged in `weight_imputed` |
| ~150 duplicate log rows | Removed on `log_id` |

The build script stops if any date fails to parse or any fact row has no matching dimension key, then prints a reconciliation summary of raw rows, removed duplicates and fixes applied.

## Star Schema

```
                dim_date
                   |
              date_key (1:*)
                   |
dim_plant --- fact_production --- dim_product
 plant_key (1:*)          product_key (1:*)
```

| Table | Grain | Key | Columns |
|---|---|---|---|
| `fact_production` | One production batch log | `log_id` | `batch_id`, `date_key`, `plant_key`, `product_key`, `line_id`, `shift`, `units_planned`, `units_produced`, `units_defective`, `batch_weight_kg`, `weight_imputed`, `on_time_dispatch` |
| `dim_plant` | One plant | `plant_key` | `plant_code`, `plant_name`, `country`, `region`, `daily_capacity_units` |
| `dim_product` | One SKU | `product_key` | `sku_code`, `product_name`, `category`, `brand`, `pack_size`, `business_unit` |
| `dim_date` | One calendar day, 2025-01-01 to 2026-12-31 | `date_key` | `date`, `year`, `quarter`, `month_number`, `month_name`, `year_month`, `iso_week`, `day_of_week`, `is_weekend` |

All relationships are one-to-many from the dimension to `fact_production`, single direction filtering.

## KPI Definitions

| Measure | Definition |
|---|---|
| Total Units Produced | Sum of `units_produced` |
| Defect Rate % | Sum of `units_defective` / Total Units Produced |
| On-Time Dispatch % | Batches dispatched on time / total batches (`on_time_dispatch` is 1 or 0) |
| Production Output MoM % | (Current month units - prior month units) / prior month units. Blank when there is no prior month |
| Target Attainment % | Total Units Produced / sum of `units_planned` |

DAX for each measure is in `dax/measures.dax`.

## Running the Pipeline

Requires Python 3.10+ with pandas and numpy.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install pandas numpy

python src/generate_raw_data.py
python src/build_star_schema.py
```

Both scripts use a fixed random seed, so output is reproducible.

## Loading into Power BI

1. Get Data > Text/CSV, and load the four files from `data/processed/`.
2. In Power Query, set `dim_date[date]` to type Date. Confirm all `*_key` columns are Whole Number.
3. In Model view, create the relationships:
   - `dim_date[date_key]` 1 : * `fact_production[date_key]`
   - `dim_plant[plant_key]` 1 : * `fact_production[plant_key]`
   - `dim_product[product_key]` 1 : * `fact_production[product_key]`
4. Select `dim_date` and use Mark as date table, with `date` as the date column.
5. Sort `dim_date[month_name]` by `dim_date[month_number]`.
6. Create the measures from `dax/measures.dax` on `fact_production`. Format Defect Rate %, On-Time Dispatch %, Production Output MoM % and Target Attainment % as percentages.
7. Hide the key columns in the fact table from report view.
