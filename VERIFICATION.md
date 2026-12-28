# Release verification

The following checks ran on Linux x86-64 against the code and data at dd9471e. The subsequent documentation commit adds this record and the README.

| Check | Observed |
| --- | --- |
| Environment | Fresh Python 3.12.14 virtual environment, installed pinned NumPy 2.3.5, pip check clean |
| Data | Both upstream archives rebuilt independently by prepare.py and both CSV checksums matched |
| Correctness | 10 unittest cases passed, including tied CDF and direct kernel formulas, classifier split inversion, tied AUC, Holm cutoffs, constants, narrow ranges, sparse slices, malformed bodies, persistence and replay |
| Browser | Playwright 1.62.0 with installed Chromium 156.0.8078.79 in the separate browser test environment passed. Checked feature selection, bin focus, changing samples, reload, JSON exports, CSV rejection and recovery, saved reports, benchmark and page widths of 390, 768 and 1280 pixels |
| Evaluation | Clean source extraction, three workers, 53.7 seconds. Full replay was byte-identical. The null, strong-shift and sequential budget checks all passed |
| Source | Ruff check passed, browser JavaScript parsed and ran. No runtime build step |

Recorded SHA256 of evaluation.json is `e83464279e77c7625dc41142b4688bc217280517893f47d77ee4472d49c9e25d`.

The gross inflation checks are regression guards. They do not certify nominal 5% calibration. The largest primary single-look null frequency was 16/300. The largest frequency among the three individual methods under the null was 20/300. Both strong-shift cells at 128 rows per side reached 300/300 combined detections. The largest final budgeted rate was 8/400. All per-cell intervals remain available in evaluation.json.
