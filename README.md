# WhatsApp AI CRM benchmark

## Final v2 evaluation

This project studies six-way intent routing and extraction of one ticket reference in English, Russian and Kazakh. All messages are synthetic. Nothing is sent to WhatsApp or written to a CRM.

**On the frozen 72-message diagnostic, the final multilingual rules achieved 62.50% accuracy and local Qwen achieved 38.89%.** Both systems processed the same 216 primary attempts. The synthetic author knew the method, so these results remain exploratory. The previously inspected 108-message set yielded 98.15% for the multilingual rules and is unsuitable for estimating generalization.

| System | Implementation | Primary correct on final panel |
|---|---|---:|
| Python Legacy Rules Reimplementation | English substrings in Java priority order | 36/216 |
| Python Multilingual Rules v2 | Weighted features, local denials and case extraction | 135/216 |
| Local Qwen LLM | Qwen2.5-0.5B-Instruct Q4_K_M via llama.cpp b6500 | 84/216 |

## Historical v1 experiment

The [v1 study](README_v1.md) used 108 messages. Its [raw log](data/raw/test_run.jsonl) is separate from the [final v2 log](reports/final/paired.jsonl), which covers 72 new messages. The Original Java Rule-Based Baseline was measured in v1 only. Its 390 fallback predictions on 396 evaluated attempts limit interpretation of that study. The historical Qwen score of 126/324 is a separate observation, despite the same rounded percentage.

## Final v2 resources

[Final review](FINAL_REVIEW_REPORT.md) · [Reproduction guide](REPRODUCTION_GUIDE.md) · [Academic changelog](FINAL_CHANGELOG.md) · [Labeling and separation](docs/annotation.md) · [Measurement protocol](docs/protocol.md)

![Final panel accuracy and request errors](reports/final/paired/figures/overall.png)

## Start here

Use Python 3.12 in a virtual environment at the project root. No model is needed to verify saved results or run the unit and HTTP fixture tests.

```bash
python -m pip install -r requirements-v2.txt
python -m unittest discover -s tests -t .
python -m scripts.check_data
python -m scripts.verify_results
python -m benchmark.analyze reports/final/paired.jsonl --strict-source --out runs/replay
python -m benchmark.plots reports/final/paired.jsonl --strict-source --out runs/replay
python -m benchmark.run --offline --dataset holdout --output runs/local.jsonl
python -m assistant "Как восстановить доступ?"
```

See the reproduction guide for server downloads, hashes, launch options, model checks, full capture, archive mode and Java verification. Only the live three-system collector needs a model. Pass the holdout flag explicitly because the default workload remains the original 108 messages.

## Evidence and versions

* [Final paired log](reports/final/paired.jsonl), [metadata](reports/final/paired.metadata.json), [tables](reports/final/paired/tables/) and [figures](reports/final/paired/figures/) belong to the supplied final code. The offline companion in reports/final contains only Python rules.
* [The earlier review](reports/v2/REVIEW.md) describes the previous snapshot. Its counts, pending Qwen status and code claims are historical. Its derived artifacts were retained unchanged. Use archive mode for its log.
* [The original report](reports/Task_3_Report.md), [v1 instructions](README_v1.md), [notebook](notebooks/01_data_analysis.ipynb) and [first audit](docs/initial_audit.md) predate this revision. Run historical analysis in a copy to preserve the original outputs.

## Repository map

| Path | Contents |
|---|---|
| assistant/ | CLI, service recovery, labels, rules, HTTP client, extraction and validation |
| benchmark/ | v2 workload, runner, statistics and figures |
| config.json, docs/prompt.txt | v2 experiment settings and shared prompt |
| data/dev/, data/eval/, data/holdout/ | development, reused evaluation and diagnostic challenge sets and final frozen panel |
| reports/final/, reports/v2/ | per-message scores, raw capture, metadata, tables, figures and review |
| scripts/, tests/ | checks, scoring, language migration helper and test fixtures |
| src/, data/sample/, data/raw/, data/processed/, notebooks/ | original Java and v1 study |
| config.yaml, benchmark_config.json | historical smoke and v1 collector settings only |

The project retains its [MIT license](LICENSE).
