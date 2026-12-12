from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd

from pipeline import extract, load, run_pipeline, transform

# Project paths: locate sample files relative to this test script.
ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample"
EXPECTED = ROOT / "expected"

# Extraction test: verify record counts, column names, and known source values.
def test_extract():
    """Check that the fixed CSV files produce the expected raw tables."""
    frames = extract(
        SAMPLE / "winequality-red.csv",
        SAMPLE / "winequality-white.csv",
    )

    expected_columns = [
        "fixed acidity",
        "volatile acidity",
        "citric acid",
        "residual sugar",
        "chlorides",
        "free sulfur dioxide",
        "total sulfur dioxide",
        "density",
        "pH",
        "sulphates",
        "alcohol",
        "quality",
    ]

    assert len(frames["red"]) == 20
    assert len(frames["white"]) == 20

    assert list(frames["red"].columns) == expected_columns
    assert list(frames["white"].columns) == expected_columns

    assert frames["red"].iloc[0]["alcohol"] == "9.4"
    assert frames["red"].iloc[0]["quality"] == "5"
    assert frames["white"].iloc[0]["alcohol"] == "8.8"
    assert frames["white"].iloc[0]["quality"] == "6"

# Test data helper: create a complete raw record with controlled test values.
def make_raw_record(alcohol, quality):
    """Build an artificial record using the original CSV column names."""
    return {
        "fixed acidity": "7.4",
        "volatile acidity": "0.7",
        "citric acid": "0",
        "residual sugar": "1.9",
        "chlorides": "0.076",
        "free sulfur dioxide": "11",
        "total sulfur dioxide": "34",
        "density": "0.9978",
        "pH": "3.51",
        "sulphates": "0.56",
        "alcohol": alcohol,
        "quality": quality,
    }


# Transformation test: verify normalization, numeric types, labels, and averages.
def test_transformation():
    """Check transformation results against independently specified values."""
    raw_frames = {
        "red": pd.DataFrame([
            make_raw_record("10", "5"),
            make_raw_record("12", "5"),
        ]),
        "white": pd.DataFrame([
            make_raw_record("9", "6"),
        ]),
    }

    cleaned, summary, metrics = transform(raw_frames)

    assert "fixed_acidity" in cleaned.columns
    assert "ph" in cleaned.columns
    assert "fixed acidity" not in cleaned.columns

    assert cleaned["wine_type"].tolist() == ["red", "red", "white"]
    assert cleaned["alcohol"].tolist() == [10.0, 12.0, 9.0]

    first_record = cleaned.to_dict("records")[0]
    assert isinstance(first_record["alcohol"], float)
    assert isinstance(first_record["quality"], int)

    assert summary.to_dict("records") == [
        {
            "wine_type": "red",
            "quality": 5,
            "wine_count": 2,
            "avg_alcohol": 11.0,
        },
        {
            "wine_type": "white",
            "quality": 6,
            "wine_count": 1,
            "avg_alcohol": 9.0,
        },
    ]

    assert metrics == {
        "records_read": 3,
        "records_rejected": 0,
        "records_kept": 3,
        "summary_groups": 2,
    }

# Invalid-data test: reject controlled bad values and verify the rejection count.
def test_invalid_or_missing_data():
    """Keep one valid record and reject every deliberately invalid record."""
    valid = make_raw_record("10", "5")
    rows = [valid]
    cases = [
        ("alcohol", ""),
        ("alcohol", "abc"),
        ("alcohol", "NaN"),
        ("alcohol", "inf"),
        ("alcohol", "-inf"),
        ("alcohol", "0"),
        ("alcohol", "101"),
        ("quality", "-1"),
        ("quality", "11"),
        ("quality", "5.5"),
        ("quality", "NaN"),
        ("density", ""),
    ]
    for column, value in cases:
        invalid = valid.copy()
        invalid[column] = value
        rows.append(invalid)

    raw_frames = {
        "red": pd.DataFrame(rows),
        "white": pd.DataFrame(columns=valid.keys()),
    }
    cleaned, summary, metrics = transform(raw_frames)

    assert metrics["records_read"] == len(cases) + 1
    assert metrics["records_rejected"] == len(cases)
    assert metrics["records_kept"] == 1
    assert cleaned["alcohol"].tolist() == [10.0]
    assert summary.to_dict("records") == [{
        "wine_type": "red", "quality": 5,
        "wine_count": 1, "avg_alcohol": 10.0,
    }]


# Schema test: reject missing fields and names that collide after normalization.
def test_invalid_schema():
    """Report a clear error for each unsupported input schema."""
    red = pd.DataFrame([make_raw_record("10", "5")])
    white = red.iloc[:0].copy()
    missing = red.drop(columns=["quality"])
    duplicate = red.copy()
    duplicate[" PH "] = duplicate["pH"]

    for frame, message in [
        (missing, "Missing required columns: quality"),
        (duplicate, "Duplicate column names after normalization"),
    ]:
        try:
            transform({"red": frame, "white": white})
        except ValueError as error:
            assert message in str(error)
        else:
            raise AssertionError("An invalid schema must raise ValueError")


# Empty-result test: stop explicitly when every input record is invalid.
def test_all_invalid_records():
    """Reject a dataset with no valid rows instead of producing normal output."""
    red = pd.DataFrame([make_raw_record("abc", "5")])
    try:
        transform({"red": red, "white": red.iloc[:0].copy()})
    except ValueError as error:
        assert "No valid records remain" in str(error)
    else:
        raise AssertionError("An all-invalid dataset must raise ValueError")


# Duplicate-policy test: retain equal measurements when no unique ID is available.
def test_duplicate_measurements_are_preserved():
    """Count both identical measurement rows, as documented by the pipeline."""
    row = make_raw_record("10", "5")
    red = pd.DataFrame([row, row.copy()])
    cleaned, summary, metrics = transform({
        "red": red, "white": red.iloc[:0].copy(),
    })
    assert len(cleaned) == 2
    assert metrics["records_rejected"] == 0
    assert summary.to_dict("records") == [{
        "wine_type": "red", "quality": 5,
        "wine_count": 2, "avg_alcohol": 10.0,
    }]


# Loading test: verify saved values, column order, precision, and directory creation.
def test_loading():
    """Save independently constructed tables and read their values back."""
    cleaned = pd.DataFrame([{
        "wine_type": "red", "quality": 5, "alcohol": 10.12345,
    }])
    summary = pd.DataFrame([{
        "wine_type": "red", "quality": 5,
        "wine_count": 1, "avg_alcohol": 10.12345,
    }])

    with TemporaryDirectory() as directory:
        output = Path(directory) / "new" / "nested"
        load(cleaned, summary, output)
        saved_cleaned = pd.read_csv(output / "wine_cleaned.csv")
        saved_summary = pd.read_csv(output / "wine_summary.csv")

        assert list(saved_cleaned.columns) == ["wine_type", "quality", "alcohol"]
        assert saved_cleaned.to_dict("records") == [{
            "wine_type": "red", "quality": 5, "alcohol": 10.12345,
        }]
        assert list(saved_summary.columns) == [
            "wine_type", "quality", "wine_count", "avg_alcohol",
        ]
        assert saved_summary.to_dict("records") == [{
            "wine_type": "red", "quality": 5,
            "wine_count": 1, "avg_alcohol": 10.123,
        }]
        assert (output / "wine_summary.csv").read_text() == (
            "wine_type,quality,wine_count,avg_alcohol\n"
            "red,5,1,10.123\n"
        )


# Output comparison helper: compare every column and parsed value with a fixed oracle.
def assert_output_matches_expected(output):
    """Read the checked-in expected files without regenerating them."""
    for filename in ["wine_cleaned.csv", "wine_summary.csv"]:
        actual = pd.read_csv(output / filename)
        expected = pd.read_csv(EXPECTED / filename)
        assert list(actual.columns) == list(expected.columns), filename
        assert actual.to_dict("records") == expected.to_dict("records"), filename


# Complete-pipeline test: compare real sample output with independent expected files.
def test_complete_pipeline():
    """Run all ETL stages and compare saved output and processing counts."""
    with TemporaryDirectory() as directory:
        output = Path(directory)
        metrics = run_pipeline(
            SAMPLE / "winequality-red.csv",
            SAMPLE / "winequality-white.csv",
            output,
        )
        assert metrics == {
            "records_read": 40,
            "records_rejected": 0,
            "records_kept": 40,
            "records_written": 40,
            "summary_groups": 8,
        }
        assert_output_matches_expected(output)
        assert pd.read_csv(output / "wine_cleaned.csv").shape == (40, 13)
        assert pd.read_csv(output / "wine_summary.csv").shape == (8, 4)


# Repeat-run test: verify that reruns overwrite rather than append to the CSVs.
def test_repeat_run():
    """Produce byte-identical CSV output when the same pipeline runs twice."""
    with TemporaryDirectory() as directory:
        output = Path(directory)
        arguments = (
            SAMPLE / "winequality-red.csv", SAMPLE / "winequality-white.csv", output,
        )
        run_pipeline(*arguments)
        first = {}
        for filename in ["wine_cleaned.csv", "wine_summary.csv"]:
            first[filename] = (output / filename).read_bytes()
        run_pipeline(*arguments)
        for filename, contents in first.items():
            assert (output / filename).read_bytes() == contents


# CLI success test: exercise the actual script, including an output path with spaces.
def test_cli_success():
    """Check successful command-line execution, metrics, and saved values."""
    with TemporaryDirectory() as directory:
        output = Path(directory) / "output with spaces"
        result = subprocess.run([
            sys.executable, str(ROOT / "src" / "pipeline.py"),
            str(SAMPLE / "winequality-red.csv"),
            str(SAMPLE / "winequality-white.csv"), str(output),
        ], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        assert "read=40 rejected=0 kept=40 written=40 groups=8" in result.stderr
        assert "Pipeline elapsed time:" in result.stderr
        assert_output_matches_expected(output)


# CLI failure test: ensure argument, file, schema, and data errors return failure.
def test_cli_failures():
    """Verify clear errors and absence of new output for invalid CLI inputs."""
    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        missing_columns = temporary / "missing-columns.csv"
        missing_columns.write_text("alcohol;quality\n10;5\n")
        invalid = temporary / "invalid.csv"
        pd.DataFrame([make_raw_record("abc", "5")]).to_csv(
            invalid, sep=";", index=False,
        )
        empty = temporary / "empty.csv"
        pd.DataFrame(columns=make_raw_record("10", "5").keys()).to_csv(
            empty, sep=";", index=False,
        )
        cases = [
            ([], "Usage:"),
            ([str(temporary / "missing.csv"), str(SAMPLE / "winequality-white.csv")],
             "Pipeline failed:"),
            ([str(missing_columns), str(SAMPLE / "winequality-white.csv")],
             "Missing required columns:"),
            ([str(invalid), str(empty)], "No valid records remain"),
        ]
        for number, (inputs, message) in enumerate(cases):
            output = temporary / f"output-{number}"
            arguments = inputs + [str(output)] if inputs else []
            result = subprocess.run([
                sys.executable, str(ROOT / "src" / "pipeline.py"), *arguments,
            ], capture_output=True, text=True)
            assert result.returncode != 0
            assert message in result.stderr, result.stderr
            assert not output.exists()


# Test runner: execute each registered test and report successful checks.
def main():
    if not __debug__:
        raise SystemExit("Run tests without -O: assertions must be enabled")

    tests = [
        test_extract,
        test_transformation,
        test_invalid_or_missing_data,
        test_invalid_schema,
        test_all_invalid_records,
        test_duplicate_measurements_are_preserved,
        test_loading,
        test_complete_pipeline,
        test_repeat_run,
        test_cli_success,
        test_cli_failures,
    ]

    for test in tests:
        test()
        print("PASS:", test.__name__)

    print("Checks passed:", len(tests))


# Script entry point: run checks when this file is executed directly.
if __name__ == "__main__":
    main()
