# Reproduce the final audit

Run commands from the extracted project root in Bash on Linux x86-64. Use Python 3.12. The optional Java comparison needs JDK 17 or later. Keep the original ZIP and this revision in separate directories. New captures require new filenames. Use a different run directory when repeating the instructions. No API key, WhatsApp account, CRM account or GPU is needed.

## Environment, input checks and tests

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-v2.txt ruff==0.11.12
sha256sum -c data/holdout/classifiers.sha256
sha256sum -c data/holdout/datasets.sha256
python -m scripts.check_data
python -m unittest discover -s tests -t . -v
python -m unittest tests.test_pipeline tests.test_design.CaptureTest -v
python -m unittest tests.test_concurrency -v
python -m unittest tests.test_integrity -v
python -m unittest tests.test_holdout tests.test_routing -v
python -m compileall -q assistant benchmark scripts src tests
ruff check assistant benchmark tests scripts src
python -m scripts.check_java
```

The test-only HTTP fixture binds to a temporary loopback port. It does not run in the research collector. A failed checksum should prompt investigation. Do not regenerate a digest to conceal changes. Reconstruct the original bytes if a version-control client converted line endings.

## Reanalyze recorded data without a model

```bash
python -m scripts.verify_results
python -m benchmark.analyze reports/final/paired.jsonl --strict-source --out runs/replay
python -m benchmark.plots reports/final/paired.jsonl --strict-source --out runs/replay
diff -r reports/final/paired/tables runs/replay/tables
python -m benchmark.analyze reports/v2/offline.jsonl --archive --out runs/previous
```

The independent verifier checks archived and new metrics from raw logs with standard-library calculations plus seeded NumPy sampling. Analysis and plotting reject source changes by default. Archive mode should warn about the older source version. It permits reproducing statistics with the current analyzer and a compatible design. It cannot certify that current code generated the old predictions. The archived v2 tables have fewer exports. Compare the original summary with `cmp reports/v2/offline/tables/metrics_summary.csv runs/previous/tables/metrics_summary.csv`.

The historical v1 log has its own schema. In a disposable copy only, install `requirements.txt` and run `python src/process_data.py` and `python src/visualize.py` to regenerate the v1 tables and figures. The final study does not pool the old model calls with new data.

## Collect and compare offline runs

```bash
python -m benchmark.run --offline --dataset holdout --preflight
python -m benchmark.run --offline --dataset holdout --output runs/local.jsonl
python -m benchmark.run --offline --dataset holdout --output runs/repeat.jsonl
python -m scripts.check_repeat runs/local.jsonl runs/repeat.jsonl
python -m scripts.check_repeat reports/final/offline.jsonl runs/local.jsonl
python -m scripts.check_repeat reports/final/paired.jsonl runs/local.jsonl --shared-rules
python -m benchmark.analyze runs/local.jsonl --strict-source
python -m benchmark.plots runs/local.jsonl --strict-source
```

The first two comparisons exclude latency but require identical request order and all other event fields. The third aligns rule records by event key since three systems rotate differently. The archived capture is in reports/final/offline.jsonl. The default historical mode is retained for compatibility. Always select `--dataset holdout` to reproduce the new study.

## Reproduce the descriptive before and after checks

The output CSVs in reports/final contain one row per system and query. To run the incoming classifier separately, place the original CRM-v2.zip beside this folder. Use an absolute PYTHONPATH only for the original package. Run the script by filename in those processes to prevent the current package taking precedence.

```bash
echo '4150d0a81767bb545f0c523b9afcd9f05dc4c54efbdcf240de3bfd518acc0323  ../CRM-v2.zip' | sha256sum -c -
unzip -q ../CRM-v2.zip -d runs/incoming
OLD="$PWD/runs/incoming/CRM-v2/project"
PYTHONPATH="$OLD" python scripts/score_rules.py data/dev/routing.csv runs/dev_before.csv
PYTHONPATH="$OLD" python scripts/score_rules.py data/holdout/questions.csv runs/incoming_holdout.csv
PYTHONPATH="$OLD" python scripts/score_rules.py data/eval/evaluation_questions.csv runs/incoming_historical.csv
PYTHONPATH="$OLD" python scripts/score_rules.py data/eval/challenge.csv runs/incoming_challenge.csv
python -m scripts.score_rules data/dev/routing.csv runs/dev_after.csv
python -m scripts.score_rules data/dev/contrast.csv runs/contrast.csv
python -m scripts.score_rules data/dev/dev_questions.csv runs/development.csv
python -m scripts.score_rules data/eval/evaluation_questions.csv runs/historical.csv
python -m scripts.score_rules data/eval/challenge.csv runs/challenge.csv
python -m scripts.score_rules data/holdout/questions.csv runs/holdout.csv
```

## Real Qwen setup

The download is approximately 491 MB plus the server ZIP. The commands below use the official CPU build of llama.cpp b6500 and Qwen2.5-0.5B-Instruct GGUF Q4_K_M. The archive excludes model and server binaries. Select a writable location outside the project. The only variables below are shell conveniences.

```bash
set -e
mkdir -p ../qwen-runtime
cd ../qwen-runtime
curl -fL --retry 2 https://github.com/ggml-org/llama.cpp/releases/download/b6500/llama-b6500-bin-ubuntu-x64.zip -o llama.zip
echo '716803084e565fe779bc2d01ea576c418be141f8fabac97509bc6d7c3cd786b2  llama.zip' | sha256sum -c -
unzip -q llama.zip
MODEL="$PWD/qwen2.5-0.5b-instruct-q4_k_m.gguf"
curl -fL --retry 2 https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf -o "$MODEL"
echo "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db  $MODEL" | sha256sum -c -
build/bin/llama-server --version
build/bin/llama-server -m "$MODEL" --alias qwen --host 127.0.0.1 --port 8090 -ngl 0 -t 2 -tb 2 -np 4 -c 4096 >server.log 2>&1
```

Keep the server running. In a second terminal at the project root run the following commands after startup.

```bash
source .venv/bin/activate
MODEL="$(realpath ../qwen-runtime/qwen2.5-0.5b-instruct-q4_k_m.gguf)"
curl -fsS http://127.0.0.1:8090/v1/models
curl -fsS http://127.0.0.1:8090/props
python -m benchmark.run --dataset holdout --model-file "$MODEL" --preflight
python -m benchmark.run --dataset holdout --model-file "$MODEL" --output runs/paired.jsonl
python -m benchmark.analyze runs/paired.jsonl --strict-source
python -m benchmark.plots runs/paired.jsonl --strict-source
python -m scripts.check_repeat runs/paired.jsonl runs/local.jsonl --shared-rules
```

Check the server log for the GGUF name, build, CPU threads, slot count and context. The launch command matches this experiment. Preflight checks the file digest, reported path, alias, build and four slots and sends one structured probe. The collector repeats the probe. Neither appears as a scored request. Keep the log, metadata, server configuration and frozen input together. Temperature 0, seed 42, prompt caching and a 40-token cap do not guarantee identical Qwen outputs. Machine scheduling, caching, hardware and load affect elapsed time. Stop the server with Ctrl+C after measurement.

## Locate individual failures

In each run directory, tables/first_predictions.csv lists the first primary response per query and system. The misclassifications file lists every incorrect or failed evaluation attempt with question, reference, error category and repetition. Restrict to concurrency 1 and repetition 1 for unique primary misses. Confusion tables cover all three primary repetitions, including a separate ERROR column. The matched load rows at concurrency one are a slice of the primary data. Never append them as extra observations.
