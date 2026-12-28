# FEP-0166: FLIR Optimization for Ascend and MetaX

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** @kateyijian

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

Extend [FlagTree](https://github.com/flagos-ai/FlagTree) and [FLIR](https://github.com/flagos-ai/flir) with Tensor View, L1 reuse and vectorization on Ascend, and layout optimization and Warp lowering on MetaX. Improve key-operator performance and publish optimization templates, Skills and instruction benchmarks.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagTree `0.8.0+triton3.5`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.5) · [FlagTree `0.8.0+triton3.6`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.6)

The Triton 3.5 tag includes Ascend lane vectorization and TensorView tile load/store lowering. The Triton 3.6 tag includes CommonIR conversion and MetaX builder registration. [FlagTree#1306](https://github.com/flagos-ai/FlagTree/pull/1306) [FlagTree#1426](https://github.com/flagos-ai/FlagTree/pull/1426) [FlagTree#1873](https://github.com/flagos-ai/FlagTree/pull/1873)

**Open acceptance:** For Ascend and MetaX, attach generated IR, numerical results and paired timings against the 30% improvement target. Link the runnable optimization templates and the MetaX instruction benchmarks.

## Motivation

Operator authors need better irregular-access, data-reuse and vectorization support on Ascend, and a usable CommonIR layout and lowering path on MetaX. Runnable examples and optimization templates make these capabilities reusable.

### Goals

- **G1 — Ascend:** deliver Tensor View, L1 reuse/on-chip memory management and instruction vectorization, with correct operator execution and at least 30% performance improvement on the selected key operators against the current FlagGems implementation.
- **G2 — MetaX:** deliver CommonIR adaptation, layout inference/optimization, a layout cost model and Tile Op → Warp Op → TTGIR lowering, with correct operator execution and at least 30% performance improvement on the selected key operators.
- **G3 — Optimization knowledge:** publish runnable optimization templates and Skills for Ascend and MetaX, plus an instruction-level benchmark knowledge base for MetaX.

Prioritize Ascend 950 performance and GLM5.3 key operators. CANN 9.1 is a candidate SDK for Ascend performance work; the supported device/SDK combinations and operator matrix remain TBD.

### Non-Goals

Ascend communication-library integration and tile-level communication-compute fusion are outside scope. This proposal does not extend its performance target to every operator or to end-to-end model execution.

## Proposal

| Function | Operator-author capability |
|---|---|
| G1.1 — Tensor View | Express partitioned, strided and gather/scatter access with views and tile loads/stores, including the supported boundary cases. |
| G1.2 — Memory reuse | Reuse L1 data and manage on-chip storage to reduce memory overhead. |
| G1.3 — Vectorization | Compile eligible lane-wise operations into vectorized execution while preserving numerical results. |
| G2.1 — Layouts | Run CommonIR operators on MetaX; specify layouts, infer compatible layouts and opt into MMA layout autotuning. Evaluate layouts using swizzling, layout-conversion and memory-coalescing costs. |
| G2.2 — Warp lowering | Compile supported tile operations through Warp IR to TTGIR for fine-grained optimization. |
| G3 — Knowledge | Reuse documented templates/Skills and reproduce MetaX instruction measurements with their stated environments. |

## Design Details

On Ascend, TLE view constructors and `tile_load`/`tile_store` preserve access structure in TensorView/CommonIR before backend lowering to HIVM. The lane-vectorization pass is part of the TTIR pipeline. The L1-reuse policy, buffer-lifetime rules and operator demonstration remain TBD; existing L1 buffers alone do not establish this increment.

On MetaX, the shared CommonIR conversion provides the base path. The proposed `tle.gpu.set_layout` and `@triton.layout_tune()` integration uses FLIR layout hints and backend rules; candidate layouts are compiled, benchmarked and cached. The current candidate generator requires MACA MMA version 2. The layout cost model remains TBD. Warp IR also needs a MetaX integration case demonstrating both lowering stages.

**Pending design:** L1 reuse, the layout cost model, Warp integration and G3; the performance matrix, pinned baselines, metric and aggregation rule. The MetaX baseline remains TBD. Pin FlagTree/FLIR and SDK dependencies together and validate each selected physical device.

## Packaging

**Supported vendors:** Ascend and MetaX. Ship compiler changes in the corresponding FlagTree wheel; publish examples, instruction benchmarks, templates and Skills with source and environment requirements. Use the [Ascend](https://github.com/flagos-ai/FlagTree/wiki/User-manual-for-ascend) or [MetaX](https://github.com/flagos-ai/FlagTree/wiki/User-manual-for-metax) build prerequisites.

Build from separate backend checkouts: Ascend uses `triton_v3.5.x`; MetaX uses `main`. For the pending MetaX layout features, use an integration checkout containing FlagTree #1834 and a matching FLIR #79 checkout in `third_party/flir`; an unmodified `main` build supplies only the base CommonIR path. Record both source SHAs and the vendor compiler/runtime versions.

```bash
# Ascend
FLAGTREE_BACKEND=ascend python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist

# MetaX integration checkout
FLAGTREE_BACKEND=metax FLAGTREE_COMMON_IR=1 python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist
```

Ascend's branch pins FLIR, whereas MetaX's current build registration does not pin it. Release packaging must record and reproduce the resolved FLIR revision, including an existing dependency checkout reused by the build.

## Test Plan

Run from the matching FlagTree checkout using its installed backend wheel. Record device, SDK/driver, PyTorch/torch_npu or MACA environment, package location and source revisions. Use the supplied PyTorch references and numerical tolerances; report failures and skips separately. A skipped test or a fallback onto another device is not acceptance.

### T1 — Ascend Tensor View and vectorization (G1.1, G1.3)

Use `triton_v3.5.x` containing the implementations listed in Related PRs:

```bash
python3 - <<'PY'
import runpy
import torch
import torch_npu
assert torch.npu.is_available()
for script in (
    "test/CommonIR/Ascend/success_case/tensor_view/index_select.py",
    "test/CommonIR/Ascend/success_case/tensor_view/paged_kv_block_gather.py",
):
    runpy.run_path(script, run_name="__main__")
PY
python3 test/CommonIR/Ascend/mhc/test_mhc_pre_clamp_sinkhorn.py \
  --device npu --check
```

**Expected:** the view scripts run in the process that initialized `torch_npu`, then print `Test Passed!` after their PyTorch comparisons. Index selection includes tail blocks, non-power-of-two widths and flattened trailing dimensions; paged gathering includes single-block and non-power-of-two head-dimension cases. MHC prints `[PASS] y=True post=True comb=True` and exits zero. Its matrix-multiplication stage uses `torch.mm`; this is a vectorization regression, not an all-FLIR MHC implementation.

For a separate vectorization diagnostic run:

```bash
MLIR_ENABLE_DUMP=1 TRITON_ALWAYS_COMPILE=1 \
  python3 test/CommonIR/Ascend/mhc/test_mhc_pre_clamp_sinkhorn.py \
  --device npu --check 2> mhc-vectorization.mlir.log
```

Compare IR before lane-vectorization with IR before the following pass, checking that eligible operations were packed along a leading lane dimension. A registered pass or numerical agreement alone does not establish that the transformation occurred.

Supporting view regressions:

```bash
python3 -m pytest -q test/CommonIR/Ascend/dsl_extension
```

These cases do not replace the agreed key-operator matrix or establish Ascend 950 acceptance from 910B/910C results.

### T2 — MetaX CommonIR and layouts (G2.1)

First verify the installed base path on MetaX:

```bash
export FLAGTREE_COMMON_IR=1
python3 -c 'import triton; from triton._common_ir import ENABLED; assert ENABLED; assert triton.runtime.driver.active.get_current_target().backend == "maca"'
python3 test/CommonIR/native_matmul_gpu.py --dump-tileir --dump-ttir
```

**Expected:** both IR checks pass, the lowered dump contains local-memory operations without residual tile-buffer operations, and the device comparison prints `[check] native_matmul_gpu precision PASS`.

On the MetaX integration build described in Packaging:

```bash
python3 -m pytest -q test/CommonIR/tle/09-maca-matmul_tn_1.py
python3 -m pytest -q test/CommonIR/tle/10-maca-flash-fwd-fused-single-kernel.py
python3 test/CommonIR/tle/11-kda_sigmoid_gate_update.py
```

**Expected:** explicit-layout FP16 matmul cases pass against PyTorch. FlashAttention output and log-sum-exp checks pass for the supplied FP16/BF16, causal/non-causal, tail and unequal-length cases. All KDA accuracy rows must report `True`; `False` or `ERR` is failure even if the process exits zero.

The matmul case uses explicit layouts, not `layout_tune`. FlashAttention is an autotuning candidate: run with an isolated cold cache, retain `commonir-candidates.json` and, when multiple candidates are timed, `commonir-autolayout.json`; repeat using the same cache and verify selection reuse and correctness. If only one candidate is generated, supply a multi-candidate case before accepting comparative tuning. Cost-model acceptance additionally needs the design/tests identified above.

### T3 — L1 reuse and Warp lowering (G1.2, G2.2)

Supply executable operator cases with the pending integration. For L1 reuse, show the intended reuse/lifetime behavior and on-chip storage effect, with correct results against an independent reference. For Warp lowering, retain IR demonstrating Tile Op → Warp Op → TTGIR and verify the MetaX device output. Generic CommonIR→TTGIR success does not cover the Warp stage.

### T4 — Key-operator performance (G1, G2)

Confirm the matrix and assessment criteria with the Owner before testing. Pin the current FlagGems reference for Ascend and the agreed reference for MetaX. Run each selected operator's correctness and benchmark commands with matched hardware, inputs, dtype and runtime; record the implementations actually executed. Separate compilation/tuning from steady-state timing, and remove diagnostic overhead. Report both latencies and `reference latency / optimized latency`; apply the 30% target using the agreed metric and aggregation rule.

The MetaX matmul candidate already provides a PyTorch comparison:

```bash
python3 test/CommonIR/tle/09-maca-matmul_tn_1.py --benchmark
```

It reports correctness, both latencies and speedup for its square FP16 cases. Its current PyTorch call allocates the output while TLE reuses a preallocated output: align the allocation policy and timed work before using the comparison for release acceptance. PyTorch has not yet been agreed as the MetaX release baseline.

### T5 — Optimization knowledge (G3)

Run the published templates/Skills examples against their supplied references and reproduce the MetaX instruction benchmarks using documented commands. Retain measured results, source revisions and hardware/software versions. Artifact locations and commands must be supplied before acceptance.

**Release acceptance:** all required functions must be implemented, packaged and pass their agreed tests; performance and G3 evidence must be complete. Resolve the listed TBDs before `Implementable`, and record execution evidence and acceptance decisions in [#186](https://github.com/flagos-ai/community/issues/186) before `Implemented`.

## Related PRs

### FlagTree

- `release/v0.8.0-triton3.5` · Ascend CommonIR, lane vectorization and TensorView lowering/examples — [#974](https://github.com/flagos-ai/FlagTree/pull/974), [#1306](https://github.com/flagos-ai/FlagTree/pull/1306), [#1426](https://github.com/flagos-ai/FlagTree/pull/1426), [#1483](https://github.com/flagos-ai/FlagTree/pull/1483), [#1740](https://github.com/flagos-ai/FlagTree/pull/1740).
- `release/v0.8.0-triton3.6` · CommonIR conversion and MetaX builder registration — [#1764](https://github.com/flagos-ai/FlagTree/pull/1764), [#1873](https://github.com/flagos-ai/FlagTree/pull/1873).
- `release/v0.8.0-triton3.5` · FLIR dependency updates — [#1800](https://github.com/flagos-ai/FlagTree/pull/1800), [#1816](https://github.com/flagos-ai/FlagTree/pull/1816).
- `release/v0.8.0-triton3.6` · FLIR dependency updates — [#1878](https://github.com/flagos-ai/FlagTree/pull/1878) ([RC commit](https://github.com/flagos-ai/FlagTree/commit/67a558571fc2387f66b81dbef7d890f4b5f80476)).

### FLIR pinned by FlagTree

- `release/v0.8.0-triton3.5`, `release/v0.8.0-triton3.6` · Lane vectorization, TensorView access and bounds checks — [#76](https://github.com/flagos-ai/flir/pull/76), [#83](https://github.com/flagos-ai/flir/pull/83), [#87](https://github.com/flagos-ai/flir/pull/87).
- `release/v0.8.0-triton3.6` · Layout tuning — [#79](https://github.com/flagos-ai/flir/pull/79).
