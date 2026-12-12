# Data source and fixed sample

- Dataset: Wine Quality, UCI Machine Learning Repository.
- Authors: P. Cortez, A. Cerdeira, F. Almeida, T. Matos, J. Reis (2009).
- Dataset page: https://archive.ics.uci.edu/dataset/186/wine+quality
- DOI: https://doi.org/10.24432/C56S3T
- Data license: Creative Commons Attribution 4.0 International (CC BY 4.0).
- Red CSV: https://archive.ics.uci.edu/ml/machine-learning-databases/wine-quality/winequality-red.csv
- White CSV: https://archive.ics.uci.edu/ml/machine-learning-databases/wine-quality/winequality-white.csv
- Sample: header plus the first 20 data records from each original CSV, in original order.
- Each record in these numeric source files occupies one line; `head -n 21` preserves 20 records and the header.
- Sample files keep the original semicolon delimiter. No sample values are edited.
- Combined sample size: 40. Original files contain 1,599 red and 4,898 white records.
- These first records are a reproducibility sample, not a representative random sample.
- Artificial test records are created in memory by `tests/check_pipeline.py`; they are edited examples, not additional UCI observations.
- The fixed cleaned expectation was independently prepared using Python's standard CSV reader and writer. The summary expectation contains independently checked values. Tests read these files without regenerating them through the pipeline.

The MIT license in the repository root applies to project code. The dataset retains its separate CC BY 4.0 license.
