# Databricks notebook source
# MAGIC %md
# MAGIC # TrialMatch — Databricks Free Edition Medallion Pipeline (Optional)
# MAGIC
# MAGIC This PySpark notebook mirrors the local Docker Compose pipeline (`pipelines/run_pipeline.py`).
# MAGIC
# MAGIC **Note on Databricks Free Edition (Appendix B):**
# MAGIC Outbound internet access to `clinicaltrials.gov` may be blocked from serverless notebooks.
# MAGIC If so, run `python pipelines/fetch_trials.py` locally and upload the Bronze JSON folder to a
# MAGIC Unity Catalog Volume (`/Volumes/workspace/trialmatch/bronze/`), then run this notebook.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.window import Window

CATALOG_VOLUME_BRONZE = "/Volumes/workspace/trialmatch/bronze"
SCHEMA_PREFIX = "workspace.trialmatch"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Bronze Layer (raw JSON partitioned by ingestion_date)

# COMMAND ----------

bronze_df = (
    spark.read.option("multiline", "true")
    .json(f"{CATALOG_VOLUME_BRONZE}/*/*/*.json")
    .withColumn("study", F.explode(F.col("raw_response.studies")))
)

bronze_df.write.format("delta").mode("overwrite").partitionBy("ingestion_date").saveAsTable(
    f"{SCHEMA_PREFIX}.bronze_studies"
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Silver Layer (flattened, normalized, deduplicated by NCT ID)

# COMMAND ----------

p = F.col("study.protocolSection")

studies_raw = bronze_df.select(
    F.upper(F.trim(p["identificationModule"]["nctId"])).alias("nct_id"),
    F.trim(p["identificationModule"]["briefTitle"]).alias("brief_title"),
    F.trim(p["descriptionModule"]["briefSummary"]).alias("brief_summary"),
    F.upper(F.regexp_replace(F.trim(p["statusModule"]["overallStatus"]), r"\s+", "_")).alias("overall_status"),
    F.concat_ws(",", p["designModule"]["phases"]).alias("phases"),
    F.concat_ws(" | ", p["conditionsModule"]["conditions"]).alias("conditions"),
    F.col("condition_query").alias("primary_condition"),
    p["eligibilityModule"]["eligibilityCriteria"].alias("eligibility_criteria"),
    p["eligibilityModule"]["minimumAge"].alias("minimum_age_raw"),
    p["eligibilityModule"]["maximumAge"].alias("maximum_age_raw"),
    F.coalesce(F.upper(p["eligibilityModule"]["sex"]), F.lit("ALL")).alias("sex"),
    p["statusModule"]["lastUpdatePostDateStruct"]["date"].alias("last_update_post_date"),
    F.col("ingestion_date"),
)

# Parse numeric years for minimumAge / maximumAge
def parse_age_col(col_name: str):
    num = F.regexp_extract(F.col(col_name), r"(\d+(?:\.\d+)?)", 1).cast("double")
    unit = F.lower(F.regexp_extract(F.col(col_name), r"\d+(?:\.\d+)?\s*([A-Za-z]+)", 1))
    return (
        F.when(unit.startswith("year"), num)
        .when(unit.startswith("month"), F.round(num / 12.0, 2))
        .when(unit.startswith("week"), F.round(num / 52.0, 2))
        .when(unit.startswith("day"), F.round(num / 365.0, 2))
    )

w = Window.partitionBy("nct_id").orderBy(F.to_date("last_update_post_date").desc_nulls_last())

silver_studies = (
    studies_raw.withColumn("min_age_years", parse_age_col("minimum_age_raw"))
    .withColumn("max_age_years", parse_age_col("maximum_age_raw"))
    .withColumn("_rn", F.row_number().over(w))
    .filter(F.col("_rn") == 1)
    .drop("_rn")
)

silver_studies.write.format("delta").mode("overwrite").saveAsTable(f"{SCHEMA_PREFIX}.silver_studies")

# Flatten site locations
silver_sites = (
    bronze_df.select(
        F.upper(F.trim(p["identificationModule"]["nctId"])).alias("nct_id"),
        F.explode(p["contactsLocationsModule"]["locations"]).alias("loc"),
    )
    .select(
        "nct_id",
        F.col("loc.facility").alias("facility"),
        F.col("loc.city").alias("city"),
        F.col("loc.state").alias("state"),
        F.col("loc.country").alias("country"),
        F.col("loc.geoPoint.lat").alias("latitude"),
        F.col("loc.geoPoint.lon").alias("longitude"),
    )
    .dropDuplicates(["nct_id", "facility", "city", "country"])
)

silver_sites.write.format("delta").mode("overwrite").saveAsTable(f"{SCHEMA_PREFIX}.silver_sites")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Gold Layer (trial_search_view & condition_recruitment_summary)

# COMMAND ----------

gold_search = (
    silver_studies.filter(F.col("overall_status") == "RECRUITING")
    .join(silver_sites, on="nct_id", how="inner")
)

gold_search.write.format("delta").mode("overwrite").saveAsTable(f"{SCHEMA_PREFIX}.gold_trial_search_view")

gold_summary = (
    gold_search.groupBy("primary_condition", "phases", "country")
    .agg(
        F.countDistinct("nct_id").alias("trial_count"),
        F.count("facility").alias("site_count"),
    )
)

gold_summary.write.format("delta").mode("overwrite").saveAsTable(
    f"{SCHEMA_PREFIX}.gold_condition_recruitment_summary"
)
