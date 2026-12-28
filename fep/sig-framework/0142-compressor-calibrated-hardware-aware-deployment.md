# FEP-0142: Calibrated Quantization and Hardware-aware Deployment

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** [@rdzhu225](https://github.com/rdzhu225)

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Qualify GPTQ, AWQ and native AutoRound in [FlagOS-Compressor](https://github.com/flagos-ai/FlagOS-Compressor), including module-level mixed precision and hardware-compatible exports. Validate Qwen3.5/Qwen3.6 model quality, weight size and inference on NVIDIA and selected domestic platforms.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagOS-Compressor `v0.2.0`](https://github.com/flagos-ai/FlagOS-Compressor/tree/v0.2.0)

The tag implements GPTQ, AWQ, AutoRound and mixed INT4/INT8 policies. Artifact validation checks the export structure. [Validation scope](https://github.com/flagos-ai/FlagOS-Compressor/blob/628a782563ba85c74f86abb257f18931774a2f69/docs/source/explanation/validation-boundaries.md)

**Next release follow-up** — Verify which kernel executes on the NPU. For the selected Qwen checkpoints, compare INT8 and INT4 weight sizes and quality scores with the corresponding BF16 baselines. [Tracking #198](https://github.com/flagos-ai/community/issues/198)

## Motivation

Attention and MoE modules have different quantization sensitivity and runtime requirements. Calibration must cover the selected modules, preserve sensitive weights where required, and produce a format that the target inference kernels can execute.

### Goals

- **G1 — Calibration:** Provide reproducible GPTQ, AWQ and native AutoRound exports using fixed data, settings and seeds. Support different attention/MoE bit widths and high-precision exclusions, with the effective policy recorded per selected module/tensor.
- **G2 — Deployment:** Provide NVIDIA and selected domestic hardware profiles, including an NPU target. Reject incompatible recipe/layout/kernel combinations and verify loading and inference for each required model/profile pair.
- **G3 — Model results:** Compare selected Qwen3.5/Qwen3.6 variants with BF16. Require weight-file reductions above 40% for INT8 and 60% for INT4 over the same tensor scope; measure task accuracy, memory, throughput and latency. Proposed accuracy-loss limits are 1 percentage point for INT8 and 3 for INT4, pending confirmation.

### Non-Goals

Quantization-aware training, universal model/backend coverage and NPU calibration support inferred from NPU inference support.

## Proposal

Users inspect a checkpoint, choose a YAML precision policy and calibration method, quantize it, then validate and deploy the export with a matching hardware profile. The record identifies calibration data, seed, effective module precision, retained high-precision weights, export format and inference configuration.

## Design Details

### G1: Calibration and export

Keep model-layout conversion, bit allocation and calibration distinct. Resolve selectors against actual tensor names before calibration. Record coverage for selected MoE experts; unobserved modules fail by default. Any explicitly permitted RTN fallback must be identified in the report and must not be counted as calibrated coverage.

Validate the export using its format-specific contract. Native GPTQ/AWQ-style packed exports and compressed-tensors exports have different metadata and packing requirements. Repeat runs with fixed inputs/settings must preserve the effective policy and satisfy the selected numerical reproducibility limits.

### G2: Hardware profiles

A profile binds model layout, bit width, group size, scale representation and export format to a serving-stack revision and kernel set. Validate capability before execution and record the actual kernel or permitted fallback. Record calibration and inference devices separately.

The optional `flagos-compressor-runtime` package supplies a separate vLLM integration path. Its dependency and acceptance scope must match the selected profile; it is not part of the producer wheel. NPU coverage remains a release risk until the required model/format cases pass on the selected device.

### G3: Size and quality

Compute weight reduction as `1 - exported_weight_bytes / BF16_weight_bytes` for identical tensor scope. Count packed weights, scales, packing metadata and retained high-precision weights. Report selected-tensor and whole-model results separately. Report mixed-bit policies independently rather than applying the pure INT4 or INT8 threshold to them.

Use identical evaluation data, task metrics and generation settings for BF16 and quantized models. Measure steady-state memory, throughput and latency on matching hardware, with warmup reported separately.

**TBD:** Model/checkpoint revisions; calibration/evaluation datasets; method/format matrix; Qwen3.5 deployment coverage; NVIDIA/domestic devices and NPU profile; serving pins; confirmed quality limits and performance targets.

## Packaging

**Target vendors:** NVIDIA and selected domestic platforms; device models and accepted calibration/inference combinations TBD.

**Wheel packaging:** Yes. Build the producer with `python -m build --wheel`; retain the `flagos-compressor` CLI and distribute versioned recipes and reports. Build the optional runtime from `packages/flagos-compressor-runtime` on its implementation revision. Version its serving-plugin/kernel dependencies separately.

## Test Plan

### T1 — G1: Inspect, calibrate and validate

Set paths and device arguments from an acceptance case. Use a recipe compatible with the selected `gptq`, `awq` or `autoround` method:

```bash
flagos-compressor inspect --input "$MODEL"
flagos-compressor quantize --input "$MODEL" --output "$OUTPUT" \
  --recipe "$RECIPE" --method "$METHOD" \
  --calibration-data "$CALIBRATION" --backend "$BACKEND" --device "$DEVICE"
flagos-compressor validate --input "$OUTPUT"
```

Expected: the selected method executes, coverage and effective policy match the intended modules, sensitive exclusions remain high precision, and format validation passes. Repeat with fixed inputs; test missing expert coverage and incompatible policy/format combinations. `examples/recipes/calibrated-mixed-attention8-moe4.yaml` is a starting recipe that requires real calibration inputs.

### T2–T3 — G2, G3: Deploy and compare

Load each export with its pinned serving stack on the target device, verify the selected kernel, and run the full quality/performance workload against BF16. Record weight bytes, task accuracy, peak memory, throughput, TTFT and TPOT. Deployment and evaluation commands remain TBD for profiles without a published recipe.

On the candidate [runtime PR #19](https://github.com/flagos-ai/FlagOS-Compressor/pull/19) revision, aggregate its actual evidence manifests with:

```bash
python packages/flagos-compressor-runtime/scripts/assess_release_matrix.py \
  --matrix "$MATRIX" --policy "$POLICY" \
  --manifest "$EVIDENCE_MANIFEST" --output-dir "$REPORT_DIR"
```

Repeat `--manifest` for additional records. Expected: all required cases have matching identities, evidence hashes and passing metrics; missing or failed cases return a nonzero status. This command assesses existing evidence and does not run inference. The candidate matrix covers Qwen3.6 and DeepSeek-V4 cases; Qwen3.5 deployment cases remain pending.

### Supporting tests

```bash
python -m pytest -q \
  tests/test_gptq_quantization.py tests/test_awq_quantization.py \
  tests/test_autoround.py tests/test_autoround_integration.py \
  tests/test_calibrated_mixed_precision.py tests/test_calibration_reporting.py \
  tests/test_recipe.py tests/test_policy_planner.py tests/test_native_export.py
```

Expected: method, mixed-policy, coverage-reporting and export assertions pass. These tests do not replace model quality or device acceptance.

### Release acceptance

T1–T3 must pass for the agreed Qwen3.5/Qwen3.6 method/profile matrix. Confirm quality limits before acceptance; satisfy the scoped INT8/INT4 size targets and publish per-device performance results. Missing profiles and hardware runs remain incomplete.

## Related PRs

### FlagOS-Compressor

- `release/v0.2.0` · Calibrated GPTQ, AWQ and AutoRound; per-module INT4/INT8 policies — [#6](https://github.com/flagos-ai/FlagOS-Compressor/pull/6), [#17](https://github.com/flagos-ai/FlagOS-Compressor/pull/17).
- `release/v0.2.0` · INT8 export, high-precision exclusions and calibration correctness — [#10](https://github.com/flagos-ai/FlagOS-Compressor/pull/10), [#14](https://github.com/flagos-ai/FlagOS-Compressor/pull/14), [#15](https://github.com/flagos-ai/FlagOS-Compressor/pull/15), [#16](https://github.com/flagos-ai/FlagOS-Compressor/pull/16).
