# FEP-0148: Torch-FL Coverage and Execution Capabilities

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** @lvyufeng

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

## Summary

Extend [Torch-FL](https://github.com/flagos-ai/Torch-FL) with full coverage of the agreed Hugging Face Transformers architecture inventory on seven domestic platforms, FlagGems C++ dispatch with Hygon as the priority, low-bit dtype software emulation, and an FSDP2 optimization experiment. Each feature has its own platform scope and acceptance criteria, following the [FlagOS 2.3 framework roadmap](https://jwolpxeehx.feishu.cn/wiki/Czb9wFQbkicvm0kzxhXcBrKdnrf).

## Motivation

[FEP-0088](0088-pytorch-plugin-fl-flagos-2.2-features.md) covers earlier Transformers/Diffusers inference and simple fine-tuning. This proposal expands architecture coverage, reduces operator dispatch overhead, qualifies low-precision execution and evaluates a selected FSDP2 optimization. Existing routes and tests provide a baseline; they do not establish completion of the new release scope.

### Goals

- **G1 — HF coverage:** Complete every required architecture/platform row on MetaX, T-Head, Hygon, Ascend, Moore Threads, Enflame and Kunlunxin. Validate transfer, forward, backward/optimizer and generation where applicable.
- **G2 — C++ dispatch:** Integrate the selected FlagGems C++ operator-overload/platform set, prioritizing Hygon. Deliver usable native artifacts, preserve operator semantics and fallback behavior, and measure end-to-end gains against Python dispatch.
- **G3 — Low-bit emulation:** Release the agreed FP8/FP4 format, conversion and operator subset with explicit storage/compute semantics, correctness and performance results, and serialization checks.
- **G4 — FSDP2 experiment:** Implement and evaluate an opt-in optimization for Qwen3-30B on MetaX and Hygon, informed by HyperParallel's design. Preserve sharding, gradients and checkpoint behavior; publish paired results and an adoption decision.

The roadmap calls G3 “Beta” and G4 “Experimental”; these describe feature maturity, not additional FEP lifecycle states.

### Non-Goals

Future HF versions outside the pinned inventory, seven-vendor C++ coverage, general native low-bit acceleration, new-chip admission, embodied-workload enablement and PyTorch ecosystem admission. Those roadmap workstreams require separate scope and acceptance.

## Proposal

Users continue targeting the `flagos` device through PyTorch. A versioned capability matrix identifies supported architectures, execution stages and any fallback. Users select a wheel/configuration containing the required C++ routes or low-precision implementation; diagnostics identify the path that actually ran. The FSDP2 experiment compares the same training recipe with the candidate optimization enabled and disabled, retaining the baseline path.

## Design Details

### G1 — Architecture inventory and execution modes

Freeze the Transformers version and reconcile its official test inventory with the [chip adaptation table](https://jwolpxeehx.feishu.cn/wiki/EnckwVHbfixDcAkllaZcRlMgnMf). The table contains 511 named architecture entries; this is an inventory snapshot, not a pass count or an immutable denominator. The corresponding device candidates are MetaX C550, T-Head ZW810E, Hygon BW1000, Ascend 910C, Moore Threads S5000, Enflame S60 and Kunlunxin P800. Exact release configurations remain to be selected.

Define applicability before execution, including architectures without generation or training support. A failed required row remains incomplete; missing dependencies, invalid configurations and unexecuted tests must not shrink the required scope. Diffusers requires a separate inventory if included.

Use isolated architecture probes and version-matched official tests, followed by representative full-size workloads. Report transfer, forward, backward/update and generation separately. Tiny configurations do not establish full-size model capacity; CPU fallback may preserve correctness but does not establish accelerator-native execution or performance. `torch.compile` coverage is separate from eager coverage.

### G2 — C++ dispatch and native artifacts

Define the delivered set at ATen-overload granularity, including supported dtype, layout, out/in-place behavior and fallback. The existing wrapper implementation calls FlagGems `liboperators.so`; availability depends on both the compiled kernel set and the active route configuration. A route name alone is insufficient evidence.

Hygon is the roadmap priority, but the current platform table pins `FLAGOS_BUILD_FLAGGEMS_CPP=OFF` because a DTK-compatible `liboperators.so` is absent. Hygon therefore still needs the dependency, build/route integration and device acceptance. MetaX permits an explicitly enabled build with a matching MACA library.

Torch-FL also has a separate Native Host path, selected by `FLAGOS_BUILD_NATIVE_HOST`. Compiling FlagGems host code through that path does not by itself complete the `liboperators.so` wrapper deliverable. Any proposed replacement must explicitly reconcile G2's design and acceptance scope.

### G3 — Software low precision

The current Hygon/MetaX `soft_lowp` path provides FP8 and packed FP4 matrix-operation foundations. The newer `_scaled_mm`/`_scaled_mm.out` implementation supports two rank-2 `float8_e4m3fn` operands with one device FP32 scale per operand, and FP8 E4M3FN, FP16, BF16 or FP32 output. A length-N bias is supported for matching FP16/BF16 output; rowwise scales, `scale_result`, fast accumulation and other scaled-GEMM input formats are rejected on this path. It uses the FlagTree/Triton TLE launch bridge.

Freeze a per-format/operator/platform contract covering packed storage, conversion, accumulation, output dtype, rounding/saturation, special values, aliasing and serialization. The scaled-GEMM recipe is narrower than the general FP8/FP4 matrix path; neither establishes arbitrary low-bit workloads or backward support. Record device execution and temporary-memory use, and preserve ordinary dtype behavior. Broader platform coverage and backward/serialization details remain pending.

### G4 — FSDP2 experiment

Profile the baseline before selecting changes to sharding, collective scheduling or memory lifetime. Fix the exact Qwen3-30B checkpoint, data, precision, global batch, topology and communication backend. Compare steady-state step time, tokens/s and peak memory alongside gradients, loss and checkpoint resume. The roadmap's cited external “2x” result is motivation, not a Torch-FL performance promise.

Existing MetaX FSDP2 feature tests and the Qwen3-0.6B comparison are baseline evidence. They do not validate the Qwen3-30B optimization or the Hygon configuration.

**Dependencies and pending decisions:** pin Torch-FL, PyTorch/native ABI, FlagGems, FlagTree and any required FlagCX/runtime artifacts. Confirm the HF version/inventory, C++ overload list and Hygon dependency, low-bit format/operator/platform matrix, FSDP2 strategy/model/topology, and workload-specific quality/performance limits. Historical measurements in the adaptation table require matching source and environment evidence before release use.

## Packaging

**Wheel:** build per-platform Torch-FL wheels in the prepared vendor environment, following the [build workflow](https://github.com/flagos-ai/Torch-FL/blob/main/.github/workflows/build-wheel-common.yml) and [installation guide](https://github.com/flagos-ai/Torch-FL/blob/main/docs/getting-started/installation.md). Current main targets the PyTorch 2.10 minor line; record the exact ABI and dependency combination rather than assuming cross-minor compatibility.

From the Torch-FL root, after selecting the vendor SDK and pinned dependencies:

```bash
FEP_VENDOR=metax  # select the vendor of this build environment
FLAGOS_ACCELERATOR="$FEP_VENDOR" python -m build --wheel --no-isolation
```

For the existing MetaX C++ option, use a separate clean build tree with a compatible MACA FlagGems CMake package/library:

```bash
FLAGOS_ACCELERATOR=metax FLAGOS_BUILD_FLAGGEMS_CPP=ON \
FLAGOS_BUILD_NATIVE_HOST=OFF \
python -m build --wheel --no-isolation
```

The second command is not currently supported for Hygon. Its packaging recipe must accompany the missing C++ integration. Record the wheel's `KERNELS`, `NATIVE_HOSTS`, route configuration, native-library dependencies and artifact hashes. Low-bit support must be declared by format/operator and build; FSDP2 delivery includes reproducible baseline/candidate configurations. Keep release tags, manifests and package versions consistent with the release process.

## Test Plan

Use tests from the source revision matching the installed wheel. For installed-wheel acceptance, stage the tests, benchmarks, scripts and pytest configuration/support files in a validation directory without the source `torch_fl/` package; run the commands below there. Keep the source checkout off `PYTHONPATH` and exclude editable installs. Retain exact commands, imported package paths, environment/artifact identities and raw per-case results. All required cases must execute and pass; collected tests, route counts, skipped cases and overall runner summaries alone do not establish acceptance.

### T1 — Install and identify the feature configuration (G1–G4)

In an isolated vendor environment, with `FEP_WHEEL` set to the artifact path:

```bash
python scripts/tools/torch-fl-preflight --wheel "$FEP_WHEEL" --check-build-env
python -m pip install --no-deps "$FEP_WHEEL"
python - <<'PYTEST'
import torch_fl
import torch
from torch_fl._platform import build_info
print(torch_fl.__file__)
print(build_info())
x = torch.arange(8, dtype=torch.float32, device="flagos:0")
torch.testing.assert_close((x + 1).cpu(), torch.arange(8, dtype=torch.float32) + 1)
PYTEST
```

**Pass:** preflight accepts the intended environment, the imported package resolves to the installed artifact and identifies the expected vendor/kernel sets, and the smoke computation is correct. Separately verify that each feature's required route/capability exists before running T2–T5. Imports and this smoke computation alone do not prove feature execution.

### T2 — Exercise each required HF architecture (G1)

Set `FEP_HF_VERSION` to the pinned installed Transformers version, `FEP_ARCH` to its model-type key and `FEP_REPORT` to a unique report prefix. In the environment containing its official test dependencies:

```bash
python tests/manual/transformers_hf_tests.py --list-models
TORCH_DEVICE_BACKEND_AUTOLOAD=0 \
python tests/manual/transformers_model_probe.py \
  --transformers-version "$FEP_HF_VERSION" --model "$FEP_ARCH" \
  --device flagos --out "${FEP_REPORT}-probe.json"
TORCH_DEVICE_BACKEND_AUTOLOAD=0 \
python tests/manual/transformers_hf_tests.py \
  --transformers-version "$FEP_HF_VERSION" --model "$FEP_ARCH" \
  --out "${FEP_REPORT}-official.json"
```

**Pass:** reconcile listed architectures with the frozen inventory; each required stage/test actually passes on each required platform using the runner's version-matched references and tolerances. Inspect per-stage and per-test records: probe `PASS` can include `UNSUPPORTED` or absent stages; official-test `PASS` can include skips/xfails, and collect-only mode is not execution. Only predeclared inapplicable cases may be excluded. Preserve fallback attribution; add workload-specific full-size tests and their commands before claiming complete coverage.

### T3 — Verify C++ routing, semantics and performance (G2)

On a C++-enabled wheel, use a reviewed route configuration (`FEP_CPP_CONF`) selecting the intended C++ overloads:

```bash
FLAGOS_BACKEND_CONFIG="$FEP_CPP_CONF" \
python -m pytest -q tests/integration/ops/test_flaggems_cpp_dispatch.py
```

**Pass:** the build record contains `flaggems_cpp`, every selected test executes, dispatch logs identify the C++ path, and numerical results match the test references. The existing suite covers a small subset; extend it to every declared overload's dtype/layout, mutation/alias and fallback contract. Required tests skipped because the native library is absent fail G2 acceptance.

Compare a fixed representative model under Python and C++ routing with the same kernels, inputs, dependencies and precision. Verify correctness and routes before timing; measure synchronized end-to-end latency/throughput with logging disabled and compilation/warmup separated. Model/configuration commands and performance gates remain TBD. Operator microbenchmarks or Native Host timings cannot replace this comparison.

### T4 — Validate low-bit semantics and measured execution (G3)

On each declared low-bit build, first require the actual software scaled-GEMM capability:

```bash
python - <<'PYTEST'
import torch_fl
import torch
capability = getattr(torch.ops.flagos, "_has_software_scaled_mm", None)
assert capability is not None and capability()
PYTEST
python -m pytest -q tests/integration/common/test_soft_lowp_scaled_mm.py \
  tests/integration/ops/test_soft_lowp_gate_dispatch.py
```

**Pass:** the declared paths execute on the device, numerical/packed-byte references and output aliasing rules hold, and unsupported requests fail explicitly. Some common tests pass by verifying rejection on an unsupported platform; that branch is not evidence of low-bit execution. Retain strict-routing checks, inspect case applicability, and supplement shape/dtype-only smoke checks with value tests for every required format/operator. Backward and serialization commands remain TBD with their contracts.

The existing scaled-GEMM benchmark provides native-reference capture and per-shape performance checks. Run the reference in a stock NVIDIA environment with native FP8, and the candidate in the selected Torch-FL environment:

```bash
python benchmarks/soft_lowp_scaled_mm.py capture --backend nvidia \
  --output reference.pt --workload-precision
python benchmarks/soft_lowp_scaled_mm.py capture --backend flagos \
  --output candidate.pt --workload-precision --benchmark --repeats 101
python benchmarks/soft_lowp_scaled_mm.py compare \
  --reference reference.pt --candidate candidate.pt
```

**Pass/evidence:** save all numerical differences and performance rows. The benchmark enforces `BF16 latency / software FP8 latency >= 0.70` independently at `(M,K,N)=(1,4096,4096)` and `(128,4096,4096)`; this existing benchmark gate is not a universal model speedup target. Its comparison exits nonzero for any bitwise mismatch, including general random inputs. A failed comparison must not be reported as passed: agreed quality limits for non-exact workloads and additional release cases remain pending.

### T5 — Validate the FSDP2 baseline and candidate (G4)

A supporting MetaX baseline check, in its documented four-device environment:

```bash
python tests/manual/metax/test_fsdp2_features_metax.py --world-size 4
```

**Pass:** its sharding, mixed-precision, optimizer, gradient, state-dict, offload and mesh assertions pass. The retained [Qwen3 comparison](https://github.com/flagos-ai/Torch-FL/blob/main/tests/manual/metax/test_qwen3_fsdp2_metax.py) additionally compares a 0.6B training workload with native vendor Torch; it is not the required optimization experiment.

For the selected Qwen3-30B configuration on both MetaX and Hygon, run the same initialized weights and batches with the optimization off/on. Require matching sharding/gradient/checkpoint semantics and loss behavior, then compare steady-state step time, tokens/s and peak memory under the agreed criteria. Verify checkpoint resume and restoration of the baseline path. Candidate switches, launch commands and performance limits remain TBD; retain G4 as an experiment until results support an adoption decision.

### Release acceptance

Complete the frozen G1 inventory, the declared G2/G3 capability matrices and their passing installed-wheel tests. Document the G4 experiment and decision without converting an external result into a promised gain. Existing deployments must retain the relevant ordinary-dtype/model/distributed regressions; compare upgrades on matched configurations and verify recovery of the previous working environment. Missing mandatory evidence or a changed scope must be explicit in the tracking issue.

## Related PRs

Merge state tracks code or test infrastructure, not FlagOS 2.3 acceptance. All PRs below target Torch-FL `main`.

| Goals | Implementation / supporting evidence | Acceptance |
|---|---|---|
| G1 | [#236](https://github.com/flagos-ai/Torch-FL/pull/236), merged: official Transformers per-architecture test harness. | T1/T2 and the full seven-platform inventory remain pending. |
| G2 | [#31](https://github.com/flagos-ai/Torch-FL/pull/31), merged: initial C++ wrappers/tests; [#56](https://github.com/flagos-ai/Torch-FL/pull/56), merged: MetaX integration baseline. Historical switches/routes have since changed; use current build records/configuration. | T1/T3; Hygon dependency/integration PRs and end-to-end acceptance pending. |
| G3 | [#219](https://github.com/flagos-ai/Torch-FL/pull/219), merged: shared MetaX/Hygon software FP8/FP4 foundation; [#945](https://github.com/flagos-ai/Torch-FL/pull/945), merged: E4M3FN scaled GEMM and packed-FP4 RHS correction. | T1/T4; complete format/platform matrix and release quality evidence pending. |
| G3 | [#1026](https://github.com/flagos-ai/Torch-FL/pull/1026), open: BW1000-specific FP8 launch path and qualification in Hygon CI. | Proposed implementation/validation work; not merged support or an acceptance result. |
| G4 | [#62](https://github.com/flagos-ai/Torch-FL/pull/62), merged: MetaX FSDP2 fixes and 0.6B baseline tests. Qwen3-30B optimization PRs: TBD. | T5 on both target vendors remains pending. |
