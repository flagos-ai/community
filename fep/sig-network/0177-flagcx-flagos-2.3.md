# FEP-0177: FlagCX Device API, Multi-Backend Validation and PD Disaggregation for FlagOS 2.3

**Status:** `Provisional`

**Created:** 2026-11-16

**Owner:** [@MC952-arch](https://github.com/MC952-arch)

**SIG:** sig-network

**Target Version:** FlagOS 2.3

## Summary

Extend [FlagCX](https://github.com/flagos-ai/FlagCX) for FlagOS 2.3 with multi-backend Device API support, reproducible CI/PyTorch validation, communication-compute fusion and model-level prefill/decode (PD) integration. GIN (GPU-initiated networking) and INC (in-network computing) have separate, conditional qualification scopes.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagCX `v0.15.0`](https://github.com/flagos-ai/FlagCX/tree/v0.15.0)

The tag includes Hygon Device IR packaging and the Ascend Default Device API. The later merge commits for atomic completion, per-communicator Torch streams and the shared P2P engine are outside v0.15.0. [FlagCX#667](https://github.com/flagos-ai/FlagCX/pull/667) [FlagCX#705](https://github.com/flagos-ai/FlagCX/pull/705)

**Open acceptance:** Attach the three-backend Device API and eight-backend regression matrices, fused-collective comparisons and GLM5.2/Qwen3.6 PD results. Record real-NIC GIN qualification and the INC feasibility decision separately.

## Motivation

FlagCX `v0.14.0` (`d1cf5cb9ae375198437a98622573443b363b1c44`), the [FlagOS 2.2 baseline][baseline], includes PPU Host API/Torch integration, Unified IR, Kunlunxin Device API, P2P/KV-transfer facilities and wheel/optional-bitcode packaging. FlagOS 2.3 extends backend coverage and qualifies the device, operator and model paths specified below.

### Goals

| ID | Deliverable and acceptance scope |
|---|---|
| G1 | Validate Device API on at least three domestic backends, prioritizing Ascend, Hygon and T-Head PPU. Declare and test the supported primitives, dtypes, topologies, runtime versions and applicable IR consumers. |
| G2 | Pass declared build/regression suites on at least eight distinct backends, distinguishing Host API, Device API and Torch coverage. Validate the planned PyTorch 2.14 target when available and the latest stable CUDA PyTorch. Candidates: NVIDIA plus Ascend, Hygon, Iluvatar, MetaX, Kunlunxin, MUSA, PPU and Enflame. |
| G3 | Validate AllGather+GEMM and GEMM+ReduceScatter, first on Hygon/Iluvatar with CUDA as a reference. Compare correctness and intra-/inter-node performance against equivalent vendor-native operations; shapes, dtypes and improvement threshold are TBD. |
| G4 | Validate GLM5.2 PD on T-Head/Hygon with >=3% end-to-end improvement over Mooncake TransferEngine, and Qwen3.6 PD on five chip platforms. Qwen candidates: T-Head, Hygon, MetaX, Ascend and MUSA. Model revisions, final deployment matrix and performance metric are TBD. |
| G5.1 | Qualify GIN through NVIDIA + XPU NetIO GDA: supported operations, completion, remote visibility and resource lifecycle on real GPU/NIC hardware. Release inclusion depends on the agreed capability matrix and hardware evidence. |
| G5.2 | Establish INC feasibility: operations, numerical semantics, provider/hardware requirements and an executable test plan. Implementation scope remains to be agreed. |

G1, G3 and G4 have separate platform matrices. Additional backend implementations do not automatically expand their required scope; G5.1/G5.2 are not guaranteed 2.3 implementation deliveries.

### Non-Goals

Universal binary packaging RFC [#698](https://github.com/flagos-ai/FlagCX/pull/698).

## Proposal

Applications and compiler/operator consumers use FlagCX's existing communication interfaces with a declared backend-specific subset. Distributions pair the host library and Torch bindings with matching device bitcode/headers where supported. Serving integrations use the P2P engine for KV transfer and supply model-level PD recipes.

The support matrix must identify the device/runtime, primitive/dtype, execution path and physical topology. Unsupported combinations are explicit exclusions. A compiled backend, registered CI entry or transport microbenchmark does not by itself qualify a device workload or model.

## Design Details

- **G1/G3 — Runtime and compiler boundary.** Extend the backend/traits and unified-IR mechanisms. Qualify Ascend Default and cann-shmem separately, and distinguish Hygon Default/HIP from the optional DUSHMEM path. [FEP-0164](https://github.com/flagos-ai/community/pull/164) owns FlagTree TLE/compiler integration and its fused operators; this FEP owns the FlagCX runtime and communication interfaces. Consumer tests must identify both revisions. G3 retains its vendor-native baseline.
- **G2 — Compatibility.** Qualify version-matched artifacts in pinned environments and rerun affected regressions after SDK/driver changes. Host/device artifacts must come from the same revision.
- **G4 — Model integration.** Keep model revision, precision, serving stack, P/D placement, hardware and workload consistent in comparisons. Define the homogeneous/heterogeneous deployment scope and the metric and measurement protocol for the >=3% target before testing.
- **G5 — Provider boundary.** GIN's initial XPU NetIO GDA implementation targets NVIDIA Default Device API. INC requires a separate computation/provider design. Declare GDA's capability limits and retain Proxy regressions; synthetic queues do not qualify NIC execution.

## Packaging

**Wheel: yes for the host library and Torch extension.** [setup.py][setup] optionally bundles device bitcode and headers for NVIDIA, Iluvatar, Hygon (`du`), MUSA, PPU, MetaX and Enflame. Ascend/Kunlunxin device bitcode uses standalone [build rules][bitcode-rules]. Vendor SDKs and communication libraries remain external dependencies.

Independent examples from clean checkouts with matching SDKs, PyTorch and initialized submodules:

```bash
# NVIDIA wheel with device bitcode; choose an SDK-supported architecture.
FLAGCX_ADAPTOR=nvidia FLAGCX_BITCODE_ARCH=sm_90 \
  python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist

# Ascend AIV/AIC bitcode for LLVM consumers; FEP_SHMEM_HOME is cann-shmem.
make USE_ASCEND=1 USE_SHMEM=1 COMPILE_KERNEL=1 \
  DEVICE_BITCODE_ARCH=Ascend910_9382 SHMEM_HOME="$FEP_SHMEM_HOME" device_bitcode

# NVIDIA Default-path GIN library; GDA_PROVIDER_HOME is the XPU NetIO SDK.
make USE_NVIDIA=1 USE_XPUNETIO=1 COMPILE_KERNEL=1 FORCE_DEFAULT_PATH=1 \
  GDA_PROVIDER_HOME="$GDA_PROVIDER_HOME"
```

The optional wheel payload is `libflagcx_device.bc` plus headers; Ascend produces `libflagcx_device.bc` and `libflagcx_device-cube.bc`. Device artifacts require downstream link/execution validation.

## Test Plan

Run from the FlagCX root in the matching Linux hardware environment. Use the [platform configurations][platforms] for available suites and exclusions. Record revisions, artifact/image versions, commands, executed/skipped cases, physical rank placement and results in the tracking issue. Consumer/model recipes not covered by the commands below remain TBD.

### G1 — Device API and IR

Run separately with `FEP_PLATFORM=hygon`, `ascend` and `ppu` on corresponding hardware:

```bash
bash .github/scripts/ci/run_hardware_workload.sh \
  "$FEP_PLATFORM" unittest ".github/scripts/set_env/${FEP_PLATFORM}.sh" device_api
bash .github/scripts/ci/run_hardware_workload.sh \
  "$FEP_PLATFORM" unittest ".github/scripts/set_env/${FEP_PLATFORM}.sh" device_api_unified_ir
```

**Pass:** Declared device-executing cases produce correct data/synchronization without hangs or cleanup errors. Ascend's device suites require cann-shmem. Distinguish real multi-host runs from logical host-ID splits. **TBD:** complete primitive matrix and packaged-bitcode consumer commands with independent reference results.

### G2 — Torch and installed artifacts

Example on Ascend; repeat each counted backend's declared suites and agreed PyTorch versions:

```bash
bash .github/scripts/ci/run_hardware_workload.sh \
  ascend torch-api .github/scripts/set_env/ascend.sh torch-api

# Separately, against the installed Ascend wheel without source-tree imports.
torchrun --standalone --nproc-per-node=2 \
  plugin/torch/tests/distributed_smoke.py --adaptor ascend
```

**Pass:** Distributed assertions succeed without hangs. Record the loaded PyTorch version and resolved FlagCX package/library paths; source-build CI does not validate the installed wheel. **TBD:** final backend/suite/version matrix and artifact availability.

### G3 — Fused collectives

Run separately with `FEP_PLATFORM=cuda` and `hygon`:

```bash
bash .github/scripts/ci/run_hardware_workload.sh \
  "$FEP_PLATFORM" perf-test-experimental \
  ".github/scripts/set_env/${FEP_PLATFORM}.sh" perf-test-experimental
```

**Pass:** The selected four-rank FP32 AG+GEMM/GEMM+RS cases and rank-failure regressions pass, retaining the runner's kernel-path checks. Static UniRunner reductions on Hygon/PPU/MUSA/MetaX reject FP16/BF16; these results do not establish those precisions. **TBD:** Iluvatar recipe, physical multi-node cases, agreed workload/tolerances and vendor-native speedup threshold. Measure steady-state performance separately from compilation/warmup.

### G4 — KV transport and PD models

Set `FEP_SERVER_IP` to the reachable server address; start the server before the client on a second host:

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

**Transport pass:** The receiving server verifies payloads for every size; transfers finish and report timings. Repeat with `--connector=mooncake` for the same-direction write comparison. This harness allocates via `torch.cuda`; other backends require a compatible/adapted harness.

**Model acceptance:** Execute the agreed GLM/Qwen serving and load-generator recipes, verify model correctness and FlagCX-path selection, and meet G4's platform/performance requirements. Model revisions, launch commands, workload and metric are **TBD**; the transfer test cannot replace model acceptance.

### G5.1 — GIN

Use a matching GDA-enabled library and identical build paths on two physical Open MPI hosts. Set `FEP_NODE0`, `FEP_NODE1` and `GDA_PROVIDER_HOME`; select GPU 0 on each host:

```bash
make -C test/unittest/device_api USE_NVIDIA=1 USE_XPUNETIO=1 \
  COMPILE_KERNEL=1 FORCE_DEFAULT_PATH=1 GDA_RANKS_PER_NODE=1 \
  GDA_PROVIDER_HOME="$GDA_PROVIDER_HOME" \
  GDA_NODE0_ENV="--host $FEP_NODE0 -x FLAGCX_HOSTID=node0 -x NCCL_HOSTID=node0 -x CUDA_VISIBLE_DEVICES=0" \
  GDA_NODE1_ENV="--host $FEP_NODE1 -x FLAGCX_HOSTID=node1 -x NCCL_HOSTID=node1 -x CUDA_VISIBLE_DEVICES=0" \
  run-mpi-gda
```

**Pass:** Both hosts execute real NIC traffic with the runner's `FLAGCX_GDA_ENABLE=1` selection and report `Overall: PASS`, including K14 remote-payload visibility. Record capability skips and lifecycle results. Host-only `provider_test` and synthetic `gda-device-tests` are supporting checks. **TBD:** qualified GPU/NIC/SDK matrix and any additional failure/lifecycle cases required for the agreed scope.

### G5.2 — INC

**TBD:** Operation/provider design, hardware, device-launch command, independent host reference and numerical tolerance. Feasibility completion requires a reviewed design and executable validation plan; implementation acceptance requires separately agreed scope and hardware results.

### Acceptance and tracking

Before `Implementable`, resolve the test-plan gaps above. Before `Implemented`, require matching artifacts and passing results for the agreed scope. Record progress and acceptance results in [#181](https://github.com/flagos-ai/community/issues/181).

## Related PRs

### FlagCX

- `release/v0.15.0` · Device API, backend dispatch and bitcode: Hygon, Iluvatar and Kunlunxin — [#608](https://github.com/flagos-ai/FlagCX/pull/608), [#643](https://github.com/flagos-ai/FlagCX/pull/643), [#667](https://github.com/flagos-ai/FlagCX/pull/667), [#668](https://github.com/flagos-ai/FlagCX/pull/668), [#676](https://github.com/flagos-ai/FlagCX/pull/676), [#678](https://github.com/flagos-ai/FlagCX/pull/678), [#681](https://github.com/flagos-ai/FlagCX/pull/681), [#701](https://github.com/flagos-ai/FlagCX/pull/701), [#714](https://github.com/flagos-ai/FlagCX/pull/714).
- `release/v0.15.0` · Ascend Device API, cann-shmem and unified IR — [#705](https://github.com/flagos-ai/FlagCX/pull/705), [#741](https://github.com/flagos-ai/FlagCX/pull/741), [#748](https://github.com/flagos-ai/FlagCX/pull/748), [#754](https://github.com/flagos-ai/FlagCX/pull/754), [#766](https://github.com/flagos-ai/FlagCX/pull/766), [#772](https://github.com/flagos-ai/FlagCX/pull/772) ([RC commit](https://github.com/flagos-ai/FlagCX/commit/2964e5da8c06b10beb5048b174545d9850a49463)).
- `release/v0.15.0` · PPU, MUSA and MetaX Device API and bitcode — [#719](https://github.com/flagos-ai/FlagCX/pull/719), [#722](https://github.com/flagos-ai/FlagCX/pull/722), [#736](https://github.com/flagos-ai/FlagCX/pull/736), [#737](https://github.com/flagos-ai/FlagCX/pull/737), [#756](https://github.com/flagos-ai/FlagCX/pull/756).
- `release/v0.15.0` · Enflame intra/inter-node API and IR — [#712](https://github.com/flagos-ai/FlagCX/pull/712), [#749](https://github.com/flagos-ai/FlagCX/pull/749), [#768](https://github.com/flagos-ai/FlagCX/pull/768).
- `release/v0.15.0` · Device API lifecycle, synchronization, tests and IR caching — [#726](https://github.com/flagos-ai/FlagCX/pull/726), [#735](https://github.com/flagos-ai/FlagCX/pull/735), [#753](https://github.com/flagos-ai/FlagCX/pull/753), [#767](https://github.com/flagos-ai/FlagCX/pull/767) ([RC commit](https://github.com/flagos-ai/FlagCX/commit/fdb97c5a0d403550f41fc6be34f7e81bff8aabe9)).
- `release/v0.15.0` · Optional Hygon DUSHMEM backend — [#707](https://github.com/flagos-ai/FlagCX/pull/707) ([RC commit](https://github.com/flagos-ai/FlagCX/commit/14b1da6d0d4765650a925876f1b1f3b6f7e7be89)).
- `release/v0.15.0` · Platform CI, runtime images and Torch coverage — [#665](https://github.com/flagos-ai/FlagCX/pull/665), [#669](https://github.com/flagos-ai/FlagCX/pull/669), [#670](https://github.com/flagos-ai/FlagCX/pull/670), [#671](https://github.com/flagos-ai/FlagCX/pull/671), [#672](https://github.com/flagos-ai/FlagCX/pull/672), [#675](https://github.com/flagos-ai/FlagCX/pull/675), [#690](https://github.com/flagos-ai/FlagCX/pull/690), [#709](https://github.com/flagos-ai/FlagCX/pull/709), [#731](https://github.com/flagos-ai/FlagCX/pull/731), [#739](https://github.com/flagos-ai/FlagCX/pull/739), [#747](https://github.com/flagos-ai/FlagCX/pull/747), [#755](https://github.com/flagos-ai/FlagCX/pull/755), [#757](https://github.com/flagos-ai/FlagCX/pull/757), [#758](https://github.com/flagos-ai/FlagCX/pull/758), [#759](https://github.com/flagos-ai/FlagCX/pull/759), [#762](https://github.com/flagos-ai/FlagCX/pull/762).
- `release/v0.15.0` · UniRunner fused kernels and experimental CI — [#697](https://github.com/flagos-ai/FlagCX/pull/697), [#713](https://github.com/flagos-ai/FlagCX/pull/713), [#733](https://github.com/flagos-ai/FlagCX/pull/733), [#738](https://github.com/flagos-ai/FlagCX/pull/738), [#750](https://github.com/flagos-ai/FlagCX/pull/750), [#752](https://github.com/flagos-ai/FlagCX/pull/752).
- `release/v0.15.0` · Ascend IPC, memory registration and symmetric-memory prerequisites for PD transport — [#700](https://github.com/flagos-ai/FlagCX/pull/700), [#706](https://github.com/flagos-ai/FlagCX/pull/706).
- `release/v0.15.0` · Network provider dispatch and NVIDIA GDA through XPU NetIO — [#694](https://github.com/flagos-ai/FlagCX/pull/694), [#732](https://github.com/flagos-ai/FlagCX/pull/732), [#776](https://github.com/flagos-ai/FlagCX/pull/776) ([RC commit](https://github.com/flagos-ai/FlagCX/commit/f8e3a3422f3fcb16ed5b6d3fe5b22cc5e8ac33d0)).

[baseline]: https://github.com/flagos-ai/community/blob/main/release/2.2/release-2.2.yaml
[platforms]: https://github.com/flagos-ai/FlagCX/blob/733bff39668108f745f0d52ced29329e880d24c5/.github/configs/platforms.yml
[setup]: https://github.com/flagos-ai/FlagCX/blob/733bff39668108f745f0d52ced29329e880d24c5/setup.py
[bitcode-rules]: https://github.com/flagos-ai/FlagCX/blob/733bff39668108f745f0d52ced29329e880d24c5/Makefile
