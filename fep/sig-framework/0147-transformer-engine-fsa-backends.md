# FEP-0147: Triton and CUDA FSA Backends for TransformerEngine

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** [@zhaoyinglia](https://github.com/zhaoyinglia)

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Provide Triton and CUDA Flash Sparse Attention (FSA) backends for [TransformerEngine-FL](https://github.com/flagos-ai/TransformerEngine-FL), with explicit backend selection, forward/backward correctness tests and training benchmarks.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [TransformerEngine-FL `v0.4.0`](https://github.com/flagos-ai/TransformerEngine-FL/tree/v0.4.0)

No tagged implementation of both FSA kernels and their TE dispatch selector was identified. The Megatron context-parallel prototype closed without merge. [Megatron-LM-FL#88](https://github.com/flagos-ai/Megatron-LM-FL/pull/88)

**Next release follow-up** — Identify or implement the Triton and CUDA FSA kernels and their TE dispatch selector. Compare outputs and gradients with the independent reference and measure kernel latency and training throughput. [Tracking #202](https://github.com/flagos-ai/community/issues/202)

## Motivation

Sparse attention needs a defined numerical contract and capability checks before training can safely select an optimized kernel. Kernel speed alone does not establish correct gradients or an end-to-end training benefit.

### Goals

- **G1:** Define FSA semantics, supported sparsity configurations, layouts and dtypes, and provide Triton and CUDA implementations.
- **G2:** Integrate capability-checked TE dispatch and validate outputs and gradients against an independent reference.
- **G3:** Measure kernel latency and training throughput, step time and peak memory for the selected workloads.

### Non-Goals

Additional sparse-attention algorithms, automatic support for every Triton-capable device and acceptance of the separate TE plugin migration.

## Proposal

Users select FSA and a backend in a supported training recipe. Dispatch checks the device, dtype, layout and sparsity configuration. Unsupported combinations produce a diagnostic or use an explicitly configured fallback. The run records the implementation that executed.

## Design Details

### G1: Kernel contract

Specify the sparsity rule, masking, padding, accumulation precision and backward semantics before implementing the two backends. The selected kernel source and mathematical reference must be versioned. CUDA architecture and toolchain requirements depend on that selection.

### G2: TE integration

Use one capability contract for both backends and keep dispatch separate from kernel implementation. Test the same Q/K/V tensors and sparsity settings against the independent reference, including output and dQ/dK/dV. A comparison between two parallel layouts using the same kernel only validates the layout transformation.

Integrate through the TE architecture selected for the release. Preserve the existing non-FSA path and make fallback observable. The TE plugin migration has its own acceptance scope.

### G3: Training measurement

Compare FSA and the selected baseline with matching model weights, data, batch, precision and topology. Validate numerical behavior before measuring performance; separate first-use compilation from steady-state execution.

**TBD:** Kernel repository/revision and algorithmic reference; TE API and backend selector; shape/dtype/sparsity/device matrix; numerical limits; training recipes and benchmark targets; package boundaries.

## Packaging

**Target vendors:** NVIDIA for CUDA, with architecture TBD; selected Triton devices TBD.

**Wheel packaging:** Planned for TE integration and its kernel dependencies. Build commands, native build flags and artifact names remain TBD until the implementation and package layout are selected. Pin TE, PyTorch, Triton/FlagTree, kernel sources and the required SDK/ABI in the build manifest.

## Test Plan

### User acceptance

| Test | Goals | Operation | Pass criteria |
|---|---|---|---|
| T1 | G1, G2 | Run each backend over the declared Q/K/V and sparsity matrix; exact test entry point TBD. | Outputs and dQ/dK/dV match the independent reference within the agreed limits. |
| T2 | G2 | Select each backend through TE, then exercise unsupported device/dtype/layout combinations; command TBD with the selector API. | The selected kernel executes; unsupported cases follow the documented error/fallback policy. |
| T3 | G3 | Run paired kernel and training benchmarks; commands TBD with the selected recipes. | Numerical checks pass; results include compilation cost, steady-state latency, throughput and peak memory. |

### Supporting test

The historical [Megatron-LM-FL #88 revision](https://github.com/flagos-ai/Megatron-LM-FL/tree/62fa99ca17f08c6a6491083dbb7f93e39b554db6) contains this forward CP comparison. It requires that revision's dependencies and two GPUs:

```bash
python -m torch.distributed.run --nproc_per_node=2 -m pytest \
  'tests/unit_tests/extensions/test_fsa_headwise_cp.py::TestFSAHeadwiseCP::test_cp_vs_no_cp_numerical_equivalence[1-2-16-8-128-2-64]' -v -s
```

Expected: the CP and non-CP outputs satisfy the test's assertions. This test does not cover TE dispatch or independent output/gradient acceptance.

### Release acceptance

T1–T3 must pass for the agreed matrix using installable release artifacts. Missing test entry points, unselected kernel sources and skipped hardware cases remain incomplete.

## Related PRs

No merged FSA kernel or selector PR identified for TransformerEngine-FL `v0.4.0`.
