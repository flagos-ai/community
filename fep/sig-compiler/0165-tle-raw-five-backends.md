# FEP-0165: TLE Raw Integration on Five Accelerator Backends

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** @i3wanna2

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

Complete [FlagTree](https://github.com/flagos-ai/FlagTree) TLE Raw integration on at least five domestic backends: Enflame GCU400, Iluvatar BI150, Huawei Ascend 910B, Hygon BW1000 and Kunlunxin P800. Enable Triton/TLE kernels to call vendor device code and exchange data with it. Use these calls to supplement TLE in operator workloads, prioritizing Hygon.

## Goals

| Goal | Deliverable |
|---|---|
| G1 — Backend integration | Compile/link vendor device code into Triton/TLE kernels, pass arguments and return or write results through the backend interfaces below. Package and run the resulting kernels on all five named targets. |
| G2 — Operator use | Validate Raw in operator-team workloads that need it to supplement TLE, prioritizing Hygon. Check correctness and compare performance with a vendor-native or agreed reference. The workload list is pending confirmation with the operator teams. |

| Backend / target | Source branch | Raw functionality |
|---|---|---|
| Enflame GCU400 | `main` | TOPS device functions with pointer/scalar and tensor arguments; deferred compilation targeting GCU400. |
| Iluvatar BI150 | `main` | CoreX device functions through `call`/`call_smem`; tensor results, shared-memory buffers and eager/deferred compilation. |
| Huawei Ascend 910B | `triton_v3.5.x` | AscendC device functions through the `cann` dialect and `tle_raw.call`; UB buffers and explicit output operands. |
| Hygon BW1000 | `main` | HIP/MLIR device code through `call`/`call_smem`; shared-memory buffers and eager/deferred compilation. |
| Kunlunxin P800 | `main` | XPU3 device code with pointer/scalar arguments; source or precompiled object payloads linked through the XPU backend. |

[TLE Raw vendor integration examples](https://jwolpxeehx.feishu.cn/wiki/Ipvbwa1WYintOwkmNzUchJJun0c)

## Design Details

Register vendor code with `dialect`, invoke it through the backend's Raw call interface, and compile/link it into the surrounding Triton/TLE kernel. Argument lowering and output aliasing must match the backend ABI; `call_smem` keeps results in shared buffers where supported. Eager/deferred here describes when Raw code is compiled, not eager/graph execution. The table defines each backend's interface scope rather than requiring identical capabilities across backends.

Raw supplements TLE where a workload needs vendor-native code. This proposal does not add a separate layout/pipeline optimization target or the distributed-operator count/performance targets of FEP-0164. The G2 workload matrix, reference choices and acceptance criteria remain TBD with the operator teams.

## Packaging

Include TLE Raw in the corresponding FlagTree wheel and publish its examples and required payloads with the source. Build from the branch above using [FlagTree's build prerequisites](https://github.com/flagos-ai/FlagTree#readme), the backend SDK and its `FLAGTREE_BACKEND` setting:

```bash
python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist
```

Record the compiler/runtime dependencies with each artifact: TOPS/`topscc` for Enflame, CoreX for Iluvatar, CANN/`ccec`/`llvm-link` and `torch_npu` for Ascend, and DTK/HIP plus the matching MLIR bindings for Hygon. XPU source compilation requires the vendor toolchain and backend components; a precompiled `.o` path still requires compatible linking/runtime components and the payload itself. Confirm the delivered XPU package's contents rather than assuming a source checkout or generic image supplies them.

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

Select workloads with the operator teams, prioritizing Hygon and the vendor-provided Iluvatar/Enflame scenarios. Existing candidates with correctness and timing entry points are:

```bash
# Hygon: FP16/BF16 sorting, then a PyTorch latency comparison.
python3 third_party/hcu/python/tutorials/tle/raw/hip/05-sort.py
# Iluvatar: FP16/BF16 sorting over the script's shape matrix.
python3 third_party/iluvatar/python/tutorials/tle/raw/cuda/05-sort-iluvatar.py
# Enflame GCU400: FP32 TopK correctness plus per-shape timing.
GCU_ARCH=gcu400 python3 third_party/enflame/python/test/tle/raw/tops/04-topk-mradix.py --bench
```

**Check:** Sorting values and indices match the stable PyTorch reference for ascending/descending cases. TopK values and their associated indices pass the script's checks, including ties and unaligned K. Each benchmark reports reference and Raw latency. Use nontrivial inputs that reach a Raw call; trivial fast paths do not establish coverage. These examples are candidates, not a confirmed operator-team workload list or device acceptance results.

For each agreed workload, record the Raw call site, inputs, dtype, accuracy tolerance and reproducible commands. Compare complete operator latency with the vendor-native implementation or agreed reference on the same device and runtime environment, after correctness passes. Separate compilation from steady-state timing and report both latencies. This FEP sets no numerical speedup threshold for G2.

**Release acceptance:** All five named targets have usable packages and pass G1 within their declared interface scope; the agreed G2 workloads pass their recorded correctness/performance criteria. Resolve the workload and object-path TBDs and attach hardware evidence to the tracking issue before advancing to `Implemented`.

## Related PRs

Checkboxes record merge status, not device acceptance.

### G1 — backend integration

- [x] [FlagTree #602](https://github.com/flagos-ai/FlagTree/pull/602) (`triton_v3.6.x`) and [#835](https://github.com/flagos-ai/FlagTree/pull/835) (`main`) — Enflame Raw integration and deferred TOPS compilation.
- [x] [FlagTree #1619](https://github.com/flagos-ai/FlagTree/pull/1619) — Enflame backend/TOPS runtime updates and G2 TopK examples on `main`.
- [x] [FlagTree #1653](https://github.com/flagos-ai/FlagTree/pull/1653) — Related runtime work: per-kernel Raw initialization hooks and Enflame EFSHMEM integration.
- [x] [FlagTree #1184](https://github.com/flagos-ai/FlagTree/pull/1184) — Iluvatar Raw integration.
- [x] [FlagTree #1321](https://github.com/flagos-ai/FlagTree/pull/1321) — Backport the Raw foundation to `triton_v3.5.x`.
- [x] [FlagTree #1238](https://github.com/flagos-ai/FlagTree/pull/1238) — Ascend Raw call interface and CANN dialect on `triton_v3.5.x`.
- [x] [FlagTree #1508](https://github.com/flagos-ai/FlagTree/pull/1508) — Hygon HIP/MLIR Raw support, DUSHMEM examples and G2 sorting example.
- [x] [FlagTree #1613](https://github.com/flagos-ai/FlagTree/pull/1613) — HCU Raw code generation: conditional `dcc` selection with `aillvm` fallback.
- [x] [FlagTree #1155](https://github.com/flagos-ai/FlagTree/pull/1155) and [#1330](https://github.com/flagos-ai/FlagTree/pull/1330) — Kunlunxin Raw integration.

### G2 — operator consumers

- [x] [FlagTree #1633](https://github.com/flagos-ai/FlagTree/pull/1633) — Iluvatar Raw sorting example.
- [x] [FlagGems #6767](https://github.com/flagos-ai/FlagGems/pull/6767) (`master`) — Kunlunxin reflection-padding object payload and consumer call site; also supports G1 object-path validation.
