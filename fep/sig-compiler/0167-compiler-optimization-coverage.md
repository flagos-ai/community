# FEP-0167: FlagTree Compiler Optimization Across Twenty Operator-Device Combinations

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** @Vincent-Xiao

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

Extend [FlagTree](https://github.com/flagos-ai/FlagTree) compiler optimizations and FlagTune for key Qwen and DeepSeek operators, targeting configuration-search cost, layout conversion, scheduling, register usage and synchronization. Apply these capabilities to a cumulative twenty operator/device combinations across NVIDIA, T-Head PPU, Hygon, MetaX and Moore Threads.

## Motivation

The optimization directions covered by [FEP-0097](https://github.com/flagos-ai/community/blob/main/fep/sig-compiler/0097-flagtree-compiler-optimization.md) need broader coverage of model operators and domestic accelerators. Extend that coverage while retaining each selected operator's numerical and synchronization semantics.

### Goals

| Goal | Function | Expected outcome |
|---|---|---|
| G1 — FlagTune | Extend machine-learning-guided Triton autotuning to more key operators; rank legal configurations and measure the selected candidates. | Reduce configuration-search cost while selecting efficient configurations, with tuning cost and kernel latency measured separately. |
| G2 — Layout | Remove unnecessary layout conversions and improve instruction layout encodings and data movement on selected operators. | Reduce layout-conversion and data-movement overhead, verified through generated code and operator measurements. |
| G3 — Scheduling | **G3.1:** extend explicit barrier control for warp-specialized tasks. **G3.2:** reorder and fuse instructions on selected domestic accelerators. | Improve task-scheduling flexibility and instruction parallelism, and hide memory-access latency while preserving dependencies. |
| G4 — Mixed precision | **G4.1:** support selected low-precision floating-point and integer formats. **G4.2:** reuse accumulators across operations with different operand precisions. | Execute the selected low-precision operators correctly and reduce register usage through compatible accumulator reuse. |
| G5 — Synchronization | Remove redundant barriers and waits in warp-specialized and TMA-store paths. | Reduce synchronization overhead while preserving required memory ordering and numerical correctness. |

### Non-Goals

Fine-grained load-latency assignment and load/MMA co-scheduling are outside this release scope.

## Proposal

Operator developers use the selected compiler optimizations through their Triton/TLE operators and backend options. Operators adapted to FlagTune can enable model-guided configuration selection. Low-precision operators use the formats and accumulation semantics supported by the specific device and backend; support for one format or device does not imply support for every combination.

Count each operator/device pair once, regardless of the number of shapes, tuning variants or optimizations. The twenty-pair target is cumulative, not twenty new pairs in 2.3. Distinguish existing coverage from 2.3 additions and revalidate the retained pairs with the release build. The five-vendor scope does not require every optimization on every vendor.

The Owner must confirm the twenty-pair list, its Qwen/DeepSeek workload sources, concrete device models and per-function coverage. Exact SVT cases, commands, tolerances and performance thresholds remain to be agreed with the test team.

## Design Details

- **G1:** `triton.flagtune.flagtune` ranks configurations through a model identified by platform, operator, variant and dtype. Model contracts define legal parameters and inputs; package and child-model versions are distinct. Ranking must retain the selected runtime configurations' launch parameters, kernel arguments and hooks. Explicitly enabled native tuning propagates model/configuration errors; disabling prediction uses normal Triton autotuning. FlagGems LibTuner has its own mode and failure policy, which must be recorded for that integration.
- **G2:** extend layout-conversion removal and layout selection within backend constraints. The NVIDIA enhanced removal pass resolves related values together and respects explicit TLE layouts; it is controlled by `FLAGTREE_RLC_ENHANCE`. This implementation does not establish the planned coverage on domestic accelerators.
- **G3:** explicit barriers must retain the correct participant count and barrier identity across task and helper-call boundaries. Instruction reordering/fusion must preserve arithmetic and memory dependencies; vector lowering alone does not establish this capability. The concrete G3.2 transforms and operator cases remain to be confirmed.
- **G4:** low-precision support is specific to the operation, format, shape and architecture. Backend capability checks distinguish native, non-native and unsupported paths. Moore Threads accumulator reuse preserves compatible physical FP32 C layouts across SQMMA operations with different operand precisions and instruction K values; it requires shared A/B operands and the applicable waits. Other reuse paths require their own coverage evidence.
- **G5:** eliminate only synchronization proven redundant. TMA-store scheduling must retain waits before source-buffer reuse or lifetime end, including branches and loops; a compiler ordering constraint is not a device synchronization operation.

Keep the operator source and SDK/framework dependencies fixed for compiler-only upgrade comparisons. Version changes to those dependencies require a full-stack comparison. For rollback, retain the previous backend wheel, compatible predictor packages and configuration; do not reuse compiled or tuned artifacts without checking their version and policy compatibility.

## Packaging

**Target vendors:** NVIDIA, T-Head PPU, Hygon, MetaX and Moore Threads.

Compiler passes and the FlagTune runtime ship in the FlagTree wheel. Use the backend SDK and build prerequisites in the [FlagTree build instructions](https://github.com/flagos-ai/FlagTree#install-from-source). Build from the repository root, setting `FLAGTREE_BACKEND` to `ppu`, `hcu`, `metax` or `mthreads`; leave it unset for NVIDIA.

```bash
python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
```

FlagTune's optional Python dependencies are declared in the `flagtune` extra. Predictor packages are distributed separately; retain the matching manifest, package/child-model versions and minimum compatible runtime version with the release artifacts. The wheel does not supply the vendor SDK.

## Test Plan

Record the device model, SDK/driver, PyTorch, FlagTree and operator-source revisions, compiler options and predictor versions. **SVT cases, execution commands and coverage remain to be confirmed against the Owner's twenty-pair list.** Repository regression tests and examples are supporting evidence, not confirmed SVT cases.

For each pair, supply a runnable case from its Qwen or DeepSeek workload: model/operator, applicable execution stage, shapes/strides, operand/output/accumulation dtypes, function exercised, independent reference and accuracy tolerance. Add missing model shapes to correctness tests and benchmarks. Pair each benchmark with a correctness check at the same operator entry point and input configuration; repeated-call cases must specify iteration count and timeout.

### T1 — Install or upgrade and rerun existing operators (G1–G5)

In the prepared backend environment with compatible dependencies, including the FlagTune extra where used, set `FLAGTREE_WHEEL` to the selected wheel's absolute path and run:

```bash
python3 -m pip install --no-deps --force-reinstall "$FLAGTREE_WHEEL"
python3 -m pip check
```

Run the selected operators through their normal invocation paths, comparing baseline and candidate builds with fixed operator sources and dependencies. Exercise model layouts, including transposed weights or shared K/V views where applicable, and repeat with changed inputs and reused buffers.

**Check:** Installation and dependency checks succeed; the selected wheel is used. All selected shapes meet their reference tolerances, repeated calls complete without stale results or hangs, and the intended kernels and optimizations execute. Record steady-state latency after warmup. Installation or import success alone does not establish operator coverage.

### T2 — Enable prediction and process subsequent inputs (G1)

Use separate processes for prediction off/on: `FLAGTUNE_ENABLE=0/1` for adapted `triton.flagtune.flagtune` operators; `USE_FLAGTUNE=1` with `USE_FLAGTUNE_COST_MODEL=0/1` for adapted FlagGems LibTuner operators. Match inputs, legal candidate space and timing mode. Record operator/variant/dtype identity, model versions and effective policy; if candidate spaces differ, report a combined tuning-policy comparison.

1. Start with isolated, empty compilation and tuning caches. Record first-call time through device completion, tuning time, configurations measured and selected configuration. Record predictor-cache state and separate any package download/loading cost.
2. Repeat the same tuning key with new data, change the key, then return to the original workload. Check configuration reuse and outputs. Test process-restart reuse only for integrations with persistent tuning caches.
3. Measure steady-state latency after warmup. Check missing/incompatible-model behavior against the integration's failure policy; a fallback run cannot count as prediction coverage.

**Check:** Confirm prediction actually executes and selected candidates retain the intended launch parameters, kernel arguments and hooks. Report tuning cost and selected-kernel latency separately, with correctness results. The selected-operator runner remains to be supplied.

### T3 — Run optimized and low-precision operators (G2–G5)

Run the selected operators through their actual integration paths with the recorded compiler options. Compare unchanged-source operators across compiler versions; use a vendor-native or agreed reference for newly introduced operator paths.

- **G2/G3/G5:** inspect generated code to confirm the intended layout, scheduling or synchronization change. Test asynchronous producer/consumer paths with changed inputs and buffer reuse while retaining required synchronization. Check final consumer outputs and bounded completion.
- **G4.1:** use identical quantized inputs, packing, scales and accumulation semantics. Check outputs against an independent decoded or higher-precision reference; compare performance at the same precision. Distinguish native, software-decoded/decomposed and unsupported paths.
- **G4.2:** exercise the selected operator's operand-precision sequence and loop counts. Check the final accumulated output over repeated inputs and record register usage and layout-conversion traffic against the baseline.

**Check:** Floating-point results meet agreed tolerances; integer results meet the operator's exactness requirements. Generated-code evidence matches the claimed optimization, and steady-state latency is measured after warmup. Report precision/quantization changes separately from compiler-only speedups.

### T4 — Run an integrated model (applicable G1–G5 pairs)

For selected operators already integrated into a runnable Qwen or DeepSeek deployment, rerun its existing model regression with fixed weights, inputs and framework configuration. Supply the deployment/test command and existing model acceptance criteria with that integration.

**Check:** Confirm optimized operators are invoked, check outputs against the model's existing criteria, and record model latency/throughput separately from operator timings. This conditional check does not require a new full-model integration for every pair.

### Results and acceptance

Retain commands, numerical results, first-use/tuning measurements where applicable, and steady-state latencies for each pair. Before calculating `reference latency / candidate latency`, check matching device, inputs/layouts, dtypes, quantization and timing method. Exclude mismatched, missing, failed or skipped results; report both latencies and regressions. Agree per-case thresholds and aggregation before testing.

`Implementable` requires the concrete coverage and design decisions plus an executable Test Plan. `Implemented` requires code merged, usable artifacts and passed acceptance of the agreed scope. Count only distinct pairs with completed release-build device correctness and performance results toward twenty. Record results and outstanding work in the tracking issue; merging implementation PRs alone does not establish acceptance.

## Related PRs

Checked items mean merged implementation or prerequisites; acceptance of the selected operator/device pairs remains pending.

- [x] **G1:** [FlagTree #1236](https://github.com/flagos-ai/FlagTree/pull/1236) — explicit configuration contracts and the T-Head MM model-package catalog entry.
- [x] **G1:** [FlagTree #1478](https://github.com/flagos-ai/FlagTree/pull/1478) — independent child-model versions and shared MUSA graph benchmarking.
- [x] **G1 prerequisite:** [FlagTree #1629](https://github.com/flagos-ai/FlagTree/pull/1629) — distinct FP8 model identities; hardware format support remains backend dependent.
- [ ] **G1:** [FlagTree #1891](https://github.com/flagos-ai/FlagTree/pull/1891) — preserve runtime launch parameters, kernel arguments and hooks after ranking; open.
- [x] **G2:** [FlagTree #1333](https://github.com/flagos-ai/FlagTree/pull/1333) — NVIDIA enhanced layout-conversion removal.
- [ ] **G2:** implementation links and selected operator coverage on domestic accelerators — to be confirmed.
- [x] **G3.1 prerequisite:** [FlagTree #1278](https://github.com/flagos-ai/FlagTree/pull/1278) — NVIDIA warp-specialized barriers across outlined helper calls.
- [ ] **G3.2:** instruction reordering/fusion implementation and selected operator cases — to be confirmed.
- [x] **G4.1:** [FlagTree #1116](https://github.com/flagos-ai/FlagTree/pull/1116) and [#1189](https://github.com/flagos-ai/FlagTree/pull/1189) — PPU and Moore Threads low-precision capability contracts, conversions and integer-dot support; includes existing paths and extensions.
- [x] **G4.2:** [FlagTree #1401](https://github.com/flagos-ai/FlagTree/pull/1401) — Moore Threads compatible FP32 accumulator reuse across mixed-precision SQMMA.
- [x] **G4.1:** [FlagTree #1493](https://github.com/flagos-ai/FlagTree/pull/1493) — MetaX low-precision conversions, matrix operations and data movement.
- [ ] **G4.1:** [FlagTree #1587](https://github.com/flagos-ai/FlagTree/pull/1587) — HCU FP8/FP4 and integer paths; open.
- [ ] **G5:** [FlagTree #1166](https://github.com/flagos-ai/FlagTree/pull/1166) — NVIDIA barrier removal and TMA-store synchronization optimization; open.
