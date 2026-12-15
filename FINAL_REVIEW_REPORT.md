# Final research review · WhatsApp AI CRM Benchmark v2

**On 72 frozen synthetic messages, the final multilingual rules classified 45 correctly on the first pass, local Qwen classified 28 and the Python legacy router classified 12.** The multilingual router exceeded Qwen by 23.61 percentage points in this experiment. The panel was AI-authored with knowledge of the task and lacks independent human adjudication. Treat the comparison as exploratory.

[Reproduction guide](REPRODUCTION_GUIDE.md) · [Academic changelog](FINAL_CHANGELOG.md) · [Protocol](docs/protocol.md) · [Test transcript](reports/final/verification.txt)

## Evidence boundary

Work started from the extracted CRM-v2.zip, SHA-256 `4150d0a81767bb545f0c523b9afcd9f05dc4c54efbdcf240de3bfd518acc0323`. Its 93 files consisted of 91 project files plus the earlier review and Git patch. The new ZIP packages the corrected project. The two earlier standalone delivery files remain in the original ZIP. No old checkout was substituted. The archived experiment files and Java source were compared byte for byte with that ZIP. No manuscript, historical table or evaluation label was edited.

Before editing, discovery passed 28/28 tests. Re-scoring reproduced legacy 18/108, incoming multilingual 106/108 and challenge 18/36. All 16 recorded input hashes matched the incoming snapshot. Its offline metadata lists two rule systems. The inherited verifier reproduced historical and offline summaries and paired results. The historical result of 126/324 for Qwen versus 54/324 for Java remains accurate. Java returned fallback on 390/396 evaluated requests across loads. That study cannot establish superiority over multilingual rules.

## Five issues and their resolution

| Issue | Change | Evidence |
|---|---|---|
| Evaluation exposure | Explicit data roles and annotation policy, frozen classifier and dataset manifests, new 72-message panel and complete error exports | [Policy](docs/annotation.md), [inputs](data/holdout/), [first predictions](reports/final/paired/tables/first_predictions.csv) |
| Unfamiliar phrasing | Added compact multilingual features for account recovery, data practices, availability, billing and commercial contact. Removed locally declined contact requests before scoring. Exposed matched spans and weights. | Reviewer examples R01–R04 reproduced all four failures before editing. All four now pass under the documented policy. |
| Real Qwen comparison absent | Downloaded the pinned official model and b6500 CPU release, verified both hashes, checked alias, path, build and slots and ran the full paired study | [Run metadata](reports/final/paired.metadata.json), [launch record](reports/final/environment/launch.txt), [raw requests](reports/final/paired.jsonl) |
| Barrier exception before measurement | Bounded wait inside protected code, callback to release peers when a worker or submission fails, ordered error events with original keys. Untimed attempts have null latency. | Seven concurrency cases plus an offline round trip with 288 synchronization failures injected. These are tests only. |
| Source identity unchecked | Compare every recorded source, config and prompt with the current file set by default. Report changed, missing and new files. An explicit archive mode warns while enforcing data, schedule and log checks. | Nine integrity tests. Historical v2 analysis emitted the expected mismatch warning and reproduced the old summary exactly. |

## Data separation and descriptive regression checks

| Panel | Role | Incoming multilingual | Final multilingual |
|---|---|---:|---:|
| Original development | Prior tuning and diagnostics | 36/36 | 36/36 |
| Contrast examples | Prior debugging | 17/18 | 18/18 |
| New routing cases | Current development, including the four review cases | 7/24 | 24/24 |
| Historical 108 | Exposed regression set | 106/108 | 106/108 |
| Original challenge | Previously inspected stress test | 18/36 | 20/36 |
| New synthetic panel | Frozen exploratory diagnostic | 33/72 | 45/72 |

Incoming development and contrast values are from the retained per-query CSVs. The two historical evaluation results were checked directly against the incoming code. The incoming holdout score is a supplemental one-pass re-score of that package, separate from the three-system experiment. Twelve predictions changed from incorrect to correct, with zero regressions on this panel. It is a descriptive observation, without a confirmatory claim about the revision.

The earlier development process exposed the 108 questions and outcomes. Overlapping topics and an inherited reference shared with development further limit interpretation. The 98.15% result measures performance on familiar text. No changes in this audit were selected using either historical test set. The challenge had already been read and discussed. Both inherited evaluation CSVs are unchanged.

The final classifier was frozen before the reviewer generated the new panel. Each intent has four English, four Russian and four Kazakh items. Messages include indirect requests, ambiguity, declined topics and out-of-domain collisions. The file checksum was recorded before evaluation. No classifier changes followed. The classifier and question checksums are:

```text
876111cca2c38ff69caf8576abc638851f3b91ba8471be629668b3b5396471e9  assistant/rules.py
055d58c93e43c7ef1475c0f05b3ad67c895c4797b707d68280e057b83d3c5891  data/holdout/questions.csv
```

The consistency check found 304 distinct IDs and normalized texts across seven canonical input files. The two v1 sample mirrors were verified separately. A supplementary character-similarity scan found related themes, including requests for creative writing in E106 and H069. Text uniqueness cannot establish semantic independence. The same AI reviewer designed both rules and panel. The checksums document the bytes but cannot prove an independent timestamp or unbiased sampling.

## Paired results

The real run contains 1,116 events, comprising 36 warm-ups and 1,080 evaluation attempts. Each system received 72 primary questions three times and the same 24 IDs three times at each higher load. The matching c=1 subset comes from the primary pass. Every failure counts as incorrect. Only successful calls enter the latency summaries.

| Primary metric | Python legacy | Python multilingual | Local Qwen |
|---|---:|---:|---:|
| Correct / 216 | 36 | 135 | 84 |
| Accuracy and 95% interval | 16.67% [8.33, 26.39] | 62.50% [51.39, 73.61] | 38.89% [27.78, 50.00] |
| Request errors | 0 | 0 | 12 (5.56%) |
| Successful calls | 216 | 216 | 204 |
| Mean ± sample SD, ms | 0.00772 ± 0.01009 | 0.09273 ± 0.16738 | 1105.21 ± 176.54 |
| Median, ms | 0.00564 | 0.07163 | 1094.60 |
| P25–P75, ms | 0.00480–0.00706 | 0.05897–0.08419 | 989.29–1227.48 |
| P95 / P99, ms | 0.02172 / 0.04598 | 0.16460 / 0.39798 | 1378.30 / 1491.58 |
| Correct required references | 0/18 | 18/18 | 3/18 |
| False reference positives | 0 | 0 | 3 |

The new and historical Qwen percentages happen to match. The datasets, reference behavior, machine, runner validation and successful-call durations differ. Historical Qwen had 15/18 correct reference attempts. The new experiment had six distinct reference-bearing messages and only one was extracted correctly across all three repeats. All 12 primary validation errors came from invalid reference strings across four IDs. Three IDs lost their REF prefix and one produced an unrelated number. Separate valid-looking false positives all occurred on the same non-reference query. No actual CRM persistence was tested.

| Correct per intent, out of 36 attempts | Legacy | Multilingual | Qwen |
|---|---:|---:|---:|
| Pricing | 3 | 24 | 36 |
| Business hours | 0 | 18 | 15 |
| Sales | 3 | 21 | 12 |
| Information | 0 | 21 | 18 |
| Support | 0 | 27 | 3 |
| Fallback | 30 | 24 | 0 |

By language, the multilingual router scored 42/72 English, 45/72 Russian and 48/72 Kazakh attempts. Qwen scored 33, 36 and 15 respectively. Legacy scored 12 in each. Each denominator covers just 24 unique messages.

Qwen was strongest on pricing. It also predicted pricing on 38 of the 72 first-pass queries. The revised router missed 27 distinct first-pass messages. It returned fallback for 22 in-domain requests, mistook four unrelated queries for in-domain requests and treated H012's declined quote as a pricing signal. No post-evaluation rule repair was applied. [All 618 incorrect attempts across systems and loads](reports/final/paired/tables/misclassifications.csv) include IDs, questions, labels, predictions and error details. The three confusion matrices in the same directory include an ERROR column.

### Paired inference

| Contrast, first minus second | Difference in points and 95% interval | Discordant first-pass wins | Exact two-sided p | Holm p |
|---|---:|---:|---:|---:|
| Multilingual vs legacy | +45.83 [33.30, 58.33] | 35 vs 2 | 1.02 × 10⁻⁸ | 3.07 × 10⁻⁸ |
| Qwen vs legacy | +22.22 [6.94, 37.50] | 26 vs 10 | 0.01133 | 0.02266 |
| Qwen vs multilingual | −23.61 [−40.28, −6.94] | 12 vs 29 | 0.01151 | 0.02266 |

The bootstrap draws 72 query clusters 2,000 times with replacement at seed 42, retaining paired systems and all repetitions. Percentile intervals are marginal. Exact McNemar uses only the first response per query and system. Holm covers the three two-sided comparisons. Directional values are retained in the output for traceability. These results show separation under the paired test assumptions. The intervals do not account for the author's influence, templates, prior exposure or selection of examples. The lower bound of the multilingual advantage over Qwen is below ten points. Avoid claiming a reliably achieved ten-point practical advantage.

### Load and environment

| Same 24 IDs at each load | c=1 | c=2 | c=4 |
|---|---:|---:|---:|
| Python legacy median, ms | 0.00569 | 0.00600 | 0.00662 |
| Python multilingual median, ms | 0.07299 | 0.06593 | 0.05992 |
| Qwen median, ms | 1065.79 | 1567.57 | 2777.42 |
| Qwen P95, ms | 1363.29 | 2056.84 | 3229.06 |
| Qwen P99, ms | 1443.52 | 2248.48 | 3404.12 |
| Qwen correct / 72 | 33 | 32 | 31 |
| Qwen errors / 72 | 3 | 3 | 3 |

There were 69 successful Qwen calls and 72 successful calls per Python system per matched load. Qwen met the observed 5,000 ms P95 target. Its primary error rate exceeded 5% and its reference completeness missed 90%. Matched and primary denominators differ. The matched subset contains only two distinct references. Sparse tail measurements, fixed load order and stateful prompt caching preclude general throughput claims.

The Linux guest exposed three Intel Xeon Platinum 8573C CPUs with a two-CPU quota. Python 3.12.14 measured local function calls for rules and HTTP plus parsing and inference for Qwen. Concurrent batches use a barrier and four server slots. The timer excludes barrier waiting, process startup and logging. Shared cloud scheduling and lightweight audit activity during collection limit precision. No inference-only comparison follows. See the [server excerpt](reports/final/environment/server-excerpt.txt) for the actual build. The pinned GGUF identifies qwen2.5-0.5b-instruct and reports 630.17 million parameters, while b6500 also prints a coarse 1B type. File identity was established with the exact pinned SHA-256 and model path. There were 375 live chat calls including three probes outside the log. Temperature zero did not ensure identical outputs, as demonstrated by H029.

## Final verification

The [execution transcript](reports/final/verification.txt) records exact commands and output. The [guide](REPRODUCTION_GUIDE.md) supplies portable equivalents. All test groups below are subsets of discovery. No discovered test was skipped.

| Check | Command or record | Outcome |
|---|---|---|
| Baseline before edits | `python -m unittest discover -s tests -t .` and `python -m scripts.verify_results` | 28/28 passed and both inherited captures verified |
| Final discovery | `python -m unittest discover -s tests -t . -v` | 53/53 passed |
| End-to-end | `python -m unittest tests.test_pipeline tests.test_design.CaptureTest -v` | 2/2 passed, including the temporary mock |
| Barrier failure handling | `python -m unittest tests.test_concurrency -v` | 7/7 passed, including actual timeout and early worker loss |
| Source integrity | `python -m unittest tests.test_integrity -v` | 9/9 passed |
| Holdout design and routing | `python -m unittest tests.test_holdout tests.test_routing -v` | 9/9 passed |
| Data and extraction | `python -m scripts.check_data` | 51 CSVs parsed, seven frozen input files checked, historical mirrors preserved |
| Offline repeat | `python -m scripts.check_repeat reports/final/offline.jsonl runs/repeat.jsonl` | 744 equal events excluding time, also matched shared rule rows from the paired run |
| Independent statistics | `python -m scripts.verify_results` | Four captures verified, including new paired intervals, exact tests, Holm, latency, field counts, class and language tables |
| Static checks | `python -m compileall -q assistant benchmark scripts src tests` and `ruff check assistant benchmark tests scripts src` | Passed with Ruff 0.11.12 |
| Java legacy equivalence | `python -m scripts.check_java` | 144/144 matched on JDK 21 |
| Figures and statistics | Strict reanalysis and plot commands in transcript | All paired CSV, PDF and PNG exports reproduced byte for byte. Four layouts visually inspected. |
| Version checks | `git --git-dir=/workspace/work/final.audit.git --work-tree="$PWD" diff --check` and comparison with original ZIP | Reviewed the extracted snapshot using a temporary Git index. No project Git history was available in the ZIP. Original logs, tables, notebook, Java and labels preserved. No commit or push. |

Real collection used the server command in the launch record and the following commands from the project root.

```bash
python -m benchmark.run --dataset holdout --model-file /workspace/work/model/*.gguf --preflight
python -m benchmark.run --dataset holdout --model-file /workspace/work/model/qwen2.5-0.5b-instruct-q4_k_m.gguf --output reports/final/paired.jsonl
python -m benchmark.analyze reports/final/paired.jsonl --strict-source
python -m benchmark.plots reports/final/paired.jsonl --strict-source
```

The archive replay emitted one expected source mismatch warning covering five changed Python files and one new module. b6500 reported a context per slot below the training maximum. No truncation was needed for these short inputs. An initial data check rejected the header-only historical errors table. The checker now permits an empty errors table. One ambiguous variable name was corrected before final lint. Neither change touched the frozen classifiers.

## Implications for the IEEE paper

**Fixed and verified.** Use a new section for this three-way experiment. Report the counts and denominators, adjusted tests, reference validation failures and first-pass confusion patterns. Retain the historical Java table and disclose the almost constant baseline. State that Python rules used separate extraction and the LLM produced both fields jointly.

**Verified but limited.** This frozen panel favored multilingual rules overall and Qwen on pricing. The few positive CRM examples, limited negation coverage, artificial balance, acknowledged leakage on prior sets and single shared CPU host constrain interpretation. A confidence interval cannot repair selection bias.

**Not tested.** No production traffic, database writes, reply-quality study, hosted GitHub Actions run, new Docker build or second complete live-model capture was performed for this revision. The offline CI commands ran locally. No independent human labels or manuscript edits were undertaken.

**Additional experiments required.** Arrange blinded multilingual annotation and adjudication, reserve disjoint paraphrase families, increase positive and negative reference cases and preregister a practical target and sample size. Repeat on separate hosts with counterbalanced load order. Compare the same deterministic extractor on both paths as a separate ablation. Keep the original experiment and this extension distinct.
