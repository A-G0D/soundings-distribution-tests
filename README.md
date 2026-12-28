# Soundings

A local two-sample detector for small numeric tables. It asks whether two groups of independent observations plausibly came from the same distribution, then shows which measurements or slices deserve inspection. A positive result says nothing about cause, downstream loss or whether an intervention is warranted.

## Run

Use Python 3.12 on Linux. From the extracted project directory, run the following commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Visit http://127.0.0.1:8765 in a browser on the same machine. Everything runs locally after installation. Stop with Ctrl+C. The lightweight HTTP server is for a single trusted user on loopback. Keep it off public networks.

* **Comparison** starts with a simulated measurement offset. Select a feature for its paired histogram, sample means, maximum CDF gap and lower/upper slice diagnostics. Try *Broken dependence* to see why a global alarm can coexist with weak marginal evidence.
* **CSV pair** accepts two UTF-8 comma-delimited files with matching headers in the same order, 16–256 rows per side, 2–12 numeric columns, up to 100 KB each in the browser. Use only non-sensitive independent rows. Exclude IDs and labels. Put the planned slicing feature first. Use ASCII letters, digits, spaces, underscores, periods or hyphens in unique headers of up to 32 characters, starting with a letter. Supply finite values in [−10⁹, 10⁹]. Missing values, categorical columns, paired samples and dependence over time are outside scope. Preprocessing choices can introduce or erase shifts.
* **Save report** writes to reviews.sqlite (override with --db). Identical reports share one ID. The server saves aggregates only on request. Headers, hashes, bin edges and small counts can still reveal information. Keep the original input files for replay.
* **Benchmark** gives rejection frequencies and uncertainty at three sample sizes. The sequential panel always uses 32 per side. Export JSON downloads the complete benchmark from that tab or the full current comparison from Comparison.

## Findings

[The evaluation plan](PROTOCOL.md) was recorded before the run. [All results](evaluation.json) include counts and 95% Wilson intervals. Each entry below uses 300 paired-method trials with 64 rows per side. Percentages in the first three columns are individual test rejection rates at 5%. The last is the probability of any rejection after Holm correction.

| Dataset and comparison | Max KS | MMD² | Kernel AUC | Holm alarm |
| --- | ---: | ---: | ---: | ---: |
| Raisin, random split | 4.0% | 5.3% | 3.7% | 2.3% |
| Raisin, +0.35 SD | 34.0% | 16.0% | 24.0% | 23.7% |
| Raisin, shuffled Perimeter | 3.7% | 41.3% | 93.7% | 88.7% |
| Dry Bean, random split | 4.7% | 5.7% | 3.7% | 3.0% |
| Dry Bean, +0.35 SD | 33.0% | 13.0% | 21.0% | 26.7% |
| Dry Bean, shuffled Perimeter | 4.7% | 43.3% | 95.3% | 89.7% |

**The best test depended on the change.** Max KS was especially sensitive to isolated Extent offsets. A shuffled Perimeter kept its entire incoming marginal distribution intact. Kernel AUC picked up the resulting damage to strong geometric relationships. With 32 per group, even its rejection rates for that change dropped to 46% and 53%. A +0.35 SD offset at that size triggered the combined alarm in only 33/300 and 26/300 trials. Failure to reject is weak evidence of stability.

**Localization can help when an overall change is diluted.** At 64 per side, the +1 SD offset restricted to low Area triggered the global alarm in 201/300 and 202/300 trials. The separate prespecified lower-slice Extent diagnostic flagged 284/300 and 291/300, including any ineligible draws as misses. Under the null it flagged 3/300 and 1/300. These numbers describe one target diagnostic, not the error probability of inspecting all diagnostics.

**Real splits were easy.** Kecimen vs Besni and SEKER vs SIRA each yielded 300/300 combined alarms even at 32 per side. Variety never enters the feature matrix. Both datasets describe image-derived grain geometry. Neither has an operational timeline. The experiments provide limited evidence about other domains, weak naturally occurring changes or new acquisition conditions.

**Repeated testing matters.** Over ten looks at the same reference, at least one false alarm occurred in 96/400 Raisin streams (24.0%, interval 20.1–28.4%) and 94/400 Dry Bean streams (23.5%, 19.6–27.9%). Dividing a 5% budget equally across ten looks reduced that to 7/400 (1.75%, 0.85–3.57%) and 8/400 (2%, 1.02–3.90%). The union bound requires valid marginal tests but no independence across looks. Each budgeted first-step threshold equals the permutation floor of 1/600, so discreteness can make the procedure conservative. We did not measure detection delay or validate unbounded surveillance.

## Method and assumptions

1. **Max KS** takes the largest two-sided empirical CDF distance across columns. Count only ends of tied value blocks. Its permutation distribution incorporates multiplicity and correlation across features.
2. **Gaussian MMD²** uses the biased V-statistic including diagonal terms, with weights +1/n and −1/m and kernel exp(−‖x−y‖²/(2d)) in d pooled-standardized coordinates. The scale is label invariant. Redundant geometry columns can overweight size. See [Gretton et al.](https://jmlr.org/papers/v13/gretton12a.html).
3. **Kernel AUC** shuffles within each sample and fits kernel ridge on the first floor(half) of each. Training-only standardization, the same Gaussian kernel, targets +1/n_train and −1/m_train, and diagonal regularization 0.1 are fixed. Scores on unused rows are ranked with midranks. High reference-positive AUC provides one-sided evidence. Only held-out labels are permuted, conditional on the trained score. This adapts the classifier test of [Lopez-Paz & Oquab](https://arxiv.org/abs/1610.06545). MMD statistics and classifier scores are rounded to 12 decimals for ties. Standard deviations below or equal to 10⁻¹² use divisor 1.
4. **Calibration** assumes exchangeability of sample labels under equality of the joint distributions. Preserve group sizes and count scores at least as extreme as observed, including the observed labeling once alongside B random draws. Thus p = (1 + exceedances)/(B + 1). B is 599 for speed in evaluation and 1,199 for review. The individual 5% cutoff is the order statistic at ascending rank 0.95(B + 1), with strict exceedance. The primary alarm uses [Holm](https://www.jstor.org/stable/4615733) across the three p-values, so its first step requires p ≤ 0.05/3. Permutation background from [Hemerik & Goeman](https://arxiv.org/abs/1411.7565). Different seeds can change near-boundary decisions. Picking seeds or repeatedly choosing new comparisons invalidates single-look error claims.
5. **Diagnostics** compare each KS to the maximum-statistic null. Two slices divide Area at the development median or the first CSV field at the pooled median, independent of labels. Within each, permute labels preserving counts and use the maximum KS over all remaining columns. Double those p-values, capped at one, for two slices. Skip a slice below eight rows on either side. These are exploratory families under joint exchangeability. There is no single correction spanning the global decision, all features and all slices, nor any guarantee for arbitrary post-selection.

Rows recur across resampling trials, each with a fresh deterministic random stream. Intervals describe Monte Carlo uncertainty conditional on the fixed extracts. They do not quantify generalization to fresh datasets or provide paired tests of method superiority. See [data credits and original papers](data/NOTICE.md). NumPy 2.3.5 is the sole runtime dependency, installed separately under its BSD license with bundled component notices. No external weights, hosted models, fonts, scripts or graphics ship with the app.

## Reproduce and verify

```sh
sha256sum -c data/checksums.txt
python -m unittest -v
python benchmark.py --check
python app.py --verify soundings-raisin-42.json
python app.py --verify soundings-custom-42.json --reference a.csv --incoming b.csv
```

The last two commands expect exported examples from the browser. Keep file bytes, row order, seed, runtime and platform fixed for exact comparison. Floating-point libraries can vary across machines. The benchmark check recomputes all 36 cells and 800 ten-look streams, checks every output byte and enforces the numerical gates. Without --check it writes evaluation.json. Use --workers 1 to limit concurrency. For optional end-to-end testing, install Playwright for Python in a test environment with Chromium already available, set CHROMIUM to the executable if needed, and run python browser_test.py. This uses a temporary SQLite file.

## Local API

POST JSON to /api/review for a transient report or /api/reports for a stored report ID. Both take the same input. GET /api/reports lists IDs, GET /api/reports/{id} returns the report, and GET /api/evaluation returns the full benchmark. Requests are limited to 512,000 bytes. Built-in cases are null, weak, strong, local, shuffle and real. Sizes are 32, 64 and 128. For CSV pairs, send reference and incoming strings and seed only.

```sh
curl --fail -H 'Content-Type: application/json' \
  -d '{"dataset":"raisin","case":"local","n":64,"seed":42}' \
  http://127.0.0.1:8765/api/review > example.json
python app.py --verify example.json
```

In a report, feature arrays follow input order. Slice arrays exclude the first column. All mean changes are incoming minus reference. Each histogram uses 20 pooled equal-width bins with the last edge included.
