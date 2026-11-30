from pathlib import Path
import time
import duckdb

# Put the name of the original raw csv 
raw_csv_filename = "98-401-X2021005_English_CSV_data.csv"

output_csv_filename = "final_subdivision_data.csv"

base_dir = Path(__file__).resolve().parent
datasets_dir = base_dir / "datasets"
clean_dir = datasets_dir / "clean"
clean_dir.mkdir(parents=True, exist_ok=True)

csv_raw_path = next(datasets_dir.rglob(raw_csv_filename), None)
if csv_raw_path is None:
    raise FileNotFoundError(
        f"Raw CSV '{raw_csv_filename}' was not found inside '{datasets_dir}'."
    )

output_csv = clean_dir / output_csv_filename
csv_raw_sql = csv_raw_path.as_posix().replace("'", "''")
output_csv_sql = output_csv.as_posix().replace("'", "''")

print("=" * 75)
print("FINAL EXTRACTOR: OPTIMAL QUALITY SUBDIVISIONS (X=253 and Y=1487 only)")
print("=" * 75)
print(f"Reading raw CSV: {csv_raw_path}")

start_time = time.time()
con = duckdb.connect(database=":memory:")

query = f"""
COPY (
    WITH filtered AS (
        SELECT 
            DGUID,
            ALT_GEO_CODE,
            GEO_NAME,
            DATA_QUALITY_FLAG,
            TNR_SF,
            TNR_LF,
            CHARACTERISTIC_ID,
            TRY_CAST(C1_COUNT_TOTAL AS DOUBLE) AS value,
            SYMBOL
        FROM read_csv('{csv_raw_sql}', header=True, all_varchar=True, encoding='latin-1')
        WHERE GEO_LEVEL = 'Census subdivision'
          AND DATA_QUALITY_FLAG = '00000'
          AND CHARACTERISTIC_ID IN ('253', '1487')
    ),
    pivoted AS (
        SELECT 
            DGUID,
            ALT_GEO_CODE,
            GEO_NAME AS subdivision,
            DATA_QUALITY_FLAG,
            TNR_SF AS Short_Form_Non_Response_Rate,
            TNR_LF AS Long_Form_Non_Response_Rate,
            MAX(CASE WHEN CHARACTERISTIC_ID = '253' THEN value END) AS Average_After_Tax_Income_X,
            MAX(CASE WHEN CHARACTERISTIC_ID = '253' THEN SYMBOL END) AS Symbol_X,
            MAX(CASE WHEN CHARACTERISTIC_ID = '1487' THEN value END) AS Monthly_Owned_Housing_Cost_Y,
            MAX(CASE WHEN CHARACTERISTIC_ID = '1487' THEN SYMBOL END) AS Symbol_Y
        FROM filtered
        GROUP BY DGUID, ALT_GEO_CODE, GEO_NAME, DATA_QUALITY_FLAG, TNR_SF, TNR_LF
    )
    SELECT *
    FROM pivoted
    WHERE Average_After_Tax_Income_X > 0
      AND Monthly_Owned_Housing_Cost_Y > 0
      AND (Symbol_X IS NULL OR Symbol_X = '')
      AND (Symbol_Y IS NULL OR Symbol_Y = '')
    ORDER BY subdivision
) TO '{output_csv_sql}' (HEADER, DELIMITER ',');
"""

con.execute(query)
total_rows = con.execute(
    f"SELECT COUNT(*) FROM read_csv_auto('{output_csv_sql}', all_varchar=True)"
).fetchone()[0]

print(f"File generated in {time.time() - start_time:.2f} s: {output_csv}")
print(f"Size: {output_csv.stat().st_size / 1024:.2f} KB | Total municipalities (Optimal Quality): {total_rows:,d}\n")

con.close()
