# FEP-0143: First Release of the LightX2V Multi-chip Generation Plugin

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** [@CherryLemon](https://github.com/CherryLemon)

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Release [lightx2v-plugin-FL](https://github.com/flagos-ai/lightx2v-plugin-FL) for image/video generation with Qwen-Image-2.1, Minimax H3 and Wan2.1/2.2 T2V. Target NVIDIA, T-Head, Hygon, Moore Threads, Huawei Ascend and Kunlunxin, with explicit model/device qualification and native-baseline performance comparisons.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [lightx2v-plugin-FL `v0.1.0`](https://github.com/flagos-ai/lightx2v-plugin-FL/tree/v0.1.0)

The tag includes the normalization interface and FlagGems attention and RoPE dispatch. The later MiniMax-H3 PPU validation commit is outside this tag. [lightx2v-plugin-FL#1](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/1) [lightx2v-plugin-FL#2](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/2) [lightx2v-plugin-FL#3](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/3)

**Open acceptance:** Pin upstream LightX2V and provide registration, executed operator paths, output quality and generation time for the agreed Qwen-Image-2.1, MiniMax-H3 and Wan2.1/2.2 model/device cases against native torch+diffusers.

## Motivation

Multi-chip generation needs compatible model configurations, device dispatch and operator implementations. A shared plugin interface lets users run the selected workloads without maintaining separate changes to LightX2V for each device.

### Goals

- **G1:** Publish the plugin package and qualify its registration interface against a pinned LightX2V version.
- **G2:** Validate the target models on the selected model/device matrix, including the operator paths that execute.
- **G3:** Demonstrate generation speed improvements over native vendor torch+diffusers while meeting per-model quality requirements.

### Non-Goals

Models/devices outside the matrix and a uniform acceleration factor across platforms.

## Proposal

Users install the plugin alongside a compatible LightX2V and vendor software stack, select `PLATFORM=flagos`, and run a model/device configuration. The plugin registers device and operator implementations and reports the chosen backend and any fallback.

## Design Details

### G1: Plugin contract

The distribution is `lightx2v-plugin-fl`, imported as `lightx2v_fl`. The `lightx2v.platform_plugins` entry point maps `flagos` to `lightx2v_fl:register`.

Qualify initialization ordering against the pinned upstream: device registration must precede device selection, and operator registration must complete before model execution. Explicitly test registration and registry contents; an import that logs a warning and continues is not successful activation.

### G2: Model and device execution

Keep upstream orchestration, plugin adapters and kernels separate. Each accepted case fixes checkpoint revision, dtype/quantization, attention path and vendor runtime. Record FlagGems calls and torch fallback separately. A fallback result can validate fallback behavior but cannot establish accelerated-kernel coverage. Selected-kernel execution failures must be surfaced rather than hidden by an unreported retry.

The release matrix must cover all named model families and vendors; exact device models and supported pairings remain TBD. Wan, Qwen-Image and H3 require their own generation cases.

### G3: Quality and performance

Fix prompts, seeds, resolution, inference steps and video frame count/FPS. Compare image/video quality using agreed metrics before measuring speed. Use the same workload for native vendor torch+diffusers, report precision or algorithm differences, and separate initialization/compilation from steady-state latency and peak memory.

**TBD:** Compatible LightX2V/plugin revisions; checkpoint IDs; model/device pairings; quality metrics/limits; per-case speed targets and baseline versions; vendor dependency pins.

## Packaging

**Target vendors:** NVIDIA, T-Head, Hygon, Moore Threads, Huawei Ascend and Kunlunxin. Acceptance is specific to model/device configurations.

**Wheel packaging:** Yes. From the plugin repository:

```bash
python -m build --wheel
```

The wheel contains the entry point and `lightx2v_fl/configs` JSON files. Its empty mandatory dependency list does not provide a complete runtime: distribute the compatible LightX2V, PyTorch, FlagGems, optional FlagCX and vendor-runtime pins separately. Native/kernel artifacts are built and versioned independently.

## Test Plan

### T1 — G1: Install and activate

In an environment containing the pinned upstream and vendor dependencies, install the built wheel and explicitly activate the plugin:

```bash
python -m pip install --no-deps "$PLUGIN_WHEEL"
PLATFORM=flagos python -c 'import lightx2v_fl; lightx2v_fl.register(); from lightx2v_platform.registry_factory import PLATFORM_DEVICE_REGISTER; from lightx2v.utils.registry_factory import ATTN_WEIGHT_REGISTER; assert "flagos" in PLATFORM_DEVICE_REGISTER; assert "flagos_flash_attn" in ATTN_WEIGHT_REGISTER'
```

Expected: activation completes and registry assertions pass. Repeat generation through the upstream entry point without a manual plugin import to verify automatic discovery.

### T2–T3 — G2, G3: Generate and compare

For a Wan2.1 T2V case, use the real upstream entry point with a local checkpoint and a configuration derived from `lightx2v_fl/configs/wan_t2v_flagos.json`:

```bash
PLATFORM=flagos python -m lightx2v.infer \
  --model_cls wan2.1 --task t2v \
  --model_path "$MODEL_PATH" --config_json "$CONFIG_JSON"
```

Supply the pinned upstream's prompt/output arguments and the case's seed, resolution, frame count and inference settings. Exact Qwen-Image-2.1, H3 and Wan2.2 recipes remain to be qualified.

Expected: each required case produces the expected image/video dimensions and frame count, meets its quality limit and records the intended device/operator path. Paired native-baseline runs demonstrate the agreed speed improvement and report peak memory. Missing models, untested devices and fallback-only runs do not complete the accelerated matrix.

### Supporting tests

```bash
python -m pytest tests/test_smoke.py -q
```

Expected: registration and torch-fallback assertions pass in a compatible upstream environment. These are wiring tests, not model or hardware qualification.

### Release acceptance

T1–T3 must pass on the selected model/device matrix using the published wheel and pinned dependencies. Publish per-case quality, operator-path and performance results.

## Related PRs

### lightx2v-plugin-FL

- `release/v0.1.0` · Plugin norm interface and FlagGems attention/RoPE dispatch — [#1](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/1), [#2](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/2), [#3](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/3).
- `release/v0.1.0` · PPU container build — [#4](https://github.com/flagos-ai/lightx2v-plugin-FL/pull/4).
