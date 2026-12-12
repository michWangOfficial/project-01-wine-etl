# Wine Quality ETL Pipeline

This Dockerized pipeline reads fixed [UCI Wine Quality samples](data/SOURCE.md) with 20 red and 20 white wine records. It normalizes column names, validates numeric values, combines the records, and computes counts and mean alcohol by wine type and quality score.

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

## Run with Docker

Start Docker and run these commands from the repository root in a Bash-compatible shell. Building requires internet access. The image includes the samples and Python dependencies.

```bash
docker build -t wine-quality-etl:0.1.0 .
mkdir -p output
```

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/output:/app/output" \
  wine-quality-etl:0.1.0
```

The bind mount keeps `output/wine_cleaned.csv` and `output/wine_summary.csv` on the host after the container exits. The expected outputs contain [40 cleaned records](expected/wine_cleaned.csv) and [8 summary groups](expected/wine_summary.csv). For example, the 14 red wines scored 5 average 9.579% alcohol.

## Run the tests

```bash
docker run --rm --entrypoint python \
  wine-quality-etl:0.1.0 tests/check_pipeline.py
```

The 11 checks cover extraction, transformation, invalid inputs, saved files, and the complete pipeline. The script prints `Checks passed: 11` on success and returns a nonzero exit status on failure.

## Credits and licenses

- Data by Cortez, P., Cerdeira, A., Almeida, F., Matos, T., and Reis, J. (2009). [Wine Quality](https://doi.org/10.24432/C56S3T), UCI Machine Learning Repository. Licensed under CC BY 4.0.
- Project code is licensed under MIT. [LICENSE](LICENSE)
- Course references include [DS2022 scripting](https://github.com/ksiller/DS2022/tree/main/class/03-scripting), [container class](https://github.com/ksiller/DS2022/tree/main/class/09-containers), [Lab 09](https://github.com/ksiller/lab-09-containers), and [function checks](https://github.com/ksiller/DS2022/tree/main/class/14-tests).
- The architecture diagram was exported from Mermaid Live Editor.
- AI assistance: codex is used for explaining, compiling the mermaid chunk from my drawn pipeline, debugging the code and formatting stuff like LICENSE, etc.
