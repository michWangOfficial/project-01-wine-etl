# Imports: provide logging, numeric checks, file paths, and CSV table operations.
import logging
import math
import sys
import time
from pathlib import Path

import pandas as pd


# Extract: read the red and white CSV files
def extract(red_path, white_path):
    """Read both semicolon-separated files as raw string values."""
    frames = {}

    for wine_type, filename in [
        ("red", red_path),
        ("white", white_path),
    ]:
        frames[wine_type] = pd.read_csv(
            filename,
            sep=";",
            dtype=str,
            keep_default_na=False,
        )

        logging.info(
            "Read %d %s records",
            len(frames[wine_type]),
            wine_type,
        )

    return frames


# Transform stage: list the twelve required fields after name normalization, standardize column names, and validate required columns.
COLUMNS = [
    "fixed_acidity",
    "volatile_acidity",
    "citric_acid",
    "residual_sugar",
    "chlorides",
    "free_sulfur_dioxide",
    "total_sulfur_dioxide",
    "density",
    "ph",
    "sulphates",
    "alcohol",
    "quality",
]

def normalize_columns(frame):
    """Return a copy with standardized names and validate required columns."""
    normalized = frame.copy()
    names = []

    for name in normalized.columns:
        names.append(name.strip().lower().replace(" ", "_"))

    if len(names) != len(set(names)):
        raise ValueError("Duplicate column names after normalization")

    normalized.columns = names

    missing = []
    for column in COLUMNS:
        if column not in normalized.columns:
            missing.append(column)

    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))

    return normalized


# Transform one record: convert numbers, validate ranges, and add the wine type.
def clean_record(row, wine_type):
    """Return a typed record, or None if any required value is invalid."""
    cleaned = {"wine_type": wine_type}

    for column in COLUMNS:
        try:
            value = float(row[column])
        except (TypeError, ValueError):
            return None

        if not math.isfinite(value):
            return None

        cleaned[column] = value

    quality = cleaned["quality"]

    if not 0 <= quality <= 10 or quality != int(quality):
        return None

    if not 0 < cleaned["alcohol"] <= 100:
        return None

    cleaned["quality"] = int(quality)

    return cleaned


# Transform all records: combine valid rows and count read and rejected records.
def clean_records(raw_frames):
    """Validate and combine all records, returning records and counts."""
    records = []
    records_read = 0
    records_rejected = 0

    for wine_type in ["red", "white"]:
        frame = normalize_columns(raw_frames[wine_type])

        for row in frame.to_dict("records"):
            records_read += 1
            record = clean_record(row, wine_type)

            if record is None:
                records_rejected += 1
            else:
                records.append(record)

    if not records:
        raise ValueError("No valid records remain")

    return records, records_read, records_rejected


# Transform summary: count wines and calculate mean alcohol for each group.
SUMMARY_COLUMNS = [
    "wine_type",
    "quality",
    "wine_count",
    "avg_alcohol",
]

def summarize(records):
    """Calculate wine count and mean alcohol for each type and quality."""
    groups = {}

    for record in records:
        key = (record["wine_type"], record["quality"])

        if key not in groups:
            groups[key] = {
                "count": 0,
                "alcohol_total": 0.0,
            }

        groups[key]["count"] += 1
        groups[key]["alcohol_total"] += record["alcohol"]

    rows = []

    for key in sorted(groups):
        group = groups[key]

        rows.append({
            "wine_type": key[0],
            "quality": key[1],
            "wine_count": group["count"],
            "avg_alcohol": group["alcohol_total"] / group["count"],
        })

    return pd.DataFrame(rows, columns=SUMMARY_COLUMNS)


# Transform stage: assemble the cleaned table, summary table, and processing counts.
CLEAN_COLUMNS = ["wine_type"] + COLUMNS


def transform(raw_frames):
    """Clean, combine, and summarize the extracted wine data."""
    records, records_read, records_rejected = clean_records(raw_frames)

    cleaned = pd.DataFrame(records, columns=CLEAN_COLUMNS)
    summary = summarize(records)

    metrics = {
        "records_read": records_read,
        "records_rejected": records_rejected,
        "records_kept": len(cleaned),
        "summary_groups": len(summary),
    }

    return cleaned, summary, metrics


# Load stage: create the output directory and save both tables as persistent CSVs.
def load(cleaned, summary, output_dir):
    """Save cleaned measurements and a three-decimal summary without row indexes."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    cleaned_path = destination / "wine_cleaned.csv"
    summary_path = destination / "wine_summary.csv"

    cleaned.to_csv(cleaned_path, index=False, encoding="utf-8")
    summary.to_csv(
        summary_path,
        index=False,
        encoding="utf-8",
        float_format="%.3f",
    )

    logging.info("Saved %d cleaned records to %s", len(cleaned), cleaned_path)
    logging.info("Saved %d summary groups to %s", len(summary), summary_path)

# Pipeline workflow: run all stages and report successful output counts and timing.

def run_pipeline(red_path, white_path, output_dir):
    """Run extraction, transformation, and loading in sequence."""
    started = time.perf_counter()
    raw_frames = extract(red_path, white_path)

    cleaned, summary, metrics = transform(raw_frames)

    load(cleaned, summary, output_dir)

    metrics["records_written"] = len(cleaned)
    logging.info("Pipeline elapsed time: %.3f seconds", time.perf_counter() - started)

    return metrics

# Command-line interface: read arguments, run the pipeline, and handle errors.
def main():
    """Run the pipeline using three positional command-line arguments."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    if len(sys.argv) != 4:
        logging.error("Usage: pipeline.py RED_CSV WHITE_CSV OUTPUT_DIR")
        return 1

    try:
        metrics = run_pipeline(
            sys.argv[1],
            sys.argv[2],
            sys.argv[3],
        )
    except (
        OSError,
        ValueError,
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
    ) as error:
        logging.error("Pipeline failed: %s", error)
        return 1

    logging.info(
        "read=%d rejected=%d kept=%d written=%d groups=%d",
        metrics["records_read"],
        metrics["records_rejected"],
        metrics["records_kept"],
        metrics["records_written"],
        metrics["summary_groups"],
    )

    return 0


# Script entry point: execute main only when this file is run directly.
if __name__ == "__main__":
    sys.exit(main())
