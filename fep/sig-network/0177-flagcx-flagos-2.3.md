# FEP-0177: FlagCX Device API, Multi-Backend Validation and PD Disaggregation for FlagOS 2.3

**Status:** `Provisional`

**Created:** 2026-11-16

**Owner:** [@MC952-arch](https://github.com/MC952-arch) (proposed; confirmation pending)

**SIG:** sig-network

**Target Version:** FlagOS 2.3

## Summary

Extend [FlagCX](https://github.com/flagos-ai/FlagCX) device-side communication across domestic accelerators, qualify communication and PyTorch compatibility on at least eight backends, and deliver validated communication-compute fusion and prefill/decode (PD) integration for the specified operators and models. Evaluate GPU-initiated networking (GIN) through XPU NetIO GDA separately from in-network computing (INC), with hardware qualification required for any released capability.

## Motivation

FlagOS 2.2 provides the communication and packaging foundations, but backend availability alone does not establish that an application's device primitives, fused operators or PD deployment work. FlagOS 2.3 must turn those foundations into declared, reproducible support for the selected hardware and workloads.

The [FlagOS 2.2 GA manifest][baseline] pins FlagCX to `v0.14.0` (`d1cf5cb9ae375198437a98622573443b363b1c44`). The scope below is incremental to that release:

| 2.2 source baseline | 2.3 increment |
|---|---|
| PPU Host API/Torch integration, Unified IR, Kunlunxin Device API and existing backend/traits mechanisms | Extend and qualify device execution, IR and bitcode on the selected domestic backends. |
| P2P engine, KV-transfer/RPC improvements and PTD profiling | Integrate and validate the named model/platform/serving configurations and measure end-to-end PD performance. |
| Existing NVIDIA fusion examples and earlier operator work | Qualify AG+GEMM and GEMM+ReduceScatter on the selected domestic backends against vendor-native operations. |
| Wheel packaging for `libflagcx.so`, with optional device bitcode and headers | Extend backend-specific artifacts and verify downstream consumption and installed-package execution. |

Earlier proposals [FEP-0021](0021-flagcx-v0.13.0-new-features.md) and [FEP-0085](0085-flagcx-flagos-2.2-new-features.md) describe prior goals; only the outstanding requirements explicitly included below carry into this proposal.

### Goals

| ID | Deliverable | Completion criterion |
|---|---|---|
| G1 | Qualify Device API on at least three domestic accelerator backends, prioritizing Ascend, Hygon and T-Head PPU | A declared primitive/dtype/topology/runtime matrix passes device-executing tests on each counted backend; matching IR/bitcode is validated where included in that matrix. |
| G2 | Provide reproducible build/regression coverage on at least eight distinct accelerator backends and validate PyTorch compatibility | Each counted backend passes its declared suites, with Host API, Device API, Torch and physical multi-node coverage distinguished. Qualify the planned PyTorch 2.14 target when available and the latest stable CUDA PyTorch at qualification time. |
| G3 | Support AllGather+GEMM and GEMM+ReduceScatter, with operator-side qualification first on Hygon and Iluvatar and CUDA as a reference | Per-rank correctness and intra-/inter-node measurements for agreed shapes/dtypes against equivalent vendor-native operations; the improvement percentage is TBD. |
| G4 | Validate GLM5.2 PD on T-Head and Hygon with at least 3% end-to-end improvement over Mooncake TransferEngine, and Qwen3.6 PD on five chip platforms | Reproducible model-level functional and performance results on the agreed deployment matrix. Qwen candidates are T-Head, Hygon, MetaX, Ascend and MUSA; the final five-platform mapping is TBD. |
| G5.1 | Qualify the GIN provider design and executable hardware test path, using NVIDIA + XPU NetIO GDA as the initial integration | Define the supported GPU-initiated operations and demonstrate completion, remote visibility, failure handling and cleanup on a compatible GPU/NIC environment before committing the capability to 2.3. |
| G5.2 | Establish INC feasibility for Host/Device API | Specify supported operations, numerical semantics, provider/hardware boundary and a runnable validation plan before committing implementation scope. |

G2's candidate matrix is eight domestic backends (Ascend, Hygon, Iluvatar, MetaX, Kunlunxin, MUSA, PPU and Enflame) plus NVIDIA. The acceptance minimum remains eight distinct backends. G1, G3 and G4 have separate vendor matrices; additional implementations do not automatically enlarge their required scope. G5.1 and G5.2 remain conditional, rather than guaranteed 2.3 implementation deliverables.

### Non-Goals

National-standard publication, external project closeout, universal binary packaging RFC [FlagCX #698](https://github.com/flagos-ai/FlagCX/pull/698), and third-party ecosystem admission are outside technical acceptance. This proposal does not require every API, dtype or model on every in-tree backend.

## Proposal

**G1 — Device communication.** Application and compiler consumers use the existing Host API, Device API and unified IR interfaces with a documented backend-specific subset. The support matrix identifies native, Default or SHMEM paths and their kernel-compilation, symmetric-memory and network-provider requirements. Unsupported combinations must produce documented errors or explicit capability exclusions.

**G2 — Compatibility and distribution.** Users obtain matching host libraries, Torch bindings, consumer headers and device bitcode where supported. Backend recipes identify the accelerator, driver, SDK, communication library, MPI, Python/PyTorch and artifact versions. Compatibility covers executing distributed operations from the installed package, as well as building from source.

**G3 — Fused collectives.** Operator consumers execute AG+GEMM and GEMM+ReduceScatter through the FlagCX runtime and supported kernel paths. The declared shape/dtype/topology matrix defines both correctness and vendor-native performance comparisons. Extra UniRunner backends may be qualified using the same criteria without displacing Hygon/Iluvatar priorities.

**G4 — PD serving.** Serving integrations use the P2P engine for KV transfer. Model recipes specify model revision, serving stack, precision, P/D placement, card count, network and request workload. Homogeneous and heterogeneous placements are separate configurations; heterogeneous PD is included only where explicitly agreed in the model matrix. The framework integration supplies runnable model/benchmark recipes, while FlagCX supplies and validates the communication path.

**G5 — Network capabilities.** GIN lets a GPU issue network operations through a selected provider. INC additionally performs specified computation in the network; a working GIN transport does not establish INC support. Each capability requires its own scope and hardware evidence.

## Design Details

### Backend and consumer boundaries (G1, G3)

Use the existing backend/traits and unified-IR mechanisms. Ascend has distinct Default and cann-shmem paths; stronger ordering/completion guarantees must be qualified on the selected path rather than inferred from the presence of an API entry point. Hygon Default/HIP and DUSHMEM are also separate paths. Package host/device artifacts from the same revision and validate their use by the consuming compiler/operator stack.

[FEP-0164](https://github.com/flagos-ai/community/pull/164) owns FlagTree TLE primitives, compiler integration, autotuning and its model-derived fused operators. This FEP owns the FlagCX runtime, communication interfaces, backend validation and PD transport. A consumer test must identify both revisions and the path exercised. FEP-0164's PyTorch comparison does not replace G3's vendor-native baseline.

The FP32 fused benchmarks provide a starting scope. The static UniRunner reduction paths for Hygon, PPU, MUSA and MetaX reject FP16/BF16; extending those paths requires explicit implementation and tests. This limitation is not a statement about every API on those backends. Native-operator interoperability also needs the actual vendor callback; a generic communicator-extension interface alone does not supply HCCL name lookup.

### Compatibility and performance contracts (G2–G4)

Use the same qualified image for development and QA, and rerun affected regressions after driver/SDK changes. Validate existing workloads separately from new-feature acceptance. Compare 2.2 and 2.3 on matching hardware, inputs and dependencies; identify comparisons with changed dependencies as full-stack comparisons. Host/device artifacts must be upgraded or rolled back together to a matching qualified revision.

For GLM, the proposed primary metric is throughput at the same latency SLO: `100 * (FlagCX throughput / Mooncake throughput - 1) >= 3`. The metric, SLO and workload remain TBD before measurement. Report TTFT and inter-token latency alongside throughput, and hold the serving configuration and request distribution constant. Transfer bandwidth alone does not establish the model-level gain.

The [previous PyTorch ecosystem review](https://github.com/pytorch-fdn/ecosystem/issues/68) calls for current PyTorch compatibility, CI across declared backends, documented technical governance and verifiable binary installation. G2 supplies compatibility, CI and artifact evidence; governance documentation is an additional prerequisite to reapplication. Admission itself is an external decision.

### Network provider contract (G5)

Keep Proxy coverage while selecting GDA explicitly for GIN tests. The initial XPU NetIO GDA integration targets NVIDIA Default Device API; the SDK name does not denote Kunlunxin support. Validate put/putValue, signal/wait, flush/barrier and immediate remote-payload visibility within the provider's capability limits. Cumulative signals, one-context operation and unsupported counter/Get/Shadow/TwoSided operations must be represented in the matrix. Host dispatch tests and GPU tests with synthetic queues do not exercise a NIC.

INC needs a separate design for operations, reduction semantics, dtype/tolerance, device/provider requirements and unsupported-operation behavior. Its scope cannot be inferred from GDA.

### Decisions required for an implementable design

| Scope | Unresolved design/acceptance decision |
|---|---|
| G1 | Primitive/dtype/topology subsets, exact hardware/runtime versions and downstream IR consumer cases for each required backend. |
| G2 | Final counted backends and per-backend suites; PyTorch version availability and compatibility matrix. |
| G3 | Iluvatar executable recipe, shapes/dtypes, physical multi-node configurations, accuracy tolerances and vendor-native improvement threshold. |
| G4 | Model revisions, final five-chip mapping, serving recipes and responsibility, homogeneous/heterogeneous scope, GLM metric/SLO and workload. |
| G5.1 / G5.2 | Available GPU/NIC or INC environment, supported operation sets, and whether either capability becomes a 2.3 implementation commitment. |

## Packaging

**Wheel packaging: yes for the host library and Torch extension.** Build one artifact set per backend and supported architecture using [setup.py][setup] and the vendor makefiles. Optional `FLAGCX_BITCODE_ARCH` packaging supports NVIDIA, Iluvatar, Hygon (`du`), MUSA, PPU, MetaX and Enflame toolchains. Ascend and Kunlunxin device bitcode use standalone build paths; they cannot be requested through the same wheel option.

The following are independent builds from a clean FlagCX checkout with submodules and matching SDK/build dependencies. Use a fresh build directory when changing backend or architecture and select an architecture supported by the SDK:

```bash
FLAGCX_ADAPTOR=nvidia FLAGCX_BITCODE_ARCH=sm_90 \
  python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist

FLAGCX_ADAPTOR=du DEVICE_HOME=/opt/dtk CCL_HOME=/opt/dtk \
  FLAGCX_BITCODE_ARCH=gfx906 \
  python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
```

The wheel includes `libflagcx.so` and the Torch extension; requesting bitcode also includes `libflagcx_device.bc` and the matching header payload. Backend-specific SDKs and communication libraries remain external dependencies.

For Ascend, build the standalone AIV/AIC artifacts with the matching CANN and cann-shmem toolchain (`FEP_SHMEM_HOME` denotes its SDK directory):

```bash
make USE_ASCEND=1 USE_SHMEM=1 COMPILE_KERNEL=1 \
  DEVICE_BITCODE_ARCH=Ascend910_9382 SHMEM_HOME="$FEP_SHMEM_HOME" device_bitcode
```

This produces `libflagcx_device.bc` and `libflagcx_device-cube.bc` for compatible LLVM consumers; the bisheng driver does not directly ingest these `.bc` files. Use the [bitcode build rules][bitcode-rules] for backend-specific flags, including Kunlunxin. Downstream linking and execution are part of G1 validation, not established by generating the files.

The GIN qualification build uses the NVIDIA Default path and the XPU NetIO SDK (`GDA_PROVIDER_HOME`):

```bash
: "${GDA_PROVIDER_HOME:?Set the XPU NetIO SDK directory}"
make USE_NVIDIA=1 USE_XPUNETIO=1 COMPILE_KERNEL=1 FORCE_DEFAULT_PATH=1 \
  GDA_PROVIDER_HOME="$GDA_PROVIDER_HOME"
```

## Test Plan

Run from the FlagCX repository root in the corresponding qualified Linux hardware environment. The [platform registry][platforms] and per-platform configuration define available suites and exclusions. Record the release candidate revision, image digest, complete dependency versions, commands, actual device/provider path, rank placement and results in the tracking issue. Skips and host-only tests do not count as device or physical multi-node coverage.

### G1 — Device API and IR consumers

On each corresponding Hygon, Ascend and PPU machine, select its value for `FEP_PLATFORM` and run:

```bash
# Run separately with FEP_PLATFORM=hygon, ascend and ppu.
: "${FEP_PLATFORM:?Select the backend for this hardware environment}"
bash .github/scripts/ci/run_hardware_workload.sh \
  "$FEP_PLATFORM" unittest ".github/scripts/set_env/${FEP_PLATFORM}.sh" device_api
bash .github/scripts/ci/run_hardware_workload.sh \
  "$FEP_PLATFORM" unittest ".github/scripts/set_env/${FEP_PLATFORM}.sh" device_api_unified_ir
```

**Expected:** The declared device-executing primitive and IR cases pass, with correct data/synchronization across ranks and no hangs or cleanup errors. Ascend device suites require cann-shmem and kernel compilation; `device_api_host` alone is insufficient. Capture capability skips and the exact path used. Logical host-ID splits on one server must be identified separately from real multi-server runs.

**Consumer gate:** Compile/link the agreed FlagTree/operator cases against the packaged bitcode and headers, execute them on each declared backend, and compare with an independent reference using the agreed tolerances. The consumer cases, commands and complete primitive matrix are TBD; the two suites above are supporting coverage, not a substitute for that matrix.

### G2 — Distributed PyTorch and artifact validation

Run the Torch workload separately on each backend in its declared matrix; Hygon and Ascend examples:

```bash
bash .github/scripts/ci/run_hardware_workload.sh \
  hygon torch-api .github/scripts/set_env/hygon.sh torch-api
bash .github/scripts/ci/run_hardware_workload.sh \
  ascend torch-api .github/scripts/set_env/ascend.sh torch-api
```

**Expected:** Selected collective/P2P cases execute with correct results and no hangs. Log the PyTorch version actually loaded and repeat for the agreed version targets; a pre-existing image does not establish PyTorch 2.14 compatibility. Count a backend only after its declared build and regression suites pass, documenting exclusions.

Verify the installed wheel in a clean matching environment without the source-tree package on `PYTHONPATH`. For the Ascend artifact, run the existing two-rank smoke test:

```bash
torchrun --standalone --nproc-per-node=2 \
  plugin/torch/tests/distributed_smoke.py --adaptor ascend
```

**Expected:** The installed FlagCX module registers the device backend and passes the script's exact-result distributed assertions. Capture its resolved module path to prove that the installed artifact was loaded. Repeat equivalent declared distributed tests for every packaged backend and validate optional bitcode through the G1 consumer gate. Source-build CI does not replace this installed-artifact check.

### G3 — Fused collectives

On separate CUDA and Hygon machines:

```bash
bash .github/scripts/ci/run_hardware_workload.sh \
  cuda perf-test-experimental .github/scripts/set_env/cuda.sh perf-test-experimental
bash .github/scripts/ci/run_hardware_workload.sh \
  hygon perf-test-experimental .github/scripts/set_env/hygon.sh perf-test-experimental
```

**Expected:** `FlagCXCollTest.AllGatherGemm*` and `FlagCXCollTest.GemmReduceScatter*` pass on all four ranks, including the checks for UniRunner kernel execution, local P2P and stream-value support. Preserve rank-failure propagation and related IPC/group regressions. PPU, MUSA (`mthreads`) and MetaX have corresponding experimental workload handlers for additional qualification.

The existing `test/perf/host_api/test_allgather_gemm.cpp` and `test_gemm_reducescatter.cpp` benchmarks use FP32 and require `-p 1` for correctness checking. G3 additionally requires the agreed Iluvatar recipe, physical multi-node runs and vendor-native workload matrix. Separate warmup/compilation from steady-state timing and publish both baseline and FlagCX measurements. The improvement threshold remains TBD; these regression commands do not establish a speedup.

### G4 — KV transport and model-level PD

On two supported GPU hosts, set `FEP_SERVER_IP` to the server's reachable address. Start the server first:

```bash
# Server host.
python3 test/perf/kv_transfer/kv_transfer_benchmark.py \
  --connector=flagcx --role=server --remote-ip="$FEP_SERVER_IP" \
  --device=gpu --sizes=1048576,16777216,104857600 --iters=20

# Client host.
python3 test/perf/kv_transfer/kv_transfer_benchmark.py \
  --connector=flagcx --role=client --remote-ip="$FEP_SERVER_IP" \
  --device=gpu --sizes=1048576,16777216,104857600 --iters=20
```

**Expected:** Every size reports successful verification, completed transfers and latency/bandwidth results. Repeat the pair with `--connector=mooncake` for the same-direction write comparison. The benchmark allocates via `torch.cuda`; other backends require a compatible or adapted harness.

**Model gate:** For each agreed configuration, run the exact GLM5.2/Qwen3.6 P/D service recipes, explicit transport selection and load generator with fixed dataset/seed, warmup and repeat settings. Require model correctness under the agreed task metrics, recorded FlagCX-path execution, the agreed GLM >=3% end-to-end gain and functional Qwen PD on all five named platforms. These model recipes and metrics are TBD. PTD (`tools/PTD/`) diagnoses transfer bottlenecks; it does not replace model-level acceptance.

### G5.1 — GIN hardware qualification

In the NVIDIA + XPU NetIO SDK build, run dispatch and synthetic-queue checks as supporting tests:

```bash
make -C test/unittest/device_api USE_NVIDIA=1 provider_test
make -C test/unittest/device_api USE_NVIDIA=1 USE_XPUNETIO=1 \
  COMPILE_KERNEL=1 FORCE_DEFAULT_PATH=1 \
  GDA_PROVIDER_HOME="$GDA_PROVIDER_HOME" gda-device-tests
```

**Expected:** Provider assertions, GPU synthetic-queue cases and host-control checks pass. Synthetic mode uses a GPU without NIC traffic and cannot qualify GIN.

For real NIC execution, use a matching GDA-enabled library on both physical hosts, the same checkout/build path and reachable Open MPI hosts `FEP_NODE0` and `FEP_NODE1`. The SDK build requires `GDA_PROVIDER_HOME`; run the following on the launching host, selecting GPU 0 on each machine:

```bash
: "${FEP_NODE0:?Set the first physical Open MPI host}"
: "${FEP_NODE1:?Set the second physical Open MPI host}"
test "$FEP_NODE0" != "$FEP_NODE1" || exit 1
make -C test/unittest/device_api USE_NVIDIA=1 USE_XPUNETIO=1 \
  COMPILE_KERNEL=1 FORCE_DEFAULT_PATH=1 GDA_RANKS_PER_NODE=1 \
  GDA_PROVIDER_HOME="$GDA_PROVIDER_HOME" \
  GDA_NODE0_ENV="--host $FEP_NODE0 -x FLAGCX_HOSTID=node0 -x NCCL_HOSTID=node0 -x CUDA_VISIBLE_DEVICES=0" \
  GDA_NODE1_ENV="--host $FEP_NODE1 -x FLAGCX_HOSTID=node1 -x NCCL_HOSTID=node1 -x CUDA_VISIBLE_DEVICES=0" \
  run-mpi-gda
```

**Expected:** The runner explicitly enables `FLAGCX_GDA_ENABLE=1`; both physical hosts execute real GDA/NIC traffic and report `Overall: PASS`. Verify remote-payload visibility (including K14), signal/completion behavior and no initialization/cleanup errors. Record executed and skipped cases against provider capabilities. The default logical-node placement or an all-skipped run is insufficient. Hardware/SDK qualification and the final supported-operation matrix remain required before release inclusion.

### G5.2 — INC feasibility

Produce a reviewed operation/provider design and executable supplier or project test recipe, including device launch, independent host reference, dtype/tolerance and error behavior. The recipe and environment are TBD. No existing provider-dispatch or GDA command qualifies INC; implementation acceptance is conditional on separately agreed scope and hardware results.

### Release acceptance

Required scope must have matching artifacts, executable recipes and passing results for its declared matrices. Resolve remaining design decisions before advancing to `Implementable`; advance to `Implemented` only after the repository's acceptance criteria are met. Track progress, environments, logs, metrics and release-scope decisions in the tracking issue under the [FEP workflow](../README.md#workflow); retain implementation associations below.

## Related PRs

Checked entries indicate merged code, not hardware or release acceptance. Optional backend/provider links do not enlarge the required vendor matrices.

### G1 — Device API, IR and bitcode

- [x] [FlagCX #608](https://github.com/flagos-ai/FlagCX/pull/608) — Iluvatar Default path.
- [x] [#643](https://github.com/flagos-ai/FlagCX/pull/643), [#667](https://github.com/flagos-ai/FlagCX/pull/667) — Hygon HIP/Default API, IR and bitcode.
- [x] [#676](https://github.com/flagos-ai/FlagCX/pull/676), [#678](https://github.com/flagos-ai/FlagCX/pull/678), [#701](https://github.com/flagos-ai/FlagCX/pull/701) — Kunlunxin bitcode, IR and device-init/signal/counter entry points.
- [x] [#705](https://github.com/flagos-ai/FlagCX/pull/705), [#741](https://github.com/flagos-ai/FlagCX/pull/741), [#748](https://github.com/flagos-ai/FlagCX/pull/748) — Ascend Default, cann-shmem and AIV/AIC bitcode paths.
- [x] [#719](https://github.com/flagos-ai/FlagCX/pull/719), [#736](https://github.com/flagos-ai/FlagCX/pull/736) — PPU Default API/IR and bitcode.
- [x] [#722](https://github.com/flagos-ai/FlagCX/pull/722), [#738](https://github.com/flagos-ai/FlagCX/pull/738) — MUSA Device API and MUSA 5.2 API/IR/kernel/CI integration.
- [x] [#737](https://github.com/flagos-ai/FlagCX/pull/737) — MetaX Default API/IR and bitcode.
- [x] [#712](https://github.com/flagos-ai/FlagCX/pull/712), [#749](https://github.com/flagos-ai/FlagCX/pull/749) — Enflame intra-/inter-node Device API paths.
- [ ] [#707](https://github.com/flagos-ai/FlagCX/pull/707) — Optional DUSHMEM path; open.
- [ ] [#768](https://github.com/flagos-ai/FlagCX/pull/768) — Enflame unified-IR test suites; open.

### G2 — CI and Torch compatibility

- [x] [#669](https://github.com/flagos-ai/FlagCX/pull/669), [#670](https://github.com/flagos-ai/FlagCX/pull/670), [#671](https://github.com/flagos-ai/FlagCX/pull/671), [#672](https://github.com/flagos-ai/FlagCX/pull/672), [#675](https://github.com/flagos-ai/FlagCX/pull/675) — Ascend, Iluvatar, Kunlunxin, Enflame and MUSA CI.
- [x] [#690](https://github.com/flagos-ai/FlagCX/pull/690), [#709](https://github.com/flagos-ai/FlagCX/pull/709) — Torch Python coverage and Ascend Torch tests.
- [x] [#739](https://github.com/flagos-ai/FlagCX/pull/739) — L0–L3 CI levels and explicit platform exclusions.

### G3 — Fused execution and interoperability

- [x] [#697](https://github.com/flagos-ai/FlagCX/pull/697), [#713](https://github.com/flagos-ai/FlagCX/pull/713) — UniRunner fused collectives, CUDA/Hygon kernels and experimental tests.
- [x] [#733](https://github.com/flagos-ai/FlagCX/pull/733), [#738](https://github.com/flagos-ai/FlagCX/pull/738), [#752](https://github.com/flagos-ai/FlagCX/pull/752), [#750](https://github.com/flagos-ai/FlagCX/pull/750) — PPU, MUSA and MetaX UniRunner/experimental CI extensions.
- [ ] [#761](https://github.com/flagos-ai/FlagCX/pull/761) — Open communicator-extension/tensor-lifetime foundation; does not implement HCCL name lookup. Earlier [#695](https://github.com/flagos-ai/FlagCX/pull/695) closed unmerged.

### G4 — PD transport prerequisites

- [x] [#700](https://github.com/flagos-ai/FlagCX/pull/700), [#706](https://github.com/flagos-ai/FlagCX/pull/706) — Ascend IPC/GPU registration and VMM/RMA prerequisites; model integration links remain TBD.

### G5 — Network providers

- [x] [#694](https://github.com/flagos-ai/FlagCX/pull/694) — G5.1 DefaultBackend provider-dispatch foundation.
- [x] [#732](https://github.com/flagos-ai/FlagCX/pull/732) — G5.1 NVIDIA + XPU NetIO GDA integration and tests.
- [ ] G5.2 INC — Implementation association pending scope/design confirmation.

[baseline]: https://github.com/flagos-ai/community/blob/main/release/2.2/release-2.2.yaml
[platforms]: https://github.com/flagos-ai/FlagCX/blob/733bff39668108f745f0d52ced29329e880d24c5/.github/configs/platforms.yml
[setup]: https://github.com/flagos-ai/FlagCX/blob/733bff39668108f745f0d52ced29329e880d24c5/setup.py
[bitcode-rules]: https://github.com/flagos-ai/FlagCX/blob/733bff39668108f745f0d52ced29329e880d24c5/Makefile
