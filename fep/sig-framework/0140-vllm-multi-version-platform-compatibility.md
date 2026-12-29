# FEP-0140: Multi-version Platform Compatibility and Operator Profiling for vLLM-Plugin-FL

**Status:** `Implemented`

**Created:** 2026-10-14

**Owner:** @ceci3

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Extend [vLLM-Plugin-FL](https://github.com/flagos-ai/vllm-plugin-FL) across upstream versions: complete the remaining 0.24 adaptations and deliver 0.32 as the main release version on all supported chips, adding AMD to the vendor roster. The 0.28 version is skipped. Provide matching deployment instructions, dependency versions and model configurations. Include the [operator profiling tool](https://github.com/flagos-ai/vllm-plugin-FL/blob/v0.5.0/tools/operator_profile/README.md) to identify operators and input shapes exercised during model execution and guide operator adaptation and optimization.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [vllm-plugin-FL `v0.3.1`](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1) · [vllm-plugin-FL `v0.5.0`](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0) · [FlagGems-vllm `v0.3.0`](https://github.com/flagos-ai/FlagGems-vllm/tree/v0.3.0)

Plugin v0.3.1 includes the five additional vLLM 0.24 backends. Plugin v0.5.0 includes all twelve vLLM 0.32 backends. Both tags ship operator profiling. The exporter records kernel call counts and durations and maps available shape and dtype metadata. [Profiling results](https://github.com/flagos-ai/vllm-plugin-FL/pull/593)

**Known issues** — Final per-case results for the eight Ascend and Tsingmicro accuracy and performance checks in the December 28 snapshot are missing. Test execution was closed in [#239](https://github.com/flagos-ai/community/issues/239). [Acceptance #240](https://github.com/flagos-ai/community/issues/240)

## Motivation

[FEP-0089](https://github.com/flagos-ai/community/blob/main/fep/sig-framework/0089-vllm-plugin-fl-flagos-2.2-features.md) covers vLLM 0.20.2 and the initial 0.24 Empty-mode scope. FlagOS 2.3 completes the remaining platform work and follows newer upstream releases to support Day-0 model adaptation.

## Goals

| Goal | Scope |
|---|---|
| G1 — Complete 0.24 | Complete the FlagOS 2.3 adaptations for Huawei Ascend, Kunlunxin, Enflame, Tsingmicro and Sunrise. |
| G2 — Release 0.32 on all chips | Support the full vendor matrix below — the ten 2.2-cycle vendors plus NVIDIA and AMD — on 0.32 as the main release version. |
| G3 — Operator profiling | Export operators/kernels, available input shapes and dtypes, call counts and kernel durations for a model-serving workload. |

## Vendor matrix

The 0.24 baseline covers Moore Threads, T-Head, Hygon, MetaX and Iluvatar. G1 completes coverage of the same ten-vendor roster. G2 releases 0.32 on the full matrix — the ten vendors plus NVIDIA and AMD.

| Vendor | vLLM 0.24 (v0.3.1) | vLLM 0.32 (v0.5.0) |
|---|---|---|
| Huawei Ascend | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1/vllm_fl/dispatch/backends/vendor/ascend) | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/ascend) |
| T-Head | 2.2 baseline | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/thead) |
| Hygon | 2.2 baseline | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/hygon) |
| Moore Threads | 2.2 baseline | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/musa) |
| MetaX | 2.2 baseline | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/metax) |
| Kunlunxin | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1/vllm_fl/dispatch/backends/vendor/kunlunxin) | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/kunlunxin) |
| Iluvatar | 2.2 baseline | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/iluvatar) |
| Enflame | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1/vllm_fl/dispatch/backends/vendor/gcu) | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/gcu) |
| Tsingmicro | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1/vllm_fl/dispatch/backends/vendor/txda) | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/txda) |
| Sunrise | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1/vllm_fl/dispatch/backends/vendor/sunrise) | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/sunrise) |
| NVIDIA | Existing support | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/cuda) |
| AMD | Outside G1 | [Adapter](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0/vllm_fl/dispatch/backends/vendor/amd) |

## G3: operator profiling

Collect runtime traces through vLLM's native `/start_profile` and `/stop_profile` endpoints, then export operator/kernel inventories, shape/dtype mappings and timing reports. vLLM profiles all ranks normally; the reports default to rank 0. CUDA Graph replay may lack input metadata: preserve missing values as `null` with mapping status, and mark any eager-reference metadata separately.

## Packaging

For G3, deliver `tools/operator_profile/` with the matching plugin source checkout. These scripts are not included in the plugin wheel.

## Test Plan

Build each vendor/version's candidate application image from the agreed FlagOS Runtime and dependency versions. Use the same image digest and plugin revision for development tests and QA acceptance. CI images may add test tools while retaining the same runtime dependencies.

Record the server and accelerator models, card count and memory, SDK/driver, vLLM build and upstream revision, plugin, Python/PyTorch, FlagGems, FlagGems-vllm, FlagTree and communication-library versions in [issue #151](https://github.com/flagos-ai/community/issues/151). Include the base Runtime and application-image digests, model revision, precision, TP/PP, runner and eager/graph settings. Bind each report to the tested environment; include container-side changes and validate the final image.

Before acceptance, record the accuracy datasets, reference results, metrics and tolerances, plus performance baselines and regression limits, in issue #151.

Keep Qwen3.6-27B (Dense) and Qwen3.6-35B-A3B (MoE) as the baseline models, using real weights. Add model-specific cases for Day-0 adaptations.

| Test | Method | Expected result |
|---|---|---|
| Installation and loading | Start the target image, check the installed vLLM, plugin, FlagGems and FlagTree versions, and install the target plugin revision when needed. | Components load, versions match the test configuration, and the service uses the FL plugin. |
| Basic functionality | Test both models with text, image and mixed requests, including eight concurrent requests. Run eager and graph configurations supported by the target platform. | Answers pass the case checks, without empty, garbled or repetitive output. Graph configurations complete graph capture and inference. |
| Performance | Measure throughput, time to first token (TTFT) and time per output token (TPOT) after warmup. | All requests complete; record mean and P99 latency and compare results with the previous release on the same chip and workload. |
| Load | Vary request concurrency within the target device's workload range and record the settings. | No failed requests, out-of-memory errors or hangs within the configured workload. |
| 24-hour stability and resources | Run sustained requests while sampling device memory and utilization every five seconds. | No service crash, hang, NaN errors or sustained memory growth; retain request results and resource logs. |

### G1–G2: installation and load checks

Use the candidate image and the platform's device-mount settings. Keep its pinned runtime dependencies when installing the selected plugin revision.

NVIDIA on 0.32 uses native CUDA vLLM with its upstream extensions and a Python-only FL plugin. Record the native or Empty build used by each other vendor/version.

For the Python-only plugin installation:

```bash
VLLM_VENDOR= python -m pip install --no-build-isolation --no-deps -e .
```

For configurations requiring `vllm_fl._C`, use the native-extension installation instead:

```bash
VLLM_VENDOR=cuda python -m pip install --no-build-isolation --no-deps -e .
python -c "import vllm_fl._C"
```

Verify the installed components:

```bash
python - <<'PY'
from importlib.metadata import version
import vllm, vllm_fl, flag_gems, triton
print("vLLM:", vllm.__version__)
print("Plugin:", version("vllm-plugin-fl"), vllm_fl.__file__)
print("FlagGems:", flag_gems.__version__)
print("Triton:", triton.__version__, triton.__file__)
PY
```

**Expected:** Installation and imports succeed; the versions and module paths match the test configuration. Native-extension configurations also import `vllm_fl._C` successfully. Check the service startup log for FL plugin activation and the selected device backend.

### G1–G2: basic functionality

Use the repository's `tools/adaptation-gate-cases` scripts. With the platform's runtime and device settings loaded, start a service from the plugin checkout:

```bash
cd tools/adaptation-gate-cases
MODEL_PATH=/models/Qwen3.6-27B PORT=8000 TENSOR_PARALLEL_SIZE=2 \
  ./run_serve_eager.sh
```

In a second terminal, run the tests from the same checkout:

```bash
cd tools/adaptation-gate-cases
MODEL_PATH=/models/Qwen3.6-27B PORT=8000 ./run_test.sh
```

Repeat for Qwen3.6-35B-A3B, adjusting the model path and tensor-parallel size for the device. For graph coverage, stop the eager service, start `run_serve_graph.sh` on port 8001 and run the same tests against port 8001.

**Expected:** Each model/mode run passes all five scenarios: single text, single image, concurrent text, concurrent image and mixed requests. These send 26 requests in total. Keep the generated JSON results for each model and mode.

### G1–G2: performance, load and stability

Against the running service, use the same benchmark settings as the 2.2 performance tests:

```bash
vllm bench serve --host 127.0.0.1 --port 8000 \
  --backend openai --endpoint /v1/completions \
  --model /models/Qwen3.6-27B --tokenizer /models/Qwen3.6-27B \
  --dataset-name random --random-input-len 4096 --random-output-len 1024 \
  --num-prompts 640 --max-concurrency 64 --seed 0 \
  --ignore-eos --trust-remote-code --save-result --result-dir ./perf-results
```

Run once for warmup and three times for measurement. Repeat with input length 16384, then for the other model and supported execution modes. Keep the input/output lengths, model weights, precision and card count fixed when comparing releases. Repeat with the previous compatible FlagGems/FlagTree versions to check the effect of dependency upgrades.

For load testing, vary `--max-concurrency` within the target device's workload range. For stability testing, repeat the workload continuously for 24 hours and collect device memory and utilization with the vendor's monitoring tool.

**Expected:** Each benchmark round completes all 640 requests. Save throughput, mean/P99 TTFT and TPOT, and the 24-hour service and resource logs. Investigate performance regressions before release.

### G3: operator profiling tests

Run from the plugin repository root in a Linux test environment with the repository's test dependencies, `curl` and `flock`.

**1. Automated regression tests**

```bash
python -m pytest -q \
  tests/unit_tests/test_operator_profile_rules.py \
  tests/unit_tests/test_operator_profile_tools.py
```

**Expected:** Both suites pass, covering trace parsing, stale-trace rejection, operator mapping, eager-reference handling and preservation of kernel counts and durations.

**2. Model profiling**

Use Qwen3.6-35B-A3B on the [documented NVIDIA/CUDA setup](https://github.com/flagos-ai/vllm-plugin-FL/blob/v0.5.0/tools/operator_profile/README.md#start-a-server). Record the device, runtime versions and model revision. Start the plugin graph scenario:

```bash
RUN_DIR=/workspace/op_profile/qwen3.6_35b_a3b_plugin_graph_4096_256
VLLM_PLUGINS=fl USE_FLAGTUNE=0 bash tools/operator_profile/serve.sh \
  /models/Qwen3.6-35B-A3B qwen "$RUN_DIR" \
  --tensor-parallel-size 2 --max-model-len 32768 --max-num-seqs 64 \
  --no-enable-prefix-caching --trust-remote-code \
  --compilation-config '{"cudagraph_capture_sizes":[1,2,4,8,16,32,64]}'
```

In another terminal:

```bash
bash tools/operator_profile/profile.sh qwen \
  /workspace/op_profile/qwen3.6_35b_a3b_plugin_graph_4096_256
```

Repeat for native/plugin × eager/graph in separate run directories, keeping the other settings fixed. Use `VLLM_PLUGINS=""` for native vLLM and add `--enforce-eager` for eager mode.

**Acceptance criteria:**

- `warmup_metrics.json` and `profiled_metrics.json` each report 64 completed requests with 4096 input and 256 output tokens per request. Only the second batch is profiled.
- `operator_list.csv`, `kernel_time.csv` and `kernel_shape_dtype.csv` are nonempty. Spot-check mapped operators and shapes/dtypes against the source trace; missing metadata remains explicit.
- `summary.json` records rank 0 and `runtime_only`; every Boolean check under `conservation` is `true`, confirming kernel-count and duration consistency. Save traces, reports and test configuration in the FEP tracking issue as release-validation evidence.

## Related PRs

### vllm-plugin-FL

- `release/v0.3.1` · vLLM 0.24 platform adapters and graph capture — [#391](https://github.com/flagos-ai/vllm-plugin-FL/pull/391), [#447](https://github.com/flagos-ai/vllm-plugin-FL/pull/447), [#464](https://github.com/flagos-ai/vllm-plugin-FL/pull/464), [#516](https://github.com/flagos-ai/vllm-plugin-FL/pull/516), [#546](https://github.com/flagos-ai/vllm-plugin-FL/pull/546), [#561](https://github.com/flagos-ai/vllm-plugin-FL/pull/561), [#569](https://github.com/flagos-ai/vllm-plugin-FL/pull/569), [#578](https://github.com/flagos-ai/vllm-plugin-FL/pull/578), [#606](https://github.com/flagos-ai/vllm-plugin-FL/pull/606), [#619](https://github.com/flagos-ai/vllm-plugin-FL/pull/619), [#625](https://github.com/flagos-ai/vllm-plugin-FL/pull/625), [#649](https://github.com/flagos-ai/vllm-plugin-FL/pull/649).
- `release/v0.3.1` · Operator profiling on 0.24 — [#422](https://github.com/flagos-ai/vllm-plugin-FL/pull/422), [#593](https://github.com/flagos-ai/vllm-plugin-FL/pull/593).
- `release/v0.5.0` · vLLM 0.32 platform adapters — [#615](https://github.com/flagos-ai/vllm-plugin-FL/pull/615), [#659](https://github.com/flagos-ai/vllm-plugin-FL/pull/659), [#674](https://github.com/flagos-ai/vllm-plugin-FL/pull/674), [#675](https://github.com/flagos-ai/vllm-plugin-FL/pull/675), [#693](https://github.com/flagos-ai/vllm-plugin-FL/pull/693), [#697](https://github.com/flagos-ai/vllm-plugin-FL/pull/697), [#703](https://github.com/flagos-ai/vllm-plugin-FL/pull/703), [#706](https://github.com/flagos-ai/vllm-plugin-FL/pull/706), [#711](https://github.com/flagos-ai/vllm-plugin-FL/pull/711), [#715](https://github.com/flagos-ai/vllm-plugin-FL/pull/715), [#726](https://github.com/flagos-ai/vllm-plugin-FL/pull/726), [#766](https://github.com/flagos-ai/vllm-plugin-FL/pull/766), [#818](https://github.com/flagos-ai/vllm-plugin-FL/pull/818).
- `release/v0.5.0` · vLLM 0.32 graph, worker and kernel dispatch fixes — [#737](https://github.com/flagos-ai/vllm-plugin-FL/pull/737), [#742](https://github.com/flagos-ai/vllm-plugin-FL/pull/742), [#855](https://github.com/flagos-ai/vllm-plugin-FL/pull/855), [#866](https://github.com/flagos-ai/vllm-plugin-FL/pull/866), [#883](https://github.com/flagos-ai/vllm-plugin-FL/pull/883), [#895](https://github.com/flagos-ai/vllm-plugin-FL/pull/895), [#898](https://github.com/flagos-ai/vllm-plugin-FL/pull/898), [#899](https://github.com/flagos-ai/vllm-plugin-FL/pull/899), [#901](https://github.com/flagos-ai/vllm-plugin-FL/pull/901), [#938](https://github.com/flagos-ai/vllm-plugin-FL/pull/938), [#946](https://github.com/flagos-ai/vllm-plugin-FL/pull/946).
- `release/v0.5.0` · vLLM 0.32 adaptation tests and CI environments — [#758](https://github.com/flagos-ai/vllm-plugin-FL/pull/758), [#770](https://github.com/flagos-ai/vllm-plugin-FL/pull/770), [#785](https://github.com/flagos-ai/vllm-plugin-FL/pull/785), [#844](https://github.com/flagos-ai/vllm-plugin-FL/pull/844), [#845](https://github.com/flagos-ai/vllm-plugin-FL/pull/845), [#846](https://github.com/flagos-ai/vllm-plugin-FL/pull/846), [#849](https://github.com/flagos-ai/vllm-plugin-FL/pull/849), [#853](https://github.com/flagos-ai/vllm-plugin-FL/pull/853), [#863](https://github.com/flagos-ai/vllm-plugin-FL/pull/863), [#867](https://github.com/flagos-ai/vllm-plugin-FL/pull/867), [#876](https://github.com/flagos-ai/vllm-plugin-FL/pull/876), [#884](https://github.com/flagos-ai/vllm-plugin-FL/pull/884), [#919](https://github.com/flagos-ai/vllm-plugin-FL/pull/919), [#942](https://github.com/flagos-ai/vllm-plugin-FL/pull/942), [#943](https://github.com/flagos-ai/vllm-plugin-FL/pull/943), [#949](https://github.com/flagos-ai/vllm-plugin-FL/pull/949).
- `release/v0.5.0` · Operator profiling on 0.32 — [#617](https://github.com/flagos-ai/vllm-plugin-FL/pull/617).

### FlagGems-vllm

- `release/v0.3.0` · P800 sampling and grammar; MetaX MoE invalid-route handling — [#1932](https://github.com/flagos-ai/FlagGems-vllm/pull/1932), [#1995](https://github.com/flagos-ai/FlagGems-vllm/pull/1995).

### FlagGems

- `release/v5.5.0` · MoE alignment with invalid padding expert IDs — [#12328](https://github.com/flagos-ai/FlagGems/pull/12328).
