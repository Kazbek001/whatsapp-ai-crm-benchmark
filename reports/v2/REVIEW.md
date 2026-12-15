# What the benchmark establishes

**The original Qwen result survives a numerical audit. Its scope is narrow.** Qwen beat an English keyword baseline that predicted fallback on 390 of 396 evaluation attempts. A comparison with the revised multilingual rules remains unmeasured. On newly written challenges, revisions to the multilingual rules yielded one additional correct response out of 36.

## Academic changelog

The revision preserves the original Java study, adds a tested Python reimplementation and strengthens multilingual intent routing. A fixed multilingual workload replaces the English-only load sample. Strict output checks, complete paired-event validation, query-level uncertainty estimates and independent recomputation make failures and denominators auditable. A separate diagnostic set exposes sensitivity to wording. The study still requires an externally authored holdout and a new paired Qwen run.

## Historical verification

The GitHub checkout at 9f28e93e51e080e5ae257325aa82cf3574c01e79 was clean. It contained the Java project and v1 results. The supplied ZIP contained a Python v2 tree without Git history. The v1 log and metadata in both sources were byte-identical. The integrated project stores each once in data/raw. The original Task 3 report, notebook, figures, Java classifier, prompt, sample files and historical tables remain unchanged. No IEEE manuscript was present.

The historical capture has 808 records, including 16 warm-ups and 792 evaluation attempts. At concurrency one each system received 108 questions three times. The following are recomputed from the saved log, without rerunning the model.

| Historical metric | Original Java | Local Qwen |
|---|---:|---:|
| Correct | 54/324 | 126/324 |
| Accuracy and 95% interval | 16.67% [10.19, 24.07] | 38.89% [29.63, 48.15] |
| Errors | 0/324 | 9/324 |
| Successful median, ms | 0.0615 | 323.32 |
| Successful mean ± sample SD, ms | 0.0843 ± 0.1078 | 330.40 ± 48.88 |
| Successful P95 / P99, ms | 0.1639 / 0.4134 | 421.82 / 462.08 |
| Exact reference matches | 0/18 | 15/18 |
| False reference positives | 0 | 3 |

Qwen gained 22.22 percentage points (paired 95% interval 8.33 to 35.19). First-repeat discordances were 42 versus 18. The one-sided exact McNemar p-value was 0.0013352. The historical direction is consistent with the written research question. Its choice before viewing outcomes cannot be verified. The interval includes gains below the 10-point practical target. P95 and error rate met the descriptive limits. Reference completeness missed 90%. Qwen had zero correct support and fallback classifications. The nine primary errors carry only ValueError in the log. More precise causes cannot be reconstructed from it.

All 54 correct Java attempts were fallback. A constant fallback classifier has the same accuracy on this balanced sample. The Java smoke test's 10/10 therefore says little about the broader task. Historical c=1 and c=2 load results describe 24 English questions. They cannot establish multilingual scaling.

## Before and after

One prediction per question from each Python classifier. The before columns use the original package from the upload. The challenge was written after freezing the revised rules by the same reviewer who read the original corpus. It probes predictable weaknesses and has no independent gold-label adjudication.

| Synthetic set | Python legacy | Uploaded multilingual | Revised multilingual |
|---|---:|---:|---:|
| Original development | 7/36 | 36/36 | 36/36 |
| Additional development contrasts | 2/18 | Unmeasured | 17/18 |
| Reused evaluation | 18/108 | 68/108 | 106/108 |
| New challenge | 6/36 | 17/36 | 18/36 |

| Reused intent, 18 each | Uploaded | Revised |
|---|---:|---:|
| Pricing | 15 | 18 |
| Business hours | 14 | 17 |
| Sales | 11 | 18 |
| Information | 3 | 17 |
| Support | 11 | 18 |
| Fallback | 14 | 18 |

The familiar set yielded 38 gains and zero losses, or +35.19 points (descriptive paired bootstrap interval 26.85 to 44.44). The new set yielded two gains and one loss, or +2.78 points (−5.56 to 13.89). Those are comparisons between revisions of Python multilingual rules. Neither interval measures generalization after development exposure.

The revised router missed a request about calling after six and a Salesforce integration question on the 108. It also missed a team helpline timing question in development. On the challenge it missed fifteen indirect in-domain messages, including “Where do you store the backups?”, and routed three unrelated questions by misleading keywords. Each challenge intent scored 3/6. Do not revise the rules against these errors and then present this set as unseen.

## New offline capture

The measured host reported an Intel Xeon Platinum 8573C, three visible CPUs and a two-CPU cgroup quota. Python 3.12.14 ran both in process. The capture has 960 records, 24 warm-ups and 936 evaluated attempts. At concurrency one, the revised rules scored 58/60 English, 30/30 Russian and 18/18 Kazakh unique questions. The matched load subset includes one reference-bearing message. Six reference-bearing messages occur in the primary sample.

| Primary metric | Python legacy | Python multilingual v2 |
|---|---:|---:|
| Correct | 54/324 | 318/324 |
| Accuracy and 95% interval | 16.67% [10.19, 24.07] | 98.15% [95.37, 100] |
| Errors | 0/324 | 0/324 |
| Median, ms | 0.00682 | 0.06111 |
| P95 / P99, ms | 0.00781 / 0.01246 | 0.09804 / 0.12835 |
| Reference matches | 0/18 | 18/18 |
| False reference positives | 0 | 0 |

| Matched median, ms, 72 attempts per cell | c=1 | c=2 | c=4 |
|---|---:|---:|---:|
| Python legacy | 0.00695 | 0.00449 | 0.00659 |
| Python multilingual v2 | 0.06269 | 0.04215 | 0.04976 |

All matched attempts succeeded. Short calls are sensitive to scheduling and cache state. A lower median at two workers does not establish a speedup. The complete quantiles, intervals and counts are in offline/tables/metrics_summary.csv. The v2 JSONL and metadata are beside this report. Figures are available in PDF and 300 DPI PNG.

The revised versus legacy Python difference was +81.48 points (95% paired interval 74.07 to 88.89). The exact two-sided McNemar p-value was 6.46 × 10⁻²⁷ for 88 versus zero first-repeat discordances. There is one pair in this run. This describes separation from a weak comparator on familiar questions. It cannot resolve the Qwen research question. The 18 reference attempts cover only six unique messages and represent string extraction alone.

Intervals use 2,000 query-cluster resamples at seed 42 and keep repeats together. Failure attempts remain incorrect, successful calls supply latency, and exact tests use repetition one. See docs/protocol.md for assumptions, ordering effects, validation and multiple comparisons.

## Findings and fixes

| Finding | Change and evidence |
|---|---|
| First four rows per intent were all English | Sample by intent and language from sorted IDs with seed 42. Four per intent and eight per language. Rotate extra slots across 18 cells. The same 24 IDs and relative order appear at c=1, 2 and 4. |
| Python port was labeled Java in plots | Separate runtime labels and timings. Check all 396 logged Java predictions and 144 live Java outputs against the port. |
| Broad substring matches, sparse information cues and no local denial handling | Normalize Unicode and punctuation, bound stems, weight product capabilities, distinguish failures and suppress explicit denials. Inspect feature scores through MultilingualRules.scores. |
| Unknown labels could break reply lookup | Validate both service paths. Surface typed failures when recovery also fails. Preserve failed attempts in measurement. |
| Invalid model objects and falsy references could pass | Validate the response envelope and exact JSON keys, reject duplicate payload fields and non-string values. Retain categorized transport, timeout, parse and schema diagnostics. |
| Lowercase and multiple references were unspecified | Canonicalize the first standalone ASCII reference. Test punctuation, embedded text, malformed values and unrelated numbers. |
| Missing whole pairs or inconsistent truth could pass | Check the complete planned event sequence, field set, hash, labels, repetitions, statuses and positive finite durations. |
| A new run could overwrite the old capture | Use fresh names, exclusive partial files and no-replace publication. Each v2 run records source, data, configuration and log hashes. |
| Global summaries could contaminate plots | Compute figures from the specified validated log. Separate primary and matched rows. Include rates, uncertainty and tails. |
| Three directional comparisons risk inflated type I error | Retain one-sided values for traceability. Report two-sided exact values and Holm-adjusted results within each run. |
| CI only ran a Java smoke workflow on main | Add offline Python CI with lint, HTTP fixtures, live Java equivalence, full collection, analysis, figures and independent verification. Close mock sockets. |

## Verification and remaining work

* Original ZIP suite passed 10/10, with a socket warning. Revised discovery passed 28/28, including 26 unit or fixture tests and two integration tests. The two integration tests also passed independently. One goes through a temporary mock HTTP server and intentionally malformed responses. The other runs the offline collector and tests corruption and overwrite refusal.
* Ruff 0.11.12 and Python compileall passed. The original Java smoke program scored 10/10 under OpenJDK 21. The Java stream agreed with the Python legacy classifier on 108 evaluation and 36 original development messages. No duplicate Java implementation of the new patterns was introduced. Such a port would add a separate regex and Unicode implementation without resolving the weak-comparator problem.
* The Python Docker test run passed 28/28 with a temporary build-time CA mount for this cloud proxy after the default build failed TLS verification. The repository keeps standard certificate checks. Hosted GitHub Actions and the Maven container were not run here.
* Checked CSV widths, fixed evaluation strata and original file hashes. Repeating the offline runner reproduced all 960 events after excluding elapsed time. Independent aggregation with Python statistics and exact binomial sums reproduced the v1 and offline v2 tables and paired results. All five new figure layouts were visually checked.
* The configured original localhost endpoint refused connection. No llama-server executable or local GGUF was available. A real v2 Qwen run, Qwen multilingual load measurements and the new three-way comparison remain pending. Mock predictions are excluded from research artifacts. No production CRM, live WhatsApp, external labels or independent holdout were tested.
* Preserve the historical table and narrow the paper's interpretation to the observed Java comparator. Place v2 in a separate exploratory section. Do not pool historical Qwen with current Python timings. For a confirmatory follow-up, freeze systems, test direction and thresholds before scoring. Have independent bilingual reviewers author and adjudicate new cases, separate paraphrase families, increase reference coverage and collect all systems on one host. Keep historical and revised comparisons distinct.

## Reproduction and Git

The root README contains complete setup, original scoring, offline collection, analysis, plotting and future llama.cpp commands. The accompanying changed-files list is relative to the original GitHub checkout. The source ZIP contains the combined working tree without .git or model binaries. The patch can be applied to a clean checkout at the base revision. No commit, history edit or push was made.

Suggested commit message

```text
Integrate multilingual Python benchmark with validated paired runs and preserve v1 evidence
```
