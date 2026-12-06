# FEP-0146: Migration from TransformerEngine-FL to the Upstream Plugin Architecture

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** TBD (GitHub ID pending confirmation)

**SIG:** sig-framework

**Target Version:** FlagOS 2.3

---

## Summary

Migrate [TransformerEngine-FL](https://github.com/flagos-ai/TransformerEngine-FL) to upstream TransformerEngine plus a separately versioned FL plugin. Move common functionality upstream, retain FL dispatch and backend implementations in the plugin, and validate the package pair with Megatron-LM-FL and FlagScale. The [independent plugin implementation](https://github.com/lxd-cumt/TransformerEngine-Plugin-FL) provides a starting point; the release repository and artifacts remain to be designated.

## Motivation

The framework roadmap calls for replacing the broad TE-FL fork with an upstream/plugin split to reduce maintenance and upstream synchronization costs. A usable migration also requires compatible native extensions, explicit configuration changes and training/checkpoint regression coverage; a plugin import alone does not establish these contracts.

### Goals

- **G1:** Publish a separately versioned FL plugin with a pinned upstream TE version, package/import names, platform dependencies and backend responsibilities.
- **G2:** Verify plugin activation, device selection and actual backend execution for every agreed migration-matrix row, including initialization failure and allowed operator fallback.
- **G3:** Migrate Megatron-LM-FL/FlagScale configurations and validate outputs, gradients, loss and checkpoint save/resume against the previous validated TE-FL stack; document upgrade and rollback.

### Non-Goals

Independent FSA acceptance ([FEP-0147](https://github.com/flagos-ai/community/pull/147)), platforms outside the agreed migration matrix, and a mandatory upgrade to the latest upstream version. The roadmap treats the additional version upgrade as a stretch item.

## Proposal

Users install the compatible upstream/plugin pair in a clean environment, retain the supported `transformer_engine.pytorch` APIs, and set `NVTE_PLUGIN=transformer_engine_plugin_fl` before importing TE in each training process. The migration guide maps existing environment variables, CLI/YAML options and extension hooks to the new interfaces. It identifies the supported device, operator path and fallback policy for each matrix row.

The plugin owns FL dispatch, backend implementations and necessary device patches. Upstream TE owns the shared frontend and plugin loading interface; native vendor extensions and runtimes retain their own build and compatibility requirements.

## Design Details

### G1-G2: Loading and dispatch

The upstream loader loads the native PyTorch extension and checks cuDNN before invoking `load_plugins()`. It preserves the native module as `transformer_engine_torch_nv`; the FL plugin replaces `transformer_engine_torch` with its dispatch module. The optional `patches.apply_patches()` hook runs afterward. These interfaces do not, by themselves, provide a CUDA-free upstream build or loading path. Each platform must identify a working upstream/native-extension combination or the additional upstream work it requires.

On plugin initialization failure, the loader restores the original module binding and emits a warning. This does not undo process-global device patches. Plugin-required jobs must reject failed activation; recovery after partial patching requires a fresh process.

The plugin's `NVTE_PLUGIN_STRICT=1` propagates an execution error from the selected implementation without trying the next candidate. It does not require a particular vendor to have been selected. Acceptance must therefore check the actual implementation ID and device as well as the configured preference. Missing backend registration must not pass as successful target-backend execution. Preserve required vendor-specific semantics when aligning operator signatures with upstream.

### G3: Configuration and checkpoint migration

The independent plugin uses `NVTE_PLUGIN_*` policy variables, `nvte.plugin` extension discovery and `nvte_plugin_register` registration hooks. Its policy reader does not consume the old `TE_FL_*` policy variables. Update downstream CLI/YAML mappings, Megatron configuration fields and the cached-policy reset path together; the new policy module is `transformer_engine_plugin_fl.policy`. Changes to build switches must be checked against the selected TE build, separately from runtime dispatch settings.

Compare old and new stacks on matching hardware, inputs, seeds, precision and parallelism. Hold other dependencies fixed where compatible; identify a full-stack comparison when the upstream change also requires dependency changes. Preserve the previous environment, configuration and checkpoint for rollback. Do not promise that a checkpoint written by the new stack can be loaded by the old stack without a corresponding test.

**Dependencies:** Upstream TE, vendor runtimes, operator interfaces and FlagScale/Megatron integrations. Cross-module changes involve sig-training and sig-operator.

**Open decisions:** Release repository and upstream/plugin pins; device/model/mode matrix and native ABI/build paths; downstream configuration mappings; numerical limits and checkpoint compatibility; exact comparison/error-injection harnesses and rollback baseline. Resolve these before declaring the proposal `Implementable`.

## Packaging

**Supported vendors:** TBD through the migration matrix; backend source presence is not a hardware support claim.

**Can this feature be packaged as a wheel (`.whl`)?** Yes. The independent implementation has `setup.py` for distribution `transformer-engine-plugin-fl`, imported as `transformer_engine_plugin_fl`. From its repository root:

```bash
python -m pip wheel --no-deps . -w dist/
```

This builds the Python plugin, not TE or vendor native libraries. Supply the upstream TE artifacts/build recipes and a platform dependency lock covering Python, PyTorch, operator/compiler libraries, SDK/driver and ABI requirements. The current plugin metadata does not pin TE compatibility.

**Build record:** Record source revisions, build configuration and artifact digests.

At Feature Freeze, provide the module rc0 branch and tag with matching tag, manifest and package-metadata versions.

## Test Plan

Run against each agreed matrix row and retain the artifact revisions, resolved configuration, commands and results. Variables below are inputs supplied by that row, not existing acceptance files.

### T1 — G1-G2: Install and verify activation

In a clean environment, `MIGRATION_LOCK` specifies the pinned TE and platform dependencies; `PLUGIN_WHEEL` is the built artifact. Run the check outside the source checkout:

```bash
python -m pip install -r "$MIGRATION_LOCK" "$PLUGIN_WHEEL"
python -m pip check
export NVTE_PLUGIN=transformer_engine_plugin_fl
python - <<'PY'
import transformer_engine.pytorch
import transformer_engine_torch as tex
from transformer_engine_plugin_fl.ops import DType
assert tex.DType is DType, "FL plugin did not take over the TE extension"
PY
```

**Pass:** Dependencies resolve to the declared artifacts and the plugin dispatch module is active. This smoke check does not establish backend execution or numerical correctness.

### T2 — G2: Selection, failure and fallback

Repeat T1's Python check in a fresh process with `NVTE_PLUGIN=_fep146_missing_plugin`; it must fail. Where native TE is usable, check the loader warning and restored native binding. Test rejection of a package pair outside the declared compatibility set. Inject a selected-implementation failure in isolated processes: strict mode must propagate its error; fallback mode may execute only a matrix-approved candidate, recording its identity. Compatibility checks and error-injection harnesses remain TBD.

For T3, capture dispatch implementation IDs and the actual device. Preference settings, import success and successful fallback alone do not satisfy the target-backend requirement.

### T3 — G3: Training, checkpoints and rollback

Use the existing FlagScale/Megatron training runner with a pinned recipe and migrated settings:

```bash
python -m flagscale.run --config-path "$TRAIN_CONFIG_DIR" --config-name "$TRAIN_CONFIG_NAME"
```

The existing `examples/qwen3/conf/train/0_6b.yaml` is a candidate recipe, not the release matrix. Prepare each recipe with explicit data/tokenizer paths, launch environment, bounded training length, checkpoint save/load settings and backend selection. Set `NVTE_PLUGIN` in every new-stack worker before TE import; retain the old stack's settings for the baseline.

**Pass:** Paired runs satisfy the agreed output, gradient and loss tolerances. Save/resume on the new stack and migration from the declared old checkpoint preserve the required training state, including optimizer state and step. Restore the old environment and its retained checkpoint to demonstrate rollback. Runner startup or exit status alone is insufficient: retain worker completion, tensor/loss comparisons and resumed-state evidence. The comparison harness and final recipes remain TBD.

### Supporting checks — G1-G2

From the independent plugin checkout:

```bash
python -m pytest transformer_engine_plugin_fl/tests/test_policy.py transformer_engine_plugin_fl/tests/test_op_api_alignment.py -q
python tools/gen_vendor_ops.py --check
```

**Pass:** Policy tests, backend-to-base signature checks and generated-code consistency pass with their dependencies installed. Preserve intentional vendor overrides outside generated regions. These tests do not establish compatibility with the pinned upstream API or replace device execution; both must be checked separately.

### Release acceptance

G1-G3 pass for the agreed matrix, the artifacts and migration/rollback guide are usable, and unresolved scope is handled explicitly through the FEP process. Track commands, failures and acceptance evidence in the tracking issue after merge.

## Related PRs

| Goal | PR / code reference | Scope and merge state | Acceptance |
|---|---|---|---|
| G1-G2 | [NVIDIA/TransformerEngine#3401](https://github.com/NVIDIA/TransformerEngine/pull/3401) | Merged to `main`; plugin entry point and attention override prerequisite. | T1-T2 and platform loading checks pending. |
| G1-G2 | [NVIDIA/TransformerEngine#3513](https://github.com/NVIDIA/TransformerEngine/pull/3513) | Merged to `main`; device abstraction and optional patches hook prerequisite. | T1-T2 and device execution pending. |
| G1-G2 | [Independent plugin source](https://github.com/lxd-cumt/TransformerEngine-Plugin-FL/tree/f345bd92d39723cfb9d9ab06d5b0b604e91d581f) | Implementation reference in a personal repository; release packaging/compatibility PRs pending. | T1-T2 and supporting checks required. |
| G2 | [TransformerEngine-Plugin-FL#2](https://github.com/lxd-cumt/TransformerEngine-Plugin-FL/pull/2) | Merged to that repository's `main`; Hygon normalization shape adaptation only. | Device regression and generated-region consistency pending. |
| G3 | Pending | Downstream integration and migration/checkpoint validation PRs to be linked. | T3 pending. |
