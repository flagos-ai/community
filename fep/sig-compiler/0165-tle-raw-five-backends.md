# FEP-0165: TLE Raw Integration on Five Accelerator Backends

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** @i3wanna2

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

Complete [FlagTree](https://github.com/flagos-ai/FlagTree) TLE Raw integration on at least five domestic backends: Enflame GCU400, Iluvatar BI150, Huawei Ascend 910B, Hygon BW1000 and Kunlunxin P800. Enable Triton/TLE kernels to call vendor device code and exchange data with it. Use these calls to supplement TLE in operator workloads, prioritizing Hygon.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagTree `0.8.0+triton3.5`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.5) · [FlagTree `0.8.0+triton3.6`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.6)

The tags include Raw paths for all five targets. The XPU overlay imports `runtime`, `merge` and `source_store`; their implementations are absent from the tagged overlay. [XPU imports](https://github.com/flagos-ai/FlagTree/blob/d88ff461b0a523320bdf961512a42946de676499/third_party/xpu/python/triton/experimental/tle/raw/__init__.py)

**Known issues** — The P800 wheel dependency that supplies the three XPU Raw imports remains unidentified. No installed-wheel device-call result resolves that gap. [Acceptance #240](https://github.com/flagos-ai/community/issues/240)

**Next release** — Resolve the intermittent Hygon matrix-multiplication mismatch and restore the excluded case. [Hygon exclusion](https://github.com/flagos-ai/FlagTree/pull/1685) [Follow-up #241](https://github.com/flagos-ai/community/issues/241)

## Goals

| Goal | Deliverable |
|---|---|
| G1 — Backend integration | Compile/link vendor device code into Triton/TLE kernels, pass arguments and return or write results through the backend interfaces below. Package and run the resulting kernels on all five named targets. |
| G2 — Operator use | Validate Raw in selected operator workloads that need vendor device code, prioritizing Hygon. Check correctness and compare performance with a vendor-native or agreed reference. The workload list remains TBD. |

| Backend / target | Source branch | Raw functionality |
|---|---|---|
| Enflame GCU400 | `main` | TOPS device functions with pointer/scalar and tensor arguments; deferred compilation targeting GCU400. |
| Iluvatar BI150 | `main` | CoreX device functions through `call`/`call_smem`; tensor results, shared-memory buffers and eager/deferred compilation. |
| Huawei Ascend 910B | `triton_v3.5.x` | AscendC device functions through the `cann` dialect and `tle_raw.call`; UB buffers and explicit output operands. |
| Hygon BW1000 | `main` | HIP/MLIR device code through `call`/`call_smem`; shared-memory buffers and eager/deferred compilation. |
| Kunlunxin P800 | `main` | XPU3 device code with pointer/scalar arguments; source or precompiled object payloads linked through the XPU backend. |

## Design Details

Register vendor code with `dialect`, invoke it through the backend's Raw call interface, and compile/link it into the surrounding Triton/TLE kernel. Argument lowering and output aliasing must match the backend ABI; `call_smem` keeps results in shared buffers where supported. Eager/deferred here describes when Raw code is compiled, not eager/graph execution. The table defines each backend's interface scope rather than requiring identical capabilities across backends.

Raw supplements TLE where a workload needs vendor-native code. Separate layout/pipeline optimization is outside scope. The G2 workload matrix, reference choices and acceptance criteria remain TBD.

## Packaging

Include TLE Raw in the corresponding FlagTree wheel and publish its examples and required payloads with the source. Build from the branch above using [FlagTree's build prerequisites](https://github.com/flagos-ai/FlagTree#readme), the backend SDK and its `FLAGTREE_BACKEND` setting:

```bash
python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist
```

Record the compiler/runtime dependencies with each artifact: TOPS/`topscc` for Enflame, CoreX for Iluvatar, CANN/`ccec`/`llvm-link` and `torch_npu` for Ascend, and DTK/HIP plus the matching MLIR bindings for Hygon. XPU source compilation requires the vendor toolchain and backend components; a precompiled `.o` path still requires compatible linking/runtime components and the payload itself. Verify that the delivered XPU package and its declared dependencies supply the required components.

## Test Plan

Run the repository tests below from the listed branch against its packaged backend build. Record the physical device, source revision, SDK/driver, Raw compiler and PyTorch/FlagTree versions. Each named target requires numerical device-test results; report compiler-only checks, simulation and skips separately. Confirm that the intended Raw payload executed; a fallback path does not establish Raw coverage.

### G1: backend integration

**Enflame GCU400:** On GCU400 hardware, run the TOPS examples with the matching compilation target:

```bash
GCU_ARCH=gcu400 python3 -m pytest -q \
  third_party/enflame/python/test/tle/raw/tops/test_tops_scripts.py
```

**Check:** Compile and execute the TOPS functions. Verify vector addition, tensor-argument addition, softmax, matrix multiplication and TopK using the scripts' numerical assertions. The runner executes each standalone script and propagates nonzero exits; retain the per-script results. Setting `GCU_ARCH` alone does not verify the physical device.

**Iluvatar BI150:** Run IR/ABI regressions and device cases:

```bash
python3 -m pytest -q \
  third_party/iluvatar/python/test/unit/tle/test_tle_raw.py \
  third_party/iluvatar/python/test/unit/tle/test_tle_raw_deferred_tutorial.py
```

**Check:** Verify pointer address spaces, tensor results and shared-buffer lowering. Run the device assertions for vector addition, shared-buffer updates, CoreX SME loads and matrix multiplication under eager/deferred compilation.

**Huawei Ascend 910B:** In the `triton_v3.5.x` checkout, configure CANN, `ccec`, `llvm-link` and `torch_npu`, then run:

```bash
python3 python/tutorials/tle/custom/test_dialect_custom_ops.py
python3 python/tutorials/tle/custom/test_custom_ops.py
```

**Check:** Verify int32/FP16 addition through the CANN source-compilation path, including UB staging and output aliasing. Run the built-in Raw operation checks for gather, sort and reduction.

**Hygon BW1000:** In the DTK/HIP environment, run:

```bash
python3 third_party/hcu/python/tutorials/tle/raw/hip/01-vector-add.py
python3 third_party/hcu/python/tutorials/tle/raw/hip/03-matrix-multiplication-smem-defered.py
python3 third_party/hcu/python/tutorials/tle/raw/mlir/01-vector-add-defered.py
python3 third_party/hcu/python/tutorials/tle/raw/mlir/03-matrix-multiplication-smem.py
```

**Check:** Compare HIP/MLIR vector addition and shared-memory matrix multiplication with the scripts' references. The HIP deferred-matmul and MLIR deferred-vector-add scripts each exercise eager and deferred compilation. Retain results for both modes; these cases do not establish coverage of every HIP/MLIR tutorial.

**Kunlunxin P800:** With the XPU backend package and toolchain installed, run compiler regressions and the XPU3 device test separately:

```bash
python3 -m pytest -q \
  third_party/xpu/test/tle_raw/test_tle_raw_deferred.py \
  third_party/xpu/test/tle_raw/test_tle_raw_cluster_ir.py

python3 -m pytest -q \
  third_party/xpu/python/test/unit/language/test_tle_raw_payload_signature.py

TRITON_XPU_ARCH=3 python3 -m pytest -q \
  third_party/xpu/test/tle_raw/vector_add/test_tle_raw_vector_add.py
```

**Check:** Compiler tests cover registration, IR lowering, payload linking and rejection of incompatible call signatures; they require the backend/compiler components even without a device. The vector-add test must execute on P800 and match the PyTorch CPU and Triton references, including partial tiles and unwritten-output detection. A skipped device test is incomplete acceptance. Separately validate the precompiled-object path with a consumer such as FlagGems reflection padding; its reproducible workload and command remain TBD.

### G2: operator use

Select workloads prioritizing Hygon and the vendor-provided Iluvatar/Enflame scenarios. Existing candidates with correctness and timing entry points are:

```bash
# Hygon: FP16/BF16 sorting, then a PyTorch latency comparison.
python3 third_party/hcu/python/tutorials/tle/raw/hip/05-sort.py
# Iluvatar: FP16/BF16 sorting over the script's shape matrix.
python3 third_party/iluvatar/python/tutorials/tle/raw/cuda/05-sort-iluvatar.py
# Enflame GCU400: FP32 TopK correctness plus per-shape timing.
GCU_ARCH=gcu400 python3 third_party/enflame/python/test/tle/raw/tops/04-topk-mradix.py --bench
```

**Check:** Sorting values and indices match the stable PyTorch reference for ascending/descending cases. TopK values and their associated indices pass the script's checks, including ties and unaligned K. Each benchmark reports reference and Raw latency. Use nontrivial inputs that reach a Raw call; trivial fast paths do not establish coverage. The final workload selection and device acceptance remain pending.

For each agreed workload, record the Raw call site, inputs, dtype, accuracy tolerance and reproducible commands. Compare complete operator latency with the vendor-native implementation or agreed reference on the same device and runtime environment, after correctness passes. Separate compilation from steady-state timing and report both latencies. This FEP sets no numerical speedup threshold for G2.

**Release acceptance:** All five named targets have usable packages and pass G1 within their declared interface scope; the agreed G2 workloads pass their recorded correctness/performance criteria. Resolve the workload and object-path TBDs and attach hardware evidence to the tracking issue before advancing to `Implemented`.

## Related PRs

### FlagTree

- `release/v0.8.0-triton3.5` · Ascend Raw calls and Triton 3.5 Raw foundation — [#1238](https://github.com/flagos-ai/FlagTree/pull/1238), [#1321](https://github.com/flagos-ai/FlagTree/pull/1321).
- `release/v0.8.0-triton3.6` · Enflame backend, deferred compilation and EFSHMEM — [#602](https://github.com/flagos-ai/FlagTree/pull/602), [#835](https://github.com/flagos-ai/FlagTree/pull/835), [#1619](https://github.com/flagos-ai/FlagTree/pull/1619), [#1653](https://github.com/flagos-ai/FlagTree/pull/1653).
- `release/v0.8.0-triton3.6` · Kunlunxin, Iluvatar and Hygon Raw paths and operator examples — [#1155](https://github.com/flagos-ai/FlagTree/pull/1155), [#1184](https://github.com/flagos-ai/FlagTree/pull/1184), [#1330](https://github.com/flagos-ai/FlagTree/pull/1330), [#1508](https://github.com/flagos-ai/FlagTree/pull/1508), [#1613](https://github.com/flagos-ai/FlagTree/pull/1613), [#1633](https://github.com/flagos-ai/FlagTree/pull/1633).
- `release/v0.8.0-triton3.6` · HCU Raw test exclusion — [#1685](https://github.com/flagos-ai/FlagTree/pull/1685).

### FlagGems

- `release/v5.5.0` · Kunlunxin reflection padding object and consumer — [#6767](https://github.com/flagos-ai/FlagGems/pull/6767).
