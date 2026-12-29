# FEP-0145: ViT Colocated Training and Attention Integration in Megatron-LM-FL

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** [@zhaoyinglia](https://github.com/zhaoyinglia)

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Support ViT colocated training in [Megatron-LM-FL](https://github.com/flagos-ai/Megatron-LM-FL) and [FlagScale](https://github.com/flagos-ai/FlagScale), including module placement, activation/gradient exchange, applicable CSA/HCA/DSA integration and checkpoint save/resume.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [Megatron-LM-FL `v0.4.0`](https://github.com/flagos-ai/Megatron-LM-FL/tree/v0.4.0) · [FlagScale `v2.2.0`](https://github.com/flagos-ai/FlagScale/tree/v2.2.0)

The Megatron tag includes DSA and CSA attention.

**Known issues** — Colocated-training gradient exchange, checkpoint resume, throughput and peak memory lack release-revision results. [Acceptance #240](https://github.com/flagos-ai/community/issues/240)

**Next release** — Integrate independent vision/language placement in FlagScale. [Scheduler #1292](https://github.com/flagos-ai/FlagScale/pull/1292) [Follow-up #241](https://github.com/flagos-ai/community/issues/241)

## Motivation

Vision and language modules have different compute and batching requirements. Colocated execution needs module-specific parallel groups and correct gradient scaling to improve utilization without changing the training result.

### Goals

- **G1:** Provide the selected ViT/language placement, parallel groups, batching and data-exchange configuration.
- **G2:** Validate the applicable CSA/HCA/DSA forward/backward paths and their integration with colocated execution.
- **G3:** Validate multimodal training and checkpoint save/resume, and compare throughput, memory and scaling with the baseline.

### Non-Goals

New attention algorithms and model/attention combinations outside the selected matrix.

## Proposal

Users select a colocated training recipe with explicit vision/language parallelism and batch sizes. The runtime validates the supported layout and batch relationships. The baseline recipe remains available for numerical and performance comparison.

## Design Details

### G1: Placement and scheduling

Two implementation paths have different scheduling and layout constraints:

- The Megatron `ColocatedBridgeCommunicator` connects modules with matching rank counts and offsets, TP/DP dimensions and one DP size dividing the other. PP and CP, when present, must be one. Inputs must be replicated across source TP ranks; this precondition is not fully checked by the communicator.
- The candidate FlagScale colocated path uses macro/micro-batch scheduling and delayed ViT backward. Its constraints include vision TP=1, CP=1, compatible vision/language PP grids and language EP dividing language DP. The ViT batch factor must satisfy the scheduler's divisibility rules. Its checkpoint path currently requires `torch` format.

Select and qualify the release path before freezing recipes, using its own constraints and tests. Specify activation lifetime, recomputation, gradient normalization and optimizer state ownership for that path.

### G2–G3: Model integration

Map CSA, HCA and DSA to the selected models and layers; do not require an attention algorithm in a model that does not use it. Compare outputs, gradients and optimizer updates with the baseline using identical weights, samples and global batch semantics. Save model, optimizer, RNG and data-progress state, then compare resumed training with an uninterrupted run.

Measure steady-state throughput and peak memory separately from initialization. Scaling comparisons must identify device count and topology.

**TBD:** Release implementation and ViT/model revisions; public recipes; per-model attention applicability; devices/layouts; numerical tolerances; run length and efficiency targets.

## Packaging

**Target vendors:** TBD for the selected model/layout matrix.

**Wheel packaging:** Yes. Build Megatron-LM-FL with `python -m build --wheel`. Distribute matching FlagScale recipes with their source revision; pin TE, communication libraries, operators, compiler and vendor runtime separately.

## Test Plan

### User acceptance

| Test | Goals | Operation | Pass criteria |
|---|---|---|---|
| T1 | G1 | Launch the selected colocated recipe, then invalid layout/batch variants. | Supported placement and exchange execute; invalid configurations fail with a diagnostic. |
| T2 | G2 | Run each applicable attention path in the selected model and compare with its numerical reference. | Outputs, gradients and updates meet the agreed tolerances. |
| T3 | G3 | Run baseline, colocated and interrupted/resumed training on the same workload. | Numerical and resume checks pass; throughput, peak memory and scaling are reported against the agreed baseline. |

On the candidate [FlagScale #1292](https://github.com/flagos-ai/FlagScale/pull/1292) revision, the Qwen3.5-4B example can exercise T1 after supplying checkpoint/data paths and device settings:

```bash
python -m flagscale.run \
  --config-path "$PWD/examples/qwen35/conf" --config-name train \
  train=4b_mimo
```

Expected: the colocated scheduler executes the configured vision and language work. This example is a candidate integration case; the release matrix and T2–T3 comparison commands remain TBD.

### Supporting tests

Run in the Megatron-LM-FL test environment on eight GPUs:

```bash
python -m torch.distributed.run --nproc_per_node=8 -m pytest \
  tests/unit_tests/models/test_mimo_colocated_communicator.py \
  tests/unit_tests/models/test_mimo_colocated_correctness.py \
  tests/unit_tests/models/test_mimo_checkpoint.py -v -s
```

Expected: communicator, gradient-scaling/post-step weight and MIMO checkpoint assertions pass. These component tests do not establish acceptance of a specific ViT model or the separate FlagScale scheduler. Skipped cases do not count as supported configurations.

### Release acceptance

T1–T3 must pass for the selected model/attention/device matrix, including real save/resume and the implementation actually used by each recipe.

## Related PRs

RC coverage is limited to the attention prerequisites. ViT colocated execution remains unverified.

### Megatron-LM-FL

- `release/v0.4.0` · Attention prerequisites for G2: DSA, CSA and packed context parallelism — [#218](https://github.com/flagos-ai/Megatron-LM-FL/pull/218), [#225](https://github.com/flagos-ai/Megatron-LM-FL/pull/225), [#240](https://github.com/flagos-ai/Megatron-LM-FL/pull/240).
