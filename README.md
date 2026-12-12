# Wine Quality ETL Pipeline

A containerized ETL pipeline that reads red and white wine data, validates and combines records, and summarizes average alcohol content by wine type and quality score.

## Architecture

![Wine Quality ETL pipeline architecture](assets/architecture.svg)

<details>
<summary>Mermaid source</summary>

```mermaid
flowchart TB
    Source["Repository sample files<br/>data/sample/winequality-red.csv<br/>data/sample/winequality-white.csv<br/>Format: semicolon-separated CSV"]

    subgraph Container["Docker Container"]
        Input["Bundled sample files<br/>/app/data/sample/"]
        Extract["Extract<br/>Read the two CSV files"]
        Transform["Transform<br/>Normalize column names and validate values<br/>Add wine type and combine records<br/>Calculate counts and mean alcohol by type and quality"]
        Load["Load<br/>Write cleaned and summary CSV files"]

        Input -->|"CSV files"| Extract
        Extract -->|"Raw DataFrames"| Transform
        Transform -->|"Cleaned and summary DataFrames"| Load
    end

    Output["Host directory: output/<br/>wine_cleaned.csv<br/>wine_summary.csv<br/>Files persist after container removal"]

    Source -->|"Copied during image build"| Input
    Load -->|"CSV files through the /app/output bind mount"| Output
```

</details>

The sample files are copied into the image during the build. At runtime, the pipeline writes results to `/app/output`, which is mounted from the host's `output/` directory. The output files remain available after the container exits.

## Build and run with Docker

Use a Bash-compatible terminal on macOS, Linux, or Windows with WSL. Run all commands from this repository's root directory. A working Docker engine is the only application prerequisite for the Docker workflow; host Python, uv, pandas, accounts, and API keys are not required.

With Rancher Desktop, start the application and use the **dockerd (moby)** container engine. Check the engine, build the image, and create the host output directory:

```bash
docker info
docker build -t wine-quality-etl:0.1.0 .
mkdir -p output
```

After that setup, one command runs the complete pipeline on the bundled sample:

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/output:/app/output" \
  wine-quality-etl:0.1.0
```

`--user` uses the host user's numeric UID/GID to write the host directory. The image's default user is the ordinary `app` user. `--rm` removes the container when it finishes; the mounted CSV files remain in host `output/`.

Building downloads the Python and uv images and the locked Python dependencies. The built pipeline and tests read local files and do not download data at runtime. On macOS, keep the project under a directory shared with Rancher Desktop, such as the user home directory; a VM-local `/tmp` mount can fail to expose host files.

## Automated tests

Run all automated checks inside the container with this separate command:

```bash
docker run --rm --entrypoint python \
  wine-quality-etl:0.1.0 tests/check_pipeline.py
```

Expected final output:

```text
Checks passed: 11
```

A successful run returns exit status `0`. A failed assertion stops the script and returns a nonzero status. Run without Python `-O`; the test runner rejects execution with assertions disabled. Tests use fixed local inputs and temporary output directories, so they do not overwrite host `output/`.

| Required category | Test | Verified behavior |
| --- | --- | --- |
| Extraction | `test_extract` | Both samples have 20 records, the expected fields, and known source values. |
| Transformation | `test_transformation` | In-memory records produce correct normalized fields, numeric types, wine labels, counts, and independently specified means. |
| Invalid or missing data | `test_invalid_or_missing_data` | Empty values, text, NaN, infinity, invalid alcohol ranges, and invalid quality scores are rejected and counted. |
| Loading | `test_loading` | Nested directories are created; saved fields and values are correct; summary alcohol is written with three decimals. |
| Complete pipeline | `test_complete_pipeline` | All stages produce the fixed expected CSVs and correct run counts. |

Six additional checks cover invalid schemas, all-invalid input, preserved duplicate measurements, repeated runs, CLI success, and CLI failures. Artificial test tables are created directly in Python; separate test CSV fixtures are not needed. Tests read the committed `expected/` files without regenerating them from the code under test.

## Input data and transformation rules

The sample consists of the first 20 records of each original red and white Wine Quality CSV, including the original headers and semicolon separator. See [data/SOURCE.md](data/SOURCE.md) for download URLs, authors, license, and sample-selection details. These first records are a reproducibility sample rather than a representative random sample.

The pipeline applies the following rules:

1. Read both CSVs as strings with `sep=";"`.
2. Trim column names, lowercase them, and replace spaces with underscores. Reject missing required fields and names that collide after normalization.
3. Convert all 12 original fields to finite numeric values. Reject a row when any required value is empty, nonnumeric, NaN, or infinite.
4. Require an integer `quality` from 0 through 10 and `alcohol` greater than 0 and at most 100. Store accepted quality scores as integers.
5. Add `wine_type` as `red` or `white`, then combine records in red-first input order.
6. Preserve identical measurement rows because the source has no unique sample identifier establishing that they are duplicate observations.
7. Group by wine type and quality, count records, and average alcohol. Sort summary groups by type and quality.
8. Save the cleaned measurements without deliberate rounding, and write summary averages with three decimal places.

Source code is organized into `extract()`, `transform()`, and `load()`, with small transformation helpers. `run_pipeline()` composes all three stages; `main()` handles CLI arguments, logging, and exit status. English section comments explain each responsibility.

Missing files, missing required columns, malformed CSVs, incorrect CLI arguments, and an input with no valid records return a clear error and nonzero status. Individual invalid records are rejected while valid records continue through the pipeline. Input validation completes before output writing begins. Existing output from a previous successful run is retained when input processing fails.

## Output and expected result

| Host file | Content for the bundled sample |
| --- | --- |
| `output/wine_cleaned.csv` | 40 accepted records, 13 columns: `wine_type` and the 12 normalized source fields. |
| `output/wine_summary.csv` | 8 groups, with `wine_type`, `quality`, `wine_count`, and `avg_alcohol`. |

The fixed summary is:

```csv
wine_type,quality,wine_count,avg_alcohol
red,4,1,9.000
red,5,14,9.579
red,6,2,9.500
red,7,3,10.000
white,5,5,10.340
white,6,12,9.842
white,7,2,11.900
white,8,1,12.800
```

Read the saved result from the host after the container exits:

```bash
cat output/wine_summary.csv
```

Logs report records read, rejected, kept, and written, summary groups, and elapsed seconds. For this sample, the final count message is:

```text
INFO: read=40 rejected=0 kept=40 written=40 groups=8
```

Elapsed time varies. Repeated runs overwrite the same two files rather than appending records. `run_pipeline()` returns its metrics only after the load stage succeeds. The independent fixed expectations are stored in `expected/wine_cleaned.csv` and `expected/wine_summary.csv`.

## Local development with uv

The project uses Python 3.13, pandas, and Python's standard library. No test framework is required. The checked-in `uv.lock` fixes dependency versions.

```bash
uv sync --locked
uv run --locked python src/pipeline.py \
  data/sample/winequality-red.csv \
  data/sample/winequality-white.csv \
  output
PYTHONPATH=src uv run --locked python tests/check_pipeline.py
```

The CLI accepts three positional arguments:

```text
pipeline.py RED_CSV WHITE_CSV OUTPUT_DIR
```

`uv sync --locked` and the Docker dependency installation check that the lock file matches the project configuration. Keep `.python-version`, `pyproject.toml`, and `uv.lock` in version control. Recreate `.venv/` on each machine rather than copying it.

## Project layout

```text
project-01-wine-etl/
├── README.md
├── VALIDATION.md
├── LICENSE
├── Dockerfile
├── .dockerignore
├── .gitignore
├── .python-version
├── pyproject.toml
├── uv.lock
├── src/pipeline.py
├── tests/check_pipeline.py
├── assets/architecture.svg
├── data/SOURCE.md
├── data/sample/winequality-red.csv
├── data/sample/winequality-white.csv
├── expected/wine_cleaned.csv
└── expected/wine_summary.csv
```

Generated `output/`, original downloads in `data/raw/`, Python caches, and `.venv/` are ignored by Git. The fixed samples and expected outputs are included. No credentials or environment-variable configuration are required, so there is no `.env.example`.

See [VALIDATION.md](VALIDATION.md) for the checks actually performed on the completed project.

## Credits and licenses

- Data: Cortez, P., Cerdeira, A., Almeida, F., Matos, T., and Reis, J. (2009). [Wine Quality](https://doi.org/10.24432/C56S3T), UCI Machine Learning Repository. Data license: CC BY 4.0.
- Project code: MIT; see [LICENSE](LICENSE). This code license does not replace the data license.
- Course patterns: [DS2022 scripting](https://github.com/ksiller/DS2022/tree/main/class/03-scripting), [container class](https://github.com/ksiller/DS2022/tree/main/class/09-containers), [Lab 09](https://github.com/ksiller/lab-09-containers), and [function checks](https://github.com/ksiller/DS2022/tree/main/class/14-tests).
- Architecture: created from the Mermaid source above and exported as SVG using the Mermaid Live Editor.
- AI assistance: an AI assistant was used for explanations, implementation, debugging, documentation, and validation during development.
