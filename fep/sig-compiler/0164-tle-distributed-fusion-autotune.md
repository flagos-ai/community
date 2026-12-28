# FEP-0164: TLE Distributed Primitives and Autotuned Communication-Compute Fusion

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** @Galaxy1458

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

Extend [FlagTree](https://github.com/flagos-ai/FlagTree) TLE distributed primitives through [FlagCX](https://github.com/flagos-ai/FlagCX) to at least four domestic backends: Iluvatar, Hygon, Kunlunxin and DAMO ACADEMY. Deliver at least two communication-compute fused operators per backend from priority models such as GLM, targeting >20% performance improvement over equivalent PyTorch implementations. Support coordinated autotuning for eager and graph workflows.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagTree `0.8.0+triton3.6`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.6) · [FlagCX `v0.15.0`](https://github.com/flagos-ai/FlagCX/tree/v0.15.0)

The Triton 3.6 tag contains Hygon TLE communication primitives and function-level distributed autotuning. The FlagCX tag includes the Hygon device bitcode build. [FlagTree#1441](https://github.com/flagos-ai/FlagTree/pull/1441) [FlagTree#1446](https://github.com/flagos-ai/FlagTree/pull/1446) [FlagCX#667](https://github.com/flagos-ai/FlagCX/pull/667)

**Open acceptance:** Verify multi-rank correctness and two fused operators per target on Iluvatar, Hygon, Kunlunxin and DAMO ACADEMY. Report the PyTorch comparison against the >20% goal and verify eager tuning, cache reuse and graph replay across ranks.

## Goals

| Goal | Deliverable |
|---|---|
| G1 — Backends | Device communication and synchronization through TLE/FlagCX on Iluvatar, Hygon, Kunlunxin and DAMO ACADEMY. |
| G2 — Fused operators | Deliver at least two communication-compute fused operators per backend from priority-model workloads, targeting >20% performance improvement over PyTorch. |
| G3 — Autotuning | Coordinate candidate evaluation, selection and cache reuse across ranks in eager and graph workflows, with correct outputs and consistent configuration selection. |

## Design Details

**G1:** FlagTree lowers TLE communication and synchronization operations and links the backend's FlagCX device library. [FEP-0177](https://github.com/flagos-ai/community/blob/main/fep/sig-network/0177-flagcx-flagos-2.3.md) covers FlagCX Device API and runtime delivery; this FEP covers the compiler integration and consuming operators. The DAMO ACADEMY TLE/FlagCX device integration remains TBD.

**G2:** Select the operator/workload matrix per backend before acceptance, including model origin, shapes, dtypes and performance aggregation. Shape variants do not increase the operator count.

**G3:** Use `flagtree.tune.autotune` with an initialized `autotune_pg`. All participating ranks evaluate their common candidates in the same order; selection uses maximum rank latency, and group rank 0 coordinates cache lookup and broadcasts the selected configuration. Callers define the workload key, restore mutable inputs between evaluations and change `cache_version` when topology changes. A graph workflow must tune before capture and replay the selected configuration with correct communication state; graph integration and executable multi-rank acceptance cases remain TBD.

## Packaging

Ship the TLE changes and `flagtree.tune.autotune` in the FlagTree wheel, targeting the four backends in G1. Follow [FlagTree's build prerequisites](https://github.com/flagos-ai/FlagTree#readme) and use the selected backend's SDK environment and `FLAGTREE_BACKEND` setting. Leave `FLAGTREE_BACKEND` unset for NVIDIA/AMD builds.

```bash
USE_FLAGCX=ON python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist
```

Publish the matching source, distributed-operator tutorials and autotuning documentation. Pin the FlagCX host/device libraries and vendor runtime dependencies per backend. The shared NVIDIA/Iluvatar/HCU build path prefers a preinstalled FlagCX wheel; `DIST_DEV=1` enables source preparation/build when needed. Runtime discovery supports that wheel or an explicit `FLAGCX_MODULE_PATH` bundle containing the matching host library, device bitcode and headers. Kunlunxin and DAMO ACADEMY packaging must be validated with their own backend integration.

## Test Plan

Use the same pinned image and source revisions for implementation and acceptance on each backend. Record device model, card count, interconnect, SDK/driver, Python/PyTorch/FlagTree, FlagCX and vendor communication-library versions. Each case records its model origin, shape, input/output and accumulation dtypes, reference revision, agreed accuracy tolerance and execution mode.

Run commands from the matching FlagTree checkout. Before device tests, verify that generated FlagCX calls link against the selected bitcode and vendor device libraries.

### G1: distributed primitives

Front-end mesh/sharding regression; all assertions must pass. This checks no device kernels or cross-rank communication:

```bash
python3 -m pytest -q python/test/tle/unit/test_tle_distributed.py
```

On Iluvatar or Hygon, select two visible devices and run the peer-memory test (also available on NVIDIA as a reference backend):

```bash
torchrun --standalone --nproc-per-node=2 \
  python/test/tle/unit/test_tle_distributed_d2d.py
```

Iluvatar device-barrier test:

```bash
torchrun --standalone --nproc-per-node=2 \
  third_party/iluvatar/python/test/unit/tle/test_tle_distributed_barrier_multi_gpu.py
```

For Hygon, also run the rank-query, barrier and signal tests used by `.github/workflows/hcu3.6-dist-test.yml`, with HIP PyTorch and matching FlagCX host/device libraries:

```bash
for test in test_tle_get_local_pe test_tle_d2d_barrier test_tle_signal test_tle_signal_wait; do
  torchrun --standalone --nproc-per-node=2 "python/test/tle/unit/${test}.py" || exit 1
done
```

**Expected:** Each rank reads the expected peer data; rank-query, barrier and signal assertions pass. Iluvatar arrive/wait and ordering checks pass across repeated executions. The D2D example only prints a mismatch: require a `PASSED` result from every rank and no `FAILED` result; exit code zero alone is insufficient. Retain per-rank logs and exit codes.

For Kunlunxin, use #1436 with matching XPU SDK/XCCL/FlagCX dependencies and run the two-device signal tests:

```bash
# Requires FlagTree PR #1436 (not yet merged).
NPROC_PER_NODE=2 NNODES=1 NODE_RANK=0 \
  bash third_party/xpu/test/test_tle_signal.sh
NPROC_PER_NODE=2 NNODES=1 NODE_RANK=0 \
  bash third_party/xpu/test/test_tle_signal_wait.sh
```

**Expected:** Signal/wait smoke assertions pass on both devices. These single-node signal-wait cases use zero targets and do not prove waiting for another rank. Add nonzero cross-rank waits and repeated barrier-ordering checks for Hygon and Kunlunxin. For Kunlunxin P800, verify remote-write visibility through receiver-side reads. DAMO ACADEMY's remote-access and synchronization commands remain TBD.

### G2: fused-operator correctness and performance

Use equivalent PyTorch operations as the 2.3 performance baseline. Candidate examples:

| Fused operator | Required PyTorch reference | Source / scope |
|---|---|---|
| All-gather + GEMM | `all_gather_into_tensor` + matrix multiplication. | Tutorial `10-inter-node-allgather-gemm.py`; HCU and NVIDIA SM90+ paths. |
| Reduce-scatter + residual add + RMSNorm + all-gather | `all_reduce` + residual add + RMSNorm, including the same local residual update. | #1599; single-node backend adaptation required. |
| Q/KV RMSNorm + all-gather | `all_gather_into_tensor` + Q/KV RMSNorm. | #1599; single-node backend adaptation required. |

For the AllGather + GEMM example, run on two visible HCU devices (or NVIDIA SM90+ devices):

```bash
NNODES=1 NODE_RANK=0 NPROC_PER_NODE=2 \
  bash python/tutorials/tle/10-inter-node-allgather-gemm.sh --dtype bf16
```

**Expected:** Both serial and overlapped TLE paths pass changing-input checks against PyTorch; the run reports maximum-rank latency and `speedup_vs_torch`. Compare the overlapped path with PyTorch for G2. Multi-node runs require the script's per-node launch configuration and matching network settings.

For #1599, first enable the backend's TLE/FlagCX path and correct its performance references as specified below. Set `FEP_NPROC` to at least two and `FEP_RESULTS` to an existing directory:

```bash
# Requires FlagTree PR #1599 (not yet merged).
PEER=tle NPROC_PER_NODE="$FEP_NPROC" DTYPE=bf16 \
  OUT_JSON="$FEP_RESULTS/fused-operators.json" \
  bash python/tutorials/tle/10-intra-node-rs-norm-ag.sh
```

**Expected:** The run reports `peer=tle`; output and residual checks pass on all ranks, including uneven row counts and repeated calls with changing shapes. Signal waits complete without timeouts. An IPC run does not establish TLE/FlagCX coverage. #1599 currently disables the HCU and XPU TLE paths; the command is conditional on completing those adaptations.

Validate both timed implementations against the same independent reference, including residual updates. #1599's current all-reduce baseline omits the residual update and repeatedly mutates its input; its timings are insufficient for acceptance until corrected. Reset mutable inputs and residuals between iterations and account for reset costs consistently. Match hardware, shapes, dtypes and execution modes. Measure complete-operation latency, including communication, using the slowest rank; exclude compilation and tuning from steady-state timing.

Report speedup as `PyTorch latency / TLE latency` and improvement as `(speedup - 1) × 100%`. Retain per-shape correctness and timing samples and provide commands/results for every agreed backend/operator pair. The operator matrix and aggregation remain TBD; these examples do not by themselves meet the per-backend count or >20% target.

### G3: distributed autotuning

Run [#1446](https://github.com/flagos-ai/FlagTree/pull/1446)'s local autotuner regressions, which use mocked device interfaces by default:

```bash
python3 -m unittest discover -s python/test/unit -p test_function_autotune.py
```

**Expected:** Candidate selection, pruning, cache reuse and argument checks pass. These local tests do not validate distributed or graph execution.

Add executable multi-rank eager/graph cases using G2 operators and `autotune_pg` for all participating ranks. Launch with `torchrun` to supply `LOCAL_WORLD_SIZE`. Restore inputs and residuals and verify each candidate's correctness before timing:

| Case | Expected result |
|---|---|
| Eager, empty tuning cache | All ranks evaluate the common candidates in the same order, select the same configuration and produce correct outputs. |
| Graph workflow, empty tuning cache | The graph workflow triggers tuning before capture. The selected configuration replays correctly with new inputs; communication signals and buffer state remain correct across repeated replays. |
| Cached execution | All ranks reuse the same selected configuration; repeated calls and a restarted run remain correct. A changed topology with an updated `cache_version` triggers retuning. |
| Inconsistent rank settings or no common candidate | All ranks report the error without hanging. |

Compare tuned execution with `autotune=False` on identical workloads, using the maximum latency across ranks. Record the selected configuration, tuning time, per-rank latency and cache state. Executable commands for these multi-rank cases remain TBD.

**Release acceptance:** Deliver usable packages and pass G1 on all four backends; meet G2's per-backend operator/performance target; pass G3 eager/graph cases for the agreed operator/backend matrix. Resolve the stated TBDs and retain hardware evidence in the tracking issue before advancing to `Implemented`. Required device cases must execute and pass.

## Related PRs

### FlagTree

- `release/v0.8.0-triton3.6` · Kunlunxin and Hygon distributed backends, FlagCX integration and HCU CI — [#1436](https://github.com/flagos-ai/FlagTree/pull/1436) ([RC commit](https://github.com/flagos-ai/FlagTree/commit/d3de18dd9a20dda3841e13cd1796f3d33d893a5f)), [#1441](https://github.com/flagos-ai/FlagTree/pull/1441), [#1580](https://github.com/flagos-ai/FlagTree/pull/1580), [#1788](https://github.com/flagos-ai/FlagTree/pull/1788).
- `release/v0.8.0-triton3.6` · Function-level local and distributed autotuning — [#1446](https://github.com/flagos-ai/FlagTree/pull/1446).
- `release/v0.8.0-triton3.6` · Iluvatar distributed test disabled in CI — [#1855](https://github.com/flagos-ai/FlagTree/pull/1855).

### FlagCX

- `release/v0.15.0` · Device IR prerequisites for Hygon and Kunlunxin — [#667](https://github.com/flagos-ai/FlagCX/pull/667), [#678](https://github.com/flagos-ai/FlagCX/pull/678).

- Prior FEP: [FEP-0096](https://github.com/flagos-ai/community/blob/main/fep/sig-compiler/0096-flagtree-tle-megakernel-and-distributed.md).
