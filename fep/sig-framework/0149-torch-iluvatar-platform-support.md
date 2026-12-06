# FEP-0149: Iluvatar Platform Support in Torch-FL

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** @lvyufeng

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

## Summary

Deliver Iluvatar platform support in [Torch-FL](https://github.com/flagos-ai/Torch-FL), covering the device runtime, selected operator and model workloads, and an installable wheel with a documented capability matrix. This implements the Iluvatar workstream in the [FlagOS 2.3 framework roadmap](https://jwolpxeehx.feishu.cn/wiki/Czb9wFQbkicvm0kzxhXcBrKdnrf); BI-V150 with CoreX 4.5.0 is the existing integration baseline.

## Motivation

Torch-FL already has an Iluvatar build target, independent CoreX runtime, FlagGems and native vendor routes, and a hardware CI lane. Release support requires qualifying these components together against the delivered wheel and selected workloads. Device initialization, configured routes and historical bring-up results alone do not establish model correctness or completed platform acceptance.

### Goals

- **G1 — Runtime and operators:** Deliver device enumeration, allocation, streams/events, tensor transfers and the selected operator routes through the `flagos` API, with verified numerical and mutation/aliasing behavior.
- **G2 — Model execution:** Complete the agreed inference and training matrix, validating forward results, gradients and optimizer updates against independent references.
- **G3 — Distribution:** Provide a reproducible Iluvatar wheel build, installation instructions and a versioned report of supported capabilities, fallbacks and unsupported cases.

### Non-Goals

Other new chips, full HF architecture coverage, and distributed/compile capabilities outside the selected matrix. The broader coverage work is tracked in [FEP-0148](https://github.com/flagos-ai/community/pull/148); its seven-platform target does not establish Iluvatar coverage.

## Proposal

Users install the Iluvatar wheel in the documented CPU PyTorch/CoreX environment and move tensors or models to `flagos`. The capability report identifies the supported overloads, dtypes, layouts and model execution modes. Operations may use FlagGems, native CoreX libraries or a documented CPU fallback; unsupported requests must fail clearly. A successful fallback is reported as such and is not counted as device-native coverage.

## Design Details

### G1 — Runtime ownership and dispatch

The current runtime calls CoreX's CUDA-shaped C API directly, with its own allocator, per-device default streams and thread-local current-stream selection. It links the active official CPU PyTorch core, without vendor `libtorch_cuda.so` or `libc10_cuda.so`. The compatibility layer supplies the device interfaces needed by FlagGems/FlagTree; `torch.version.cuda` remains `None`. Device properties must describe the actual hardware so the compiler selects the correct target.

The generated `backends_iluvatar.conf` selects FlagGems Python/Triton, the native `iluvatar` slot or `none` (CPU fallback). Native kernels call CoreX ixdnn/ixblas directly on device storage. Existing work includes BF16 GEMM, device dtype conversion and a bounded fused-attention path; each has its own eligibility checks. For example, the fused path requires BF16 self-attention, head dimensions 64/128/256, no explicit mask and zero dropout, with supported grouped-query shapes. Other calls retain the composite path. Configuration or registration counts do not prove that every case runs natively.

Freeze the required overload/dtype/layout set and fallback policy before acceptance. Preserve out/in-place and aliasing semantics, and verify which path actually executes. Current builds enable vendor and FlagGems kernels; `FLAGOS_BUILD_FLAGGEMS_CPP` is pinned off because CoreX has no matching `liboperators.so`.

### G2 — Workload qualification

Select model/checkpoint revisions, Transformers versions, precision, input sizes and training recipes. Existing Qwen3 inference/training tests provide executable smoke checks, but the current Iluvatar CI configuration has no model mount and does not schedule these groups. Add the selected workloads and independent output/gradient/update comparisons before claiming model support. Passing a tiny probe or generating nonempty text does not establish full-model accuracy.

### G3 — Compatibility and remaining decisions

The CI baseline uses Python 3.12, official `torch==2.10.0+cpu` and CoreX 4.5.0. Pin the delivered Torch-FL, FlagTree/FlagGems wheels, driver/SDK and C++ ABI; this baseline is not a claim of compatibility with every version or Iluvatar device. Keep platform configuration isolated and run affected existing-platform regressions.

**Pending:** final device/software matrix, operator and model inventories, numerical/stability limits, delivery location and dependency redistribution rules. Chip admission involves sig-chip; operator/compiler dependencies involve sig-operator and sig-compiler. Communication artifacts and distributed tests are required only if that capability is added to scope.

## Packaging

**Wheel:** the Iluvatar build already exists. Prepare the environment using the [vendor installation guide](https://github.com/flagos-ai/Torch-FL/blob/main/docs/vendors/iluvatar/installation.md), [CI configuration](https://github.com/flagos-ai/Torch-FL/blob/main/.github/configs/iluvatar.yml) and matching dependency pins. Consume the published FlagTree/FlagGems wheels. From a clean Torch-FL checkout, with `COREX_PATH` pointing to the verified SDK:

```bash
FLAGOS_ACCELERATOR=iluvatar FLAGOS_BUILD_NATIVE_HOST=0 \
python -m build --wheel --no-isolation
```

This command selects the ordinary wheel. Native Host is a separate build mode; qualify it separately if included in the release. Record the wheel hash, source revision, `KERNELS`/`NATIVE_HOSTS`, route configuration and compatibility manifest. CoreX runtime/driver libraries are environment prerequisites; do not substitute vendor libtorch for the official CPU core. Record `FLAGOS_SDK_VERSION` from the actual build environment.

The current platform table has an empty `pypi_lane`: CI can build/test Torch-FL wheels, but this does not establish package-index publication. Select a release delivery location, retain reproducible installation artifacts, and keep release tags, manifests and package versions consistent. Verify upgrade on matched configurations and recovery of the previous working environment.

## Test Plan

Run tests from the revision matching the installed wheel. Stage `tests/`, the required scripts/configuration and pytest support files in a validation directory without the source `torch_fl/` package; exclude editable installs and source-checkout `PYTHONPATH`. Retain commands, imported package paths, dependency identities and per-case reports. Freeze required cases before execution; skips, xfails, missing models and unexecuted groups do not count as passing required cases.

### T1 — Install and identify the runtime (G1, G3)

In the prepared BI-V150 CI environment, with `FEP_WHEEL` set to the built artifact:

```bash
python scripts/tools/torch-fl-preflight --wheel "$FEP_WHEEL" --check-build-env
python -m pip install --no-deps "$FEP_WHEEL"
TORCH_DEVICE_BACKEND_AUTOLOAD=0 \
python .github/scripts/verify_iluvatar.py --device
```

**Pass:** preflight accepts the intended environment; the audit checks the installed CPU core and package paths, absence of CUDA libtorch linkage, the BI-V150 Triton target and correct device arithmetic. This verifier is specific to the documented Python 3.12 CI environment under `/opt/torch-fl-iluvatar-venv`; a different release environment needs an equivalent audit with its own expected paths and versions. Save the wheel build record and loaded backend configuration as well.

### T2 — Use device memory, transfers, streams and events (G1)

For the ordinary wheel:

```bash
python -m pytest -q \
  tests/integration/common/test_registration.py \
  tests/integration/common/test_allocator.py \
  tests/integration/common/test_transfer.py \
  tests/integration/common/test_stream.py \
  -k "not native and not compiled_stream_chain"
```

**Pass:** device selection, allocator accounting, host/device copies, strided values, stream operations and event ordering satisfy the existing assertions and CPU references. The selection excludes Native Host variants and the compiled stream chain; if those modes are delivered, run their applicable cases too. Device-selection/copy checks alone do not establish distributed training support.

### T3 — Verify operator semantics and execution paths (G1, G2)

Supporting tests for existing GEMM, dtype-conversion and attention paths:

```bash
FLAGOS_LOG=dispatch python -m pytest -q -s \
  tests/integration/ops/test_iluvatar_gemm_dispatch.py \
  tests/integration/ops/test_iluvatar_dtype_cast.py \
  tests/integration/ops/test_iluvatar_sdpa_route.py
```

**Pass:** selected cases actually execute and match their CPU references at the tests' stated tolerances. Record the configured and observed routes, including CPU fallback. The SDPA test can skip when another route is configured; even an `iluvatar` conf key does not prove that the fused branch ran. A fused-kernel claim additionally requires kernel-level execution evidence. Extend these examples to the full declared overload/dtype/layout, error, mutation and aliasing matrix; they are not a complete operator inventory.

### T4 — Run the selected inference and training workloads (G2)

Mount the agreed Qwen3 checkpoint at `FEP_MODEL_PATH`, install its pinned Transformers dependencies and set `FEP_TRAIN_STEPS` to the agreed run length. Existing single-device smoke entry points are:

```bash
python -m pytest -q -s tests/integration/test_qwen3_infer.py \
  --model "$FEP_MODEL_PATH"
python -m pytest -q -s tests/integration/test_qwen3_train.py \
  --model "$FEP_MODEL_PATH" --steps "$FEP_TRAIN_STEPS"
```

**Pass/evidence:** inference produces tokens and nonempty decoded output; training completes forward/backward/AdamW steps with finite loss and at least one gradient present. The existing scripts use FP16 eager inference and FP32 eager training. Their assertions do not compare model accuracy, gradient values or parameter updates with an independent reference. Supplement them with paired references on identical weights/inputs and agreed numerical/stability limits for every required workload. Exact release checkpoints, additional recipes and comparison commands remain TBD. Report timing with compilation/warmup separated, without inventing a speedup target.

### Release acceptance

G1–G3 require the declared capability matrix, passing installed-wheel tests, usable delivery artifacts and instructions, and affected-platform regression evidence. Record fallback and unsupported cases explicitly. Keep proposal approval, merged implementation and release acceptance separate; put run results and remaining gaps in the tracking issue after this FEP merges.

## Related PRs

These Torch-FL PRs target `main`. Merge state is separate from FlagOS 2.3 acceptance.

| Goals | Implementation / supporting evidence | Acceptance |
|---|---|---|
| G1, G3 | [#514](https://github.com/flagos-ai/Torch-FL/pull/514), merged: initial Iluvatar platform and FlagGems integration; [#527](https://github.com/flagos-ai/Torch-FL/pull/527), merged: native ixdnn/ixblas backend. | Historical foundation; use current build/configuration, not the initial route counts or ABI settings. T1–T3 pending for release. |
| G1, G3 | [#593](https://github.com/flagos-ai/Torch-FL/pull/593), merged: independent CoreX runtime, stream ownership and CPU-PyTorch linkage. | T1/T2 and the selected release environment remain to be qualified. |
| G1, G2 | [#660](https://github.com/flagos-ai/Torch-FL/pull/660), merged: BF16 vendor GEMM and transposed-weight handling; [#797](https://github.com/flagos-ai/Torch-FL/pull/797), merged: device dtype-cast path. | Bounded operator changes; T3 and complete workload acceptance pending. |
| G1, G2 | [#784](https://github.com/flagos-ai/Torch-FL/pull/784) / [#790](https://github.com/flagos-ai/Torch-FL/pull/790), merged: fused attention and the extended eligibility gate. | T3/T4; historical measurements do not establish all attention shapes or release-model coverage. |
| G1–G3 | [#569](https://github.com/flagos-ai/Torch-FL/pull/569), merged: BI-V150 build/test lane and installed CPU-core audit. | Infrastructure; a complete release run and model qualification remain pending. |
| G3 | [#1028](https://github.com/flagos-ai/Torch-FL/pull/1028), open Draft: a single default Native Host CI wheel and compiler caching. | Proposed build/test-flow changes; not the current main default or completed hardware acceptance. |
| G2 | Release-model qualification PRs/evidence: TBD. | T4 with the agreed references and full workload matrix. |
