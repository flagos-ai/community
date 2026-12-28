# FEP-0218: EVAS Backend Support for FlagGems and FlagGems-vLLM

**Status:** `Provisional`

**Created:** 2026-12-15

**Owner:** @denis-evas

**SIG:** sig-operator

**Target Version:** FlagOS 2.3

---

## Summary

Add EVAS Intelligence (`EPOCH100` dual-die LPU) backend support to [FlagGems](https://github.com/flagos-ai/FlagGems) and [FlagGems-vLLM](https://github.com/flagos-ai/FlagGems-vllm), built on top of FlagTree's EVAS compiler and runtime backend ([FEP-0168](../sig-compiler/0168-flagtree-device-enablement.md)). This enables PyTorch and vLLM inference workloads on `torch_lpu` (`PrivateUse1` device `"lpu"`) to execute vendor-neutral Triton operators with automatic dual-die scheduling, LPU Graph capture compatibility, and read-only weight replica reuse, with proposed coverage detailed below. See [Related PRs](#related-prs) for the merged baselines and outstanding changes.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagGems `v5.5.0`](https://github.com/flagos-ai/FlagGems/tree/v5.5.0) · [FlagGems-vllm `v0.3.0`](https://github.com/flagos-ai/FlagGems-vllm/tree/v0.3.0) · [FlagTree `0.8.0+triton3.6`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.6)

The tags include EVAS reductions and graph capture, fused attention and MoE, and the broadcast-backward compiler fix. The compiler PR reports 12 passing EPOCH100 gradient cases. [FlagGems#12313](https://github.com/flagos-ai/FlagGems/pull/12313) [FlagGems-vllm#1928](https://github.com/flagos-ai/FlagGems-vllm/pull/1928) [FlagTree#2129](https://github.com/flagos-ai/FlagTree/pull/2129)

**Open acceptance:** On the selected EPOCH100 wheels, record T1–T4 registration and numerical results, changed-input graph replay and read-only weight-replica reuse. Include the wheel hashes, SDK, torch_lpu version and pass/fail/skip counts.

## Motivation

EVAS `EPOCH100` is a dual-die PCIe accelerator integrated with PyTorch through `torch_lpu` (`PrivateUse1` registered as `"lpu"`) and compiled through FlagTree (`FLAGTREE_BACKEND=evas`, target `GPUTarget("evaca", "epoch100", 0)`). While [FEP-0168](../sig-compiler/0168-flagtree-device-enablement.md) establishes compiler/runtime enablement in FlagTree, operator-library coverage is required to run real PyTorch and vLLM workloads without rewriting model code.

Dedicated EVAS backend specializations in FlagGems and FlagGems-vLLM are needed to address four practical gaps:

1. **Runtime and dispatch integration:** Register `vendor_name="evas"` / `device_name="lpu"` (`PrivateUse1` and `AutogradPrivateUse1`), declare hardware dtype capabilities (`fp64_enabled=False`, `int64_enabled=False`, `complex_enabled=False` in FlagGems; native `float8_e4m3fn` FP8 support in FlagGems-vLLM), and supply missing math helpers through pure-Triton `libdevice` fallbacks.
2. **Dual-die, graph-capture, and memory-layout compatibility:** Keep Triton kernels written in standard single-pointer form so FlagTree's automatic dual-die scheduler and local-window planner handle placement, eliminate host synchronizations inside LPU Graph capture paths, provide bit-exact strided `clone`/`to_copy`/`copy_e8m0`, and wire immutable weights to `ReadonlyDataCache`.
3. **Wide-dtype and operator coverage:** Provide 32-bit word-emulated kernels for selected `int64`, `complex32`, and `complex64` operations alongside general PyTorch ATen operators in FlagGems.
4. **LLM/VLM serving kernels:** Provide EVAS-tuned fused Triton kernels in FlagGems-vLLM for FlashMLA/Sparse MLA, DeepSeek-V4 attention and indexer paths, MoE routing/experts (including MTP multi-row decode), FLA/GDN linear attention, mHC, ViT attention, KV-cache management, and FP8/FP4 quantization.

### Goals

- **G1 — FlagGems EVAS backend registration and runtime integration:** Register `evas` / `evas-epoch100` across `backends.yaml`, `pyproject.toml`, `device_finder.py`, and `src/flag_gems/runtime/backend/_evas/`, including `PrivateUse1`/`AutogradPrivateUse1` dispatch extensions, pure-Triton `libdevice` compatibility fallbacks, `ReadonlyDataCache` integration, strided bit-exact `clone`/`to_copy`/`copy_e8m0`, `pointwise_dynamic` dimension coalescing, and LPU Graph capture host-sync elimination.
- **G2 — FlagGems EVAS operator coverage:** Expose EVAS-adapted implementations covering 282 core exports in `_evas/ops/__init__.py` (279 default exports plus 3 conditional native copy overrides), 17 compatibility fused exports across 14 modules in `_evas/deprecated/__init__.py`, and 73 tuned operator entries in `_evas/tune_configs.yaml`.
- **G3 — FlagGems-vLLM EVAS backend registration and runtime compatibility:** Register `evas` / `evas-epoch100` across `backends.yaml`, `pyproject.toml` (protecting image-provided `torch-lpu`), `extensions/backends/_evas/`, and `src/flaggems_vllm/runtime/backend/_evas/`, including `_install_ops_overrides()` canonical submodule synchronization, `_install_evas_pointwise_compat()` `StridedBuffer` alignment and 1D tile stride specialization, and `SUPPORTED_FP8_DTYPE = torch.float8_e4m3fn` alignment.
- **G4 — FlagGems-vLLM fused inference operator coverage:** Expose 79 entries in `_evas/ops/__init__.py` (15 core and 64 fused inference exports), and 73 tuned operator entries in `_evas/tune_configs.yaml` covering MLA/DeepSeek-V4 attention, MoE, FLA/GDN, mHC, ViT attention, KV-cache updates, RoPE/MRoPE, and FP8/FP4 quantization.
- **G5 — End-to-end correctness verification:** Verify backend registration, test collection, and CPU-reference numerical accuracy for the declared operator suites on physical EVAS `EPOCH100` hardware using the matching FlagTree EVAS wheel and SDK runtime.

### Non-Goals

- Compiler lowering, dual-die C++ scheduling, native launcher lifecycle, and FlagTree wheel packaging (owned by `sig-compiler` in [FEP-0168](../sig-compiler/0168-flagtree-device-enablement.md)).
- Distributing proprietary EVAS SDK binaries, `torch_lpu`, or vendor vLLM images in FlagGems or FlagGems-vLLM packages.
- Full native hardware FP64, INT64, or complex parity outside the explicitly implemented 32-bit word-emulated EVAS kernels.
- vLLM serving orchestration, request scheduling, or model-runner plugin integration (owned by `sig-framework` / `vllm-plugin-FL`).
- A universal performance speedup threshold over vendor-native libraries in this initial backend enablement proposal.

## Proposal

Users keep standard `flag_gems` and `flaggems_vllm` Python APIs unchanged while selecting the EVAS runtime environment (`EVAS_SDK_ROOT`, `FLAGTREE_BACKEND=evas`, `GEMS_VENDOR=evas`, and `FLAGGEMS_VENDOR=evas` where applicable).

### FlagGems Usage

```python
import torch
import flag_gems

x = torch.randn((128, 256), dtype=torch.bfloat16, device=flag_gems.device)
with flag_gems.use_gems():
    y = torch.softmax(x, dim=-1)
```

For repeated inference workloads with immutable weights, callers can activate the FlagGems EVAS wrapper over FlagTree's `ReadonlyDataCache` (`flag_gems.runtime.backend._evas.utils.readonly_data`) so eligible local-window and shared-mode operators reuse prepared per-die replicas without per-launch staging copies.

### FlagGems-vLLM Usage

```python
import torch
import flaggems_vllm

x = torch.randn((16, 128), dtype=torch.bfloat16, device=flaggems_vllm.device)
w = torch.randn((32, 128), dtype=torch.bfloat16, device=flaggems_vllm.device)
out = flaggems_vllm.router_gemm(x, w)
```

Direct imports from `flaggems_vllm.ops` and canonical submodules (such as `flaggems_vllm.ops.FLA`) automatically dispatch to the EVAS implementations through `_install_ops_overrides()` while preserving explicit caller or test monkeypatches.

### Operator Coverage Summary

The tables describe the proposed inventory. Counts refer to exported names in `__all__`. Record numerical results separately for each required test case.

- The [FlagGems #11840 inventory](https://github.com/flagos-ai/FlagGems/blob/8de2b95ee3a0451043eac7354c248872b16b6eaf/src/flag_gems/runtime/backend/_evas/ops/__init__.py) contains 282 core exports, including 279 default names and 3 conditional copy overrides (`copy`, `copy_`, `to_copy`). The [compatibility module](https://github.com/flagos-ai/FlagGems/blob/8de2b95ee3a0451043eac7354c248872b16b6eaf/src/flag_gems/runtime/backend/_evas/deprecated/__init__.py) adds 17 fused exports. The core count matches [#10830](https://github.com/flagos-ai/FlagGems/pull/10830), but the names differ. [#11815](https://github.com/flagos-ai/FlagGems/pull/11815) removed 16 names from `__all__`, and #11840 adds 16 across the `fill`, `mul`, `remainder`, `rsub` and `sum` families.
- [FlagGems-vLLM at #1593](https://github.com/flagos-ai/FlagGems-vllm/blob/1dc1ba99d9f621e3dfaf172205fc84e33fb6bd79/src/flaggems_vllm/runtime/backend/_evas/ops/__init__.py) lists 73 entries. [#1823](https://github.com/flagos-ai/FlagGems-vllm/pull/1823) proposes six more for a total of 79. Both categories below share one export list. EVAS-specific FLA implementations live under `_evas/FLA/`.

#### FlagGems (`src/flag_gems/runtime/backend/_evas/`)

| Scope | Count | Representative Coverage |
| --- | --- | --- |
| Core ops (`ops/__init__.py`) | 282 exports (279 default + 3 conditional copy overrides) | Pointwise arithmetic, bitwise, trig, comparisons and `where`; reductions (`sum`, `amax`, `argmax`/`argmin`, `max`/`min`, `mean`, `median`/`nanmedian`, `mode`, `quantile`, `var`/`std`/`var_mean`, `vector_norm`, `cumsum`, `cumprod`, `cummax`/`cummin`, `logsumexp`, `count_nonzero`, `all`); matmul & attention (`mm`, `addmm`, `bmm`, `baddbmm`, `linear`, `group_mm`, `scaled_grouped_mm`, `router_gemm`, `flash_attention_forward`, `flash_attn_varlen(_opt)_func`, `scaled_dot_product_attention`); normalization (`rms_norm`, `layer_norm`, `group_norm`, `batch_norm`, `weight_norm`, `softmax`, `log_softmax`); indexing & sorting (`index`, `index_add`, `index_copy`, `index_put`, `index_reduce_`, `index_select`, `gather`, `scatter`/`scatter_add_`/`scatter_reduce`, `masked_select`, `masked_scatter`, `embedding`, `sort`, `topk`, `unique`/`unique_dim`/`unique_consecutive`, `nonzero`, `searchsorted`, `bincount`, `histc`, `isin`, `one_hot`); vision/conv/pad (`conv2d`, `conv3d`, `conv_transpose1d/2d`, `pooling`, `grid_sample`, `upsample_*`, `reflection_pad*`, `replication_pad1d`, `flip`, `roll`, `tril`, `repeat`, `repeat_interleave`); sampling & linalg (`multinomial`, `normal`, `randn`, `randint`, `randperm`, `exponential_`, `svd`, `trace`, `diag`, `kron`, `vdot`); strided copy & FP8/wide types (`clone`, `to_copy`, `copy_e8m0`, 32-bit emulated `int64` and `complex32`/`complex64` kernels). |
| Compatibility fused ops (`deprecated/__init__.py`) | 17 exports (14 modules) | `act_quant_triton`, `add_rms_norm`, `concat_and_cache_mla`, `cross_entropy_loss`, `fp8_paged_mqa_logits`, `fused_add_rms_norm`, `geglu`/`dgeglu`, `instance_norm`, `per_token_group_quant_fp8`, `reglu`/`dreglu`, `reshape_and_cache_flash`, `rwkv_mm_sparsity`, `swiglu`/`dswiglu`, `w8a8_block_fp8_matmul`. |
| Tuned configs (`tune_configs.yaml`) | 73 entries | EVAS-specific tile/launch configurations paired with `heuristics_config_utils.py`. |

#### FlagGems-vLLM (`src/flaggems_vllm/runtime/backend/_evas/`)

| Scope | Count | Representative Coverage |
| --- | --- | --- |
| Core vLLM ops (`ops/__init__.py`) | 15 exports | `flash_attention_forward`, `flash_attn_varlen_func`, `flash_attn_varlen_opt_func`, `vision_flash_attn_varlen`, `vit_flash_attn_wrapper`, `causal_conv1d_fn`, `causal_conv1d_update`, `fp8_einsum`, `fp8_fp4_paged_mqa_logits`, `per_token_group_quant_fp8`, `w8a8_block_fp8_bmm`, `router_gemm`, `gemma_rms_norm`, `apply_repetition_penalties`, `bincount`. |
| Fused inference ops (`ops/__init__.py`) | 64 exports | **MLA / DeepSeek-V4 / Sparse Attention:** `flash_mla_with_kvcache`, `flash_mla_sparse_fwd`, `triton_sparse_mla_fwd_interface`, `fp8_fp4_mqa_logits`, `fused_q_kv_rmsnorm`, `fused_deepseek_v4_qnorm_rope_kv_rope_quant_insert`, `combine_topk_swa_indices`, `compute_global_topk_indices_and_lens`, `dequantize_and_gather_k_cache`, `cp_gather_indexer_k_quant_cache`, `indexer_k_quant_and_cache`, `fused_indexer_q_rope(_quant)`, `fused_inv_rope_fp8_quant`. **MoE:** `fused_experts_impl`, `inplace_fused_experts`, `outplace_fused_experts`, `dispatch_fused_moe_kernel`, `invoke_fused_moe_triton_kernel`, `fused_marlin_moe(_impl)`, `grouped_topk`, `moe_align_block_size(_triton)`, `moe_sum`, `topk_softmax`, `topk_softplus_sqrt`, `top_k_per_row_prefill`, `top_k_per_row_decode` (including MTP multi-row decode). **FLA / GDN:** `chunk_gated_delta_rule(_fwd)`, `fused_recurrent_gated_delta_rule_fwd`, `fused_recurrent_gated_delta_rule_packed_decode`, `fused_sigmoid_gating_delta_rule_update`, `fused_post_conv_prep_triton`. **mHC:** `mhc_pre`, `mhc_post`, `hc_split_sinkhorn`, `hc_head_fused_kernel`. **KV Cache & Packing:** `reshape_and_cache`, `reshape_and_cache_flash(_strided)`, `concat_and_cache_mla`, `pack_seq_triton`, `unpack_seq_triton`. **RoPE / Activation / Norm / Loss:** `apply_rotary_pos_emb`, `mrope`, `silu_and_mul(_out)`, `silu_and_mul_with_clamp(_out)`, `gelu_and_mul`, `geglu`/`dgeglu`, `reglu`/`dreglu`, `swiglu`/`dswiglu`, `add_rms_norm`, `fused_add_rms_norm`, `skip_layer_norm`, `act_quant_triton`, `cross_entropy_loss`, `rwkv_mm_sparsity`. |
| Tuned configs (`tune_configs.yaml`) | 73 entries | Fixed single-candidate EVAS autotune configs paired with `heuristics_config_utils.py`. |

## Design Details

### Backend Registration and Capability Metadata

Both libraries register EVAS with the shared `VendorDescriptor` contract:

| Field | FlagGems (`_evas/__init__.py`) | FlagGems-vLLM (`_evas/__init__.py`) | Notes |
| --- | --- | --- | --- |
| `vendor_name` | `"evas"` | `"evas"` | Matches `vendors.EVAS` and `FLAGTREE_BACKEND=evas` |
| `device_name` | `"lpu"` | `"lpu"` | Matches `torch_lpu` (`torch.lpu`) |
| `device_query_cmd` | `"ev-smi"` | `"ev-smi"` | EVAS SDK device query CLI |
| `dispatch_key` | `"PrivateUse1"` | `"PrivateUse1"` | Standard PyTorch PrivateUse1 registration |
| `triton_extra_name` | `"evas"` | `"evas"` | Resolves `triton.language.extra.evas.libdevice` |
| `fp64_enabled` / `int64_enabled` | `False` / `False` | `False` / `False` | Primary dtypes: `float16`, `bfloat16`, `float32`, `fp8`, `int8`/`uint8`/`int16`/`int32`, `bool` |
| `complex_enabled` | `False` | — | Selected `int64`/`complex32`/`complex64` kernels use 32-bit word emulation |

Both runtimes list `"lpu"` alongside other `PrivateUse1` backends in `set_torch_backend_device_fn`, so `torch_backend_device` resolves cleanly to `None`.

### Dual-Die, Read-Only Cache, and Graph Capture Co-Design

- **Single-pointer dual-die kernels:** EVAS operator implementations avoid hard-coding dual-die kernel arguments or explicit split/merge boilerplate where possible, delegating dual-die grid partitioning and local-window staging/write-back to FlagTree's EVAS compiler and launcher ([FEP-0168](../sig-compiler/0168-flagtree-device-enablement.md)).
- **Read-only replica preparation:** `flag_gems.runtime.backend._evas.utils.readonly_data` wraps FlagTree's `ReadonlyDataCache`, `prepare_for_kernel`, `prepared_replicas`, and `recover_pending_copies`. Both FlagGems (`rms_norm`, `add_rms_norm`, `fused_add_rms_norm`, `mm`, `linear`, `addmm`, `bmm`, `baddbmm`, `w8a8_block_fp8_matmul`, `scaled_grouped_mm`, `group_mm`, `embedding`) and FlagGems-vLLM (`mhc_pre`, `hc_head_fused_kernel`) integrate with it to reuse prepared immutable weight replicas across launches.
- **LPU Graph capture compatibility:** Host-side synchronizations are eliminated from EVAS graph-capture execution paths so operators capture cleanly onto active `torch_lpu` capture streams.

### Library-Specific Mechanisms

- **FlagGems:**
  - `_ensure_evas_libdevice_compat()` supplies pure-Triton fallbacks (`atanh`, `sinh`, `cosh`, `hypot`, `fast_dividef`, `fast_expf`, `log1p`, `mul_rn`, `signbit`) when absent from `triton.language.extra.evas.libdevice`.
  - Autograd and extra-config registrar patches register `AutogradPrivateUse1` for composite ops (`scaled_dot_product_attention`, division aliases, `one_hot`, `argsort`, `quantile`, `concatenate`/`hstack`/`vstack`, `var`/`std`/`var_mean`) and conditional native copy overrides (`copy`, `copy_`, `to_copy`) when supported by the runtime.
  - `ops/clone.py` implements strided bit-exact word copies via `StridedBuffer` + `pointwise_dynamic` without recursing into native `copy_`; `ops/copy_e8m0.py` and `ops/to_copy.py` handle `float8_e8m0fnu` decoding and complex casts; `utils/rope.py` implements pure-Triton `rotate_pairs` with FP32 accumulation.
- **FlagGems-vLLM:**
  - `_install_ops_overrides()` synchronizes EVAS exports onto `flaggems_vllm.ops` and canonical submodules (`flaggems_vllm.ops.*`, `flaggems_vllm.ops.FLA`) only when untouched generic functions are bound, preserving caller or test monkeypatches.
  - `_install_evas_pointwise_compat()` aligns `StridedBuffer` with FlagGems for FlagTree `buffer_bridge` recognition, coalesces multi-dimensional strides, and specializes 1D tile stride arguments to `tl.constexpr`.
  - Package-level `SUPPORTED_FP8_DTYPE` is aligned to `torch.float8_e4m3fn` when running on `evas`.
  - Only two EVAS kernels (`fp8_paged_mqa_logits`, `add_rms_norm_loop`) invoke `@triton.autotune`, each with a single fixed EVAS candidate in `tune_configs.yaml` to avoid runtime autotune jitter.

### Cross-SIG Dependencies and Risks

- **Cross-SIG dependency:** Depends on `sig-compiler` ([FEP-0168](../sig-compiler/0168-flagtree-device-enablement.md)) for automatic dual-die scheduling, `evas.topk`, `ReadonlyDataCache`, and LPU Graph capture. [FlagTree #1972](https://github.com/flagos-ai/FlagTree/pull/1972) proposes the capture-stream changes.
- **External runtime dependency:** Execution requires a separately supplied EVAS SDK (`EVAS_SDK_ROOT`) and `torch_lpu` (`torch_lpu==2.11.0+tag.cxx11.abi`).
- **Upstream test fixture limitations:** Some upstream FlagGems-vLLM test suites construct inputs or run reference computations directly on the target device using native ops not supported by `torch_lpu` (for example `int32` `randperm`, `int64` `bitwise_or`, or large-vocab device `torch.topk`); validating those operators on `EPOCH100` requires CPU-generated inputs and CPU reference evaluation.

## Packaging

**Supported vendors:** EVAS Intelligence (`evas-epoch100` / `EPOCH100`).

**Can this feature be packaged as a wheel (`.whl`)?**
- **Yes.** Both `flag_gems` and `flaggems_vllm` are pure-Python packages built via `pyproject.toml` (`setuptools`) and can be packaged into standard wheels without bundling EVAS SDK binaries or `torch_lpu`.

Build commands from each repository root:

```bash
# FlagGems
python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist

# FlagGems-vLLM
python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
```

Backend dependency profile declared in `src/flag_gems/backends.yaml`, `pyproject.toml` (`evas-epoch100` extra), and `src/flaggems_vllm/backends.yaml` (`evas` alias -> `evas-epoch100`):

- **Python:** CPython `3.10` (matching the bundled EVAS SDK runtime ABI)
- **Compiler:** `flagtree==0.7.0+evas3.6`
- **PyTorch & LPU runtime:** `torch==2.11.0+cpu`, `torch_lpu==2.11.0+tag.cxx11.abi`, `numpy==1.26.4`
- **Packaging guard (FlagGems-vLLM):** `pyproject.toml` lists `"torch-lpu"` under `[tool.uv] exclude-dependencies` so dependency resolution does not overwrite the vendor-provided runtime; vLLM is supplied by the vendor SDK/image (or via `VLLM_PACKAGE` with `tools/setup.sh --no-venv evas`).

## Test Plan

All device acceptance tests run on an idle EVAS `EPOCH100` host with the matching EVAS SDK environment (`EVAS_SDK_ROOT`, `FLAGTREE_BACKEND=evas`, `GEMS_VENDOR=evas`, `FLAGGEMS_VENDOR=evas`, `GLIBC_TUNABLES=glibc.rtld.optional_static_tls=262144`) and installed FlagTree EVAS, FlagGems, and FlagGems-vLLM wheels. Record the physical device status, SDK/wheel versions, commands, pass/fail/skip counts, and numerical logs.

Run T1 and T2 from the FlagGems checkout and T3 and T4 from the FlagGems-vLLM checkout. Match each checkout to the installed wheel and record the commit SHA. The quick commands sample the inventory. Attach the full case list, including shapes, dtypes, layouts and reference tolerances, to the tracking issue.

### T1 — FlagGems EVAS Backend Registration and Runtime Checks (G1)

- **Feature:** FlagGems EVAS device detection, `VendorDescriptor` registration, `libdevice` fallbacks, and `use_gems()` dispatch.
- **Test commands:**

```bash
bash tools/gpu_check_evas.sh
python3 - <<'PY'
import torch
import flag_gems
from flag_gems.runtime.backend import _evas

assert flag_gems.vendor_name == "evas"
assert flag_gems.device == "lpu"
assert _evas.vendor_info.device_query_cmd == "ev-smi"

x = torch.randn((128, 256), dtype=torch.bfloat16, device=flag_gems.device)
ref = torch.softmax(x.cpu().float(), dim=-1).to(torch.bfloat16)
with flag_gems.use_gems(include=["softmax"]):
    out = torch.softmax(x, dim=-1)
torch.testing.assert_close(out.cpu(), ref, atol=1e-2, rtol=1e-2)
print("FlagGems EVAS smoke passed:", out.shape, out.dtype, out.device)
PY
```

- **Expected result:** `gpu_check_evas.sh` reports an available EVAS LPU device; `flag_gems.vendor_name == "evas"` and `flag_gems.device == "lpu"`; the `softmax` smoke test executes on `lpu` and matches the CPU reference within tolerance.

### T2 — FlagGems EVAS Operator Accuracy and Runtime Capabilities (G2, G5)

- **Feature:** Representative FlagGems EVAS core ops, reductions, matmul/attention, strided `clone`/`to_copy`, wide 32-bit emulated ops, compatibility fused ops, `ReadonlyDataCache` reuse, and LPU Graph capture compatibility.
- **Test commands:**

```bash
pytest tests/test_add.py --ref=cpu --quick
pytest tests/test_sum.py --ref=cpu --quick
pytest tests/test_rms_norm.py --ref=cpu --quick
pytest tests/test_mm.py --ref=cpu --quick
pytest tests/test_clone.py --ref=cpu --quick
pytest tests/test_scaled_dot_product_attention.py --ref=cpu --quick
```

- **Expected result:** Each operator test executes on `lpu` without silent skips or fallback errors and passes FlagGems' dtype-specific accuracy assertions against CPU references. Full release acceptance runs the agreed EVAS FlagGems operator inventory sequentially on `EPOCH100` hardware and retains raw pass/fail/skip counts.

- **Graph replay.** Capture an EVAS matrix multiplication on the active LPU graph stream. Replay twice, updating the contents of the same input allocation between replays. Choose inputs with different expected outputs and compare each replay with its own CPU reference using the operator's dtype tolerance.
- **Read-only replicas.** Run the dual-die matrix multiplication twice in one read-only cache scope, keeping the weight and its storage unchanged. Compare both results with the CPU reference. Record the per-die replica identities and weight-copy trace after warm-up. The second call must reuse the prepared replicas and issue no further staging copy for that weight.

### T3 — FlagGems-vLLM EVAS Registration, Submodule Overrides, and Collection (G3)

- **Feature:** FlagGems-vLLM EVAS vendor registration, `SUPPORTED_FP8_DTYPE` alignment, `_install_ops_overrides()` canonical submodule routing, and test discovery.
- **Test commands:**

```bash
bash tools/gpu_check_evas.sh
python3 - <<'PY'
import torch
import flaggems_vllm
import flaggems_vllm.ops as ops
from flaggems_vllm.runtime.backend._evas.ops import router_gemm as evas_router_gemm

assert flaggems_vllm.vendor_name == "evas"
assert flaggems_vllm.device == "lpu"
assert flaggems_vllm.SUPPORTED_FP8_DTYPE == torch.float8_e4m3fn
assert ops.router_gemm is flaggems_vllm.router_gemm is evas_router_gemm
print("FlagGems-vLLM EVAS registration passed:", flaggems_vllm.vendor_name, flaggems_vllm.device)
PY
pytest -q tests --collect-only
```

- **Expected result:** `flaggems_vllm.vendor_name == "evas"`, `flaggems_vllm.device == "lpu"`, `SUPPORTED_FP8_DTYPE` resolves to `torch.float8_e4m3fn`, submodule imports resolve to the EVAS overrides, and test collection completes with zero import or collection errors.

### T4 — FlagGems-vLLM Fused Inference Operator Accuracy (G4, G5)

- **Feature:** EVAS-specialized vLLM fused operators across routing/MoE, normalization/activation, MLA/DeepSeek-V4 attention, GDN/FLA, mHC, ViT attention, KV-cache updates, and FP8 quantization.
- **Test commands:**

```bash
pytest tests/test_router_gemm.py --ref=cpu --quick
pytest tests/test_add_rms_norm.py --ref=cpu --quick
pytest tests/test_silu_and_mul.py --ref=cpu --quick
pytest tests/test_cross_entropy_loss.py --ref=cpu --quick
```

- **Expected result:** Each targeted fused operator test passes its reference numerical checks on `EPOCH100`. For upstream tests whose fixtures invoke native ops unsupported by `torch_lpu` (such as `test_fp8_fp4_paged_mqa_logits.py`, `test_top_k_per_row_decode.py`, and `test_grouped_topk.py`), run CPU-generated input and CPU-reference verification cases covering the corresponding EVAS overrides and attach the results.

### EPOCH100 hardware results reported on 2026-12-10

| Report | Test plan | Published accuracy results | Coverage |
| --- | --- | --- | --- |
| [FlagGems #10830](https://github.com/flagos-ai/FlagGems/pull/10830#issuecomment-7574357806) | T2 | 23 of 23 rows passed | 17 compatibility operators across normalization, activations, loss, sparse matmul, KV cache and FP8 paths |
| [FlagGems-vLLM #1593](https://github.com/flagos-ai/FlagGems-vllm/pull/1593#issuecomment-7574446937) | T4 | 36 of 36 rows passed | Selected attention, MLA, MoE, mHC, RoPE, GDN, convolution, quantization and utility paths |

Each row describes a tested configuration or execution path. The reports include shapes, dtypes, maximum absolute errors and EVAS latency. Baselines vary by case and some timings lack a comparable baseline. For release acceptance, link the tested revisions, SDK and wheel versions, commands, tolerances and full logs with failures and skips. Track T1 and T3 separately and document the remaining core operators, read-only cache reuse and graph capture/replay checks.

### Release Acceptance Criteria

- T1–T4 pass on physical EVAS `EPOCH100` hardware with the release-candidate FlagTree EVAS wheel and matching SDK and `torch_lpu` runtime. Record the wheel filename, SHA-256 and FlagTree commit for the build that exercises capture and replay.
- Registration, import, or `--collect-only` checks alone do not satisfy acceptance; full numerical results (including explicit fail/skip accounting) must be attached to the tracking issue before moving Status to `Implemented`.

## Related PRs

### FlagTree

- `release/v0.8.0-triton3.6` · EVAS compiler and runtime prerequisite — [#1671](https://github.com/flagos-ai/FlagTree/pull/1671).

### FlagGems

- `release/v5.5.0` · EVAS backend, graph capture and reduction operators — [#12313](https://github.com/flagos-ai/FlagGems/pull/12313).

### FlagGems-vllm

- `release/v0.3.0` · EVAS inference backend, attention and MoE operators — [#1928](https://github.com/flagos-ai/FlagGems-vllm/pull/1928).

- [FEP-0168](../sig-compiler/0168-flagtree-device-enablement.md) — FlagTree EVAS compiler/runtime backend (`G1.3`).
- [FEP-0020](./0020-flaggems-vllm-operator-library.md) — FlagGems-vLLM fused operator library baseline.

## Implementation History

- 2026-12-03: FlagTree merged the initial EVAS backend in #1671.
- 2026-12-10: FlagGems and FlagGems-vLLM merged their initial EVAS backends in #10830 and #1593, respectively.
- 2026-12-15: FEP created as `Provisional` under `sig-operator` to track EVAS Intelligence (`EPOCH100`) backend support in FlagGems and FlagGems-vLLM.
