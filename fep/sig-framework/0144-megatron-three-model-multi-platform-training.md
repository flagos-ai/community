# FEP-0144: Three-model Multi-platform Training in Megatron-LM-FL

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** [@zhaoyinglia](https://github.com/zhaoyinglia), [@Caozhou1995](https://github.com/Caozhou1995), [@lxd-cumt](https://github.com/lxd-cumt)

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Qualify Qwen3.5-27B, Qwen3.5-35B-A3B and DeepSeek-V4-Flash-Base training on three vendor platforms using [Megatron-LM-FL](https://github.com/flagos-ai/Megatron-LM-FL) and [FlagScale](https://github.com/flagos-ai/FlagScale). Deliver reproducible recipes, numerical acceptance and a performance matrix.

## Motivation

Full-model training across platforms requires fixed model/data inputs, compatible kernels and communication, and reproducible training and recovery behavior.

### Goals

- **G1:** Complete all nine combinations of the three named models and three selected vendor platforms, with fixed checkpoints, precision and parallelism.
- **G2:** Validate forward/backward computation, optimizer updates, finite loss, numerical agreement and checkpoint save/resume.
- **G3:** Publish comparable throughput, step-time and peak-memory results and meet the agreed performance baseline.
- **G4:** Provide matching FlagScale configurations and verify their invocation for every accepted combination.

### Non-Goals

An additional upstream version upgrade, unlisted low-precision training and additional model families.

## Proposal

Users choose a model/platform recipe and run it through FlagScale. Each recipe identifies the Megatron, TE, operator and communication versions it uses. The resulting logs and checkpoints identify the model, data, precision and topology.

## Design Details

### G1–G2: Training and recovery

Adapt model configuration and checkpoint conversion to the selected Megatron/TE interfaces. Validate model-specific attention, MoE and residual paths under each recipe's precision and parallelism.

Fix checkpoint and tokenizer revisions, data order, sequence length, global/micro batch, training steps and TP/PP/DP/CP/EP settings. Compare outputs, gradients, optimizer updates and loss with the selected reference. Resume from saved model, optimizer, RNG and data-progress state and compare with uninterrupted training.

### G3–G4: Performance and entry points

Use matching workload and batch semantics for performance comparisons. Record initialization separately from steady-state throughput, step time and peak memory. Identify hardware, topology and all changed dependencies.

Register explicit model/platform test cases in FlagScale; verify the selected case list and completed runs. Reduced-layer DeepSeek-V4 tests and Qwen3.6 recipes do not substitute for the named full-model targets. TE plugin migration is a dependency for recipes that select that architecture.

**TBD:** Three vendors and device models; checkpoint/data revisions; full DeepSeek-V4-Flash-Base recipe; topology and run length; numerical tolerances; performance comparator/thresholds; complete FlagScale case registration.

## Packaging

**Target vendors:** Three vendor/device combinations, TBD.

**Wheel packaging:** Yes. Build Megatron-LM-FL with `python -m build --wheel`; the repository's `.github/workflows/_build_test_publish_wheel.yml` provides the wheel workflow. Distribute release recipes with a pinned FlagScale revision and a manifest of TE, communication, operator, compiler and vendor-runtime dependencies.

## Test Plan

### T1 — G1, G4: Launch the intended model

From FlagScale, supply the recipe's checkpoint/data paths and device settings, then select the model explicitly:

```bash
python -m flagscale.run \
  --config-path "$PWD/examples/qwen35/conf" --config-name train \
  train=27b

python -m flagscale.run \
  --config-path "$PWD/examples/qwen35/conf" --config-name train \
  train=35b_a3b
```

Expected: the configured 27B or 35B-A3B model trains with the recorded precision and topology. The default `train.yaml` selects 4B and is not a substitute. The full DeepSeek-V4-Flash-Base launch recipe remains TBD.

### T2–T3 — G2, G3: Correctness, recovery and performance

For each of the nine combinations, use its T1 recipe to run the numerical reference, candidate and interrupted/resumed workloads. Verify the saved optimizer/RNG/data state, compare outputs, gradients, updates and loss, then measure steady-state throughput, step time and peak memory. Exact comparison commands and limits remain TBD with the acceptance cases.

Expected: all numerical and recovery checks pass, with a performance report against the agreed comparator for each combination.

### T4 — G4: Registered FlagScale cases

After registering the release cases, set these variables to their actual platform, device, model key and comma-separated case names:

```bash
bash tests/test_utils/runners/run_tests.sh \
  --platform "$FEP_PLATFORM" --device "$FEP_DEVICE" \
  --type functional --task train --model "$FEP_MODEL_KEY" \
  --list "$FEP_CASES"
```

Expected: the report contains every requested case and its completed result. An empty selection, skipped case or successful launcher without completed training is incomplete.

### Release acceptance

All nine combinations must pass T1–T4 using the release artifacts. Each record must include the executed configuration, numerical/recovery results and performance measurements.

## Related PRs

| Goals | PR | Scope and state | Acceptance |
|---|---|---|---|
| G1, G4 | [FlagScale #1196](https://github.com/flagos-ai/FlagScale/pull/1196) | Merged Qwen3.5 model, conversion tools and 27B/35B-A3B recipes. | T1–T4 pending across three platforms. |
| G1, G4 | [FlagScale #1195](https://github.com/flagos-ai/FlagScale/pull/1195) | Merged DeepSeek-V4 training entry and reduced-size functional case. | Full Flash-Base recipe and acceptance pending. |
| G1, G2 | [Megatron-LM-FL #202](https://github.com/flagos-ai/Megatron-LM-FL/pull/202), [#218](https://github.com/flagos-ai/Megatron-LM-FL/pull/218), [#225](https://github.com/flagos-ai/Megatron-LM-FL/pull/225), [#240](https://github.com/flagos-ai/Megatron-LM-FL/pull/240) | Merged numerical and attention prerequisites, including mHC, DSA, CSA and packed CP. | Model/platform acceptance pending. |
| G3, G4 | [FlagScale #1340](https://github.com/flagos-ai/FlagScale/pull/1340) | Open Enflame throughput configurations; includes Qwen3.5-27B, reduced-layer DeepSeek-V4 and Qwen3.6. | Partial benchmark infrastructure; does not cover the nine target combinations. |
