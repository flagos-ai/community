# FEP-0084: ggml-flagos — Out-of-Tree FlagOS Backend for llama.cpp

**Status:** `Implemented`

**Created:** 2026-07-29

**Owner:** @badle0, @kevinzs2048

**SIG:** sig-edge

**Target Version:** FlagOS 2.3

---

## Summary

**(Required)** This FEP delivers [`ggml-flagos`](https://github.com/flagos-ai/ggml-flagos), an
out-of-tree FlagOS GGML backend for unmodified upstream
[`llama.cpp`](https://github.com/ggml-org/llama.cpp) (pinned to release tag `b12828`), replacing
the deferred FlagOS 2.2 exploratory Qualcomm Hexagon PoC draft with a production-structured,
hardware-validated FlagOS 2.3 implementation across two edge/accelerator targets:

1. **SpacemiT K3 (`FlagOS:SpacemiT:0`, `riscv64`):** executes RVV 1.0 and IME2 (INT8/INT4 + FP16
   dense `Q4_0`, `vfwmadot` tiled `FLASH_ATTN_EXT` with `D=256` KV prepack) kernels on 8× A100 AI
   cores via `spine-runtime` (`libspert 0.6.3 / 0.7.2`), with X100 load-time weight repacking.
   Validated on Dense (`Qwen3-0.6B-Q4_0`, `Qwen3-4B-Q4_0`), Hybrid GDN (`Qwen3.5`), and MoE
   (`Qwen3.6-35B-A3B-Q4_0`) models.
2. **Iluvatar BI-V150 (`FlagOS:Iluvatar:0`, `ivcore11`):** dispatches 100% unmodified
   [FlagGems](https://github.com/flagos-ai/FlagGems) (`_iluvatar`) Triton kernels compiled and
   autotuned offline via [FlagTree](https://github.com/flagos-ai/FlagTree)
   `triton.compile(ASTSource)` (236 SHA-256-verified `.cubin` artifacts on `flag_gems==5.4.0`),
   linking **only** CoreX `libcuda.so` (**zero `libcublas`**, **zero `libcudart`**), paired with
   runtime `cuEvent` autotuning and hit-gated CoreX stream graph capture. Validated end-to-end on
   `Qwen3-0.6B-F16.gguf` and `Qwen3-4B-f16.gguf`.

`ggml-flagos` builds a single dynamically loaded GGML backend (`libggml-flagos.so`) and isolated
per-vendor `dlopen` plugins (`libflagos-provider-<vendor>.{so,dylib}`). Stock `llama.cpp` binaries
(`llama-bench`, `llama-completion`, `llama-perplexity`, `llama-server`, `test-backend-ops`) load it
at runtime through `GGML_BACKEND_PATH` with **zero patches to `llama.cpp`** and **zero vendor SDKs
linked into `libggml-flagos.so`**.

## Release Scope and Delivery Evidence (FlagOS 2.3)

| Component | Pinned Version / Revision |
| --- | --- |
| [`flagos-ai/ggml-flagos`](https://github.com/flagos-ai/ggml-flagos) | `main` (`f6739dd`) |
| [`ggml-org/llama.cpp`](https://github.com/ggml-org/llama.cpp) (unmodified submodule) | Release tag `b12828` |
| SpacemiT K3 runtime (`spacemit-com/spine-runtime`) | `libspert` `0.6.3` / `0.7.2` (`SONAME: libspert.so.1`) |
| SpacemiT K3 toolchain | GCC ≥ 15 (`-march=rv64gcv_zfh_zvfh_zba_zicbop_xsmtvdotii`) |
| Iluvatar BI-V150 CoreX SDK | CoreX `4.5.0` (`libcuda.so` only) |
| Iluvatar BI-V150 FlagOS compile stack | `torch==2.10.0+corex.4.5.0`, `flag_gems==5.4.0`, `flagtree==0.7.1a1+iluvatar3.6` (`triton==3.6.0`) |

## Motivation

`llama.cpp` is the dominant local-inference runtime and GGUF model ecosystem for edge AI PCs,
AI boxes, and single-card accelerators, while FlagOS provides a unified compiler and operator stack
(`FlagTree`, `FlagGems`). Historically, bringing new hardware to `llama.cpp` required maintaining a
long-lived vendor fork of `llama.cpp` or coupling vendor SDKs directly into the runtime.

`ggml-flagos` solves this by establishing a clean, out-of-tree backend boundary:

- Upstream `llama.cpp` stays completely unmodified and upgrades cleanly by bumping a single
  submodule tag.
- A shared, provider-neutral L0 core (`libggml-flagos.so`) handles GGML registration, graph plan
  caching, memory invariants, diagnostics, and `dlopen` plugin loading without linking any vendor
  SDK.
- Each hardware provider lives behind a versioned C11 plugin ABI, allowing both **FlagTree +
  FlagGems AOT `.cubin` execution** (Iluvatar BI-V150) and **native ISA / runtime execution**
  (SpacemiT K3) to share one backend infrastructure and validation discipline.

### Goals

**(Required)**

- Load `libggml-flagos.so` dynamically into unmodified, pinned `llama.cpp` (`b12828`) binaries via
  `GGML_BACKEND_PATH` with automatic `ggml-cpu` fallback for unsupported ops.
- Enforce strict plugin isolation: `libggml-flagos.so` links **zero** vendor SDKs; vendor
  libraries (`libspert`, CoreX `libcuda.so`) link exclusively into sibling `dlopen` plugins.
- Deliver full-model local inference on **Iluvatar BI-V150** powered 100% by unmodified FlagGems
  (`_iluvatar`) kernels AOT-compiled via FlagTree `triton.compile(ASTSource)` with zero `libcublas`
  dependency, verified on `test-backend-ops`, perplexity, KLD, multi-slot `llama-server`, and
  `llama-bench`.
- Deliver full-model local inference on **SpacemiT K3** across Dense (`Qwen3`), Hybrid GDN
  (`Qwen3.5`), and MoE (`Qwen3.6-35B-A3B`) models using `spine-runtime` (`0.6.3 / 0.7.2`) and
  RVV 1.0 + IME2 kernels, with automated GitHub Actions hardware CI and deep acceptance.
- Provide hardware-free host test devices (serial K3 simulator + below-plugin `PROT_NONE` mock
  CoreX driver) so core, loader, ABI, and memory-safety checks run on standard Linux and macOS CI.
- Evaluate FlagGems AOT (`spine-triton`) feasibility on SpacemiT K3 empirically and document
  actionable compiler/kernel gaps for future releases.

### Non-Goals

- Forking or patching upstream `llama.cpp`.
- Linking vendor toolchains, CUDA/CoreX BLAS libraries (`libcublas`), or Python runtimes into
  `libggml-flagos.so` or inference-time provider plugins.
- Supporting platforms beyond SpacemiT K3 and Iluvatar BI-V150 in FlagOS 2.3 (future providers
  follow the same C11 plugin boundary).
- Adopting FlagGems AOT kernels by default on SpacemiT K3 in FlagOS 2.3 (evaluated and deferred
  pending upstream `spine-triton` TCM and quantized matmul support; see Design Details).
- Multimodal vision encoders or multi-node distributed serving in FlagOS 2.3.

## Proposal

`ggml-flagos` integrates with stock `llama.cpp` (`GGML_BACKEND_DL=ON`) via `GGML_BACKEND_PATH`:

```text
Offline AOT Build (Iluvatar BI-V150)
  FlagGems (_iluvatar, unmodified) ──▶ FlagTree triton.compile(ASTSource) + autotune
                                   ──▶ manifest.json (v2, SHA-256) + 236 .cubin kernels

Runtime (Zero Python, Zero llama.cpp Patches)
  Stock llama.cpp (b12828): llama-bench / llama-completion / llama-perplexity / llama-server / test-backend-ops
        │
        ├── GGML_BACKEND_PATH=libggml-flagos.so
        │        │
        │        ▼
        │   libggml-flagos.so  (Zero Vendor SDKs)
        │   ├── FlagOS Registry (flagos_provider_v1, multi-device enumeration & routing)
        │   ├── Shared L0 Core (ggml vtables, 1-slot uid-trust plan cache, diagnostics, dlopen loader)
        │   └── Thin Vendor Adapters (SpacemiT / Iluvatar contracts & dispatch)
        │        │
        │        ╞═══════ C11 dlopen Plugin ABI Boundary ═══════╡
        │        │                                              │
        │        ▼                                              ▼
        │   libflagos-provider-spacemit.so         libflagos-provider-iluvatar.so
        │   • spine-runtime (libspert.so.1)        • CoreX Driver API (libcuda.so ONLY; 0 libcublas)
        │   • 8× A100 AI cores (RVV 1.0 + IME2)    • FlagGems AOT .cubin bundle + cuEvent autotune
        │   • 384 KiB TCM + X100 weight repack     • Hit-gated CoreX stream graph capture
        │
        └── Unsupported ops ──▶ automatic ggml-cpu fallback via ggml_backend_sched
```

Users invoke any stock `llama.cpp` tool by pointing `GGML_BACKEND_PATH` at `libggml-flagos.so`
(and `GGML_FLAGOS_KERNEL_DIR` for Iluvatar if the AOT kernel bundle is not installed in the
default sibling share directory). The backend auto-discovers sibling `libflagos-provider-*.{so,dylib}`
plugins beside itself, enumerates available devices (`FlagOS:SpacemiT:0`, `FlagOS:Iluvatar:0`),
and routes all supported graph nodes while leaving unsupported ops on `ggml-cpu`.

## Design Details

### 1. Shared L0 Runtime Core (`ggml-flagos/core/`)

Compiled into `libggml-flagos.so` with zero vendor SDK dependencies, the L0 core enforces five
invariants across all providers:

1. **Zero host dereferences on device memory:** the core never calls `memset`/`memcpy` directly on
   backend buffer memory; all clears, transfers, and workspaces go through `flagos_core_runtime_ops`
   callbacks. Verified continuously by Iluvatar's below-plugin `PROT_NONE` mock CoreX driver (any
   accidental host read/write triggers an immediate `SIGSEGV`).
2. **Independent memory capability flags:** `mmap_support`, `buffer_from_host_ptr`, and
   `accepts_host_buffers` are tracked independently rather than collapsed into one unified/discrete
   boolean.
3. **Single tensor-view address rule:** plain byte-offset tensors (`tensor_layout == 0`) resolve
   `(tensor->data - buffer_base) + offset` once in the core; custom-layout tensors (e.g., K3
   repacked IME weights) walk `view_src` to base storage and accumulate `sum(view_offs) + offset`.
4. **Fail-closed 1-slot `uid-trust` graph plan cache (`GGML_FLAGOS_PLAN`):** caches compiled
   provider execution plans per graph split without corrupting the active plan on refused graphs.
5. **Strict synchronization & teardown ordering:** `stream_synchronize` → `plan_destroy` →
   workspace free → `stream_destroy`.

### 2. Hardware Providers & Operator Coverage

| Provider | Device Name | Execution Stack | `MUL_MAT` Weight Types | Validated Model Classes |
| --- | --- | --- | --- | --- |
| **SpacemiT K3** (8× A100 AI cores) | `FlagOS:SpacemiT:0` | `spine-runtime` (`libspert` `0.6.3 / 0.7.2`) + RVV 1.0 / IME2 (INT8/INT4 + FP16 dense `Q4_0`) | `Q4_0`, `Q4_1`, `Q5_0`, `Q8_0`, `Q6_K`, `F32` (plus 3-D expert `MUL_MAT_ID` for MoE) | Dense (`Qwen3-0.6B-Q4_0`, `Qwen3-4B-Q4_0`), Hybrid GDN (`Qwen3.5`), MoE (`Qwen3.6-35B-A3B-Q4_0`) |
| **Iluvatar BI-V150** (`ivcore11`) | `FlagOS:Iluvatar:0` | CoreX Driver API (`libcuda.so` only; zero `libcublas`) + FlagGems (`_iluvatar`) AOT `.cubin` (`triton.compile` + autotune) + CoreX graph capture | `F32`, `F16`, `BF16` (`linear_kernel`, `mv_kernel`, `bmm_kernel`) | Dense FP16/BF16/F32 (`Qwen3-0.6B-F16.gguf`, `Qwen3-4B-f16.gguf`, Llama, GPT-2) |

| Op Category | SpacemiT K3 (`FlagOS:SpacemiT:0`) — 28 Ops + 5 Graphs | Iluvatar BI-V150 (`FlagOS:Iluvatar:0`) — 20 Ops (+`CONCAT` on `master`) + 4 Graphs |
| --- | --- | --- |
| **Elementwise & activations** | `ADD`, `MUL`, `SCALE`, `FILL`, `CLAMP`, `DIV`, `SWIGLU`, `SILU`, `SIGMOID`, `SOFTPLUS` | `ADD`, `MUL`, `SCALE`, `FILL`, `SWIGLU`, `SILU`, `SIGMOID`, `GELU`, `GELU_ERF`, `RELU` |
| **Normalization & softmax** | `RMS_NORM`, `L2_NORM`, `SOFT_MAX`, `SUM_ROWS` | `RMS_NORM`, `NORM` (LayerNorm), `SOFT_MAX` |
| **Positional & attention** | `ROPE`, `FLASH_ATTN_EXT` (`F16` K/V, head dim ≤ 256, IME2 `vfwmadot` 64×64 tiled prefill for `Mq ≥ 32` + `D=256` shared KV prepack) | `ROPE` (`NORMAL` & `NEOX`), `FLASH_ATTN_EXT` (`F16`/`F32` K/V `d=64, 128, 256`; `BF16` K/V `d=64, 128`; prefill on `5.4.0` + Split-K decode on `master`) |
| **Recurrent / state-space** | `SSM_CONV`, `GATED_DELTA_NET` | CPU fallback via `ggml_backend_sched` |
| **Projections & MoE** | `MUL_MAT`, `MUL_MAT_ID`, `ARGSORT` | `MUL_MAT` (100% FlagGems Triton: `linear_kernel`, `mv_kernel`, `bmm_kernel`) |
| **Tensor & indexing** | `GET_ROWS`, `SET_ROWS`, `CPY`, `CONT`, `DUP`, `CONCAT` | `GET_ROWS`, `SET_ROWS`, `CPY`, `CONT`, `DUP` (+ `CONCAT` on FlagGems `master`) |

### 3. Iluvatar BI-V150 FlagGems AOT Pipeline (Zero cuBLAS)

- `ggml-flagos/providers/iluvatar/tools/compile_kernels.py` compiles unmodified
  `flag_gems.runtime.backend._iluvatar` and `flag_gems.fused.*` Triton kernels offline via
  `triton.compile(ASTSource)` into `manifest.json` (`schema_version: 2`) and SHA-256-verified
  `.cubin` modules (236 kernels on `flag_gems==5.4.0`).
- Supports `--autotune-mode offline` (offline benchmarking winner selection) and
  `--autotune-mode multi-config --autotune-top-k 3` (emits top-K `.cubin` candidates per shape
  bucket for runtime `cuEvent` tie-breaking via `GGML_FLAGOS_AUTOTUNE=on` and persistent cache
  `GGML_FLAGOS_AUTOTUNE_CACHE`).
- At runtime, `libflagos-provider-iluvatar.so` links **only `libcuda.so`** (verified by
  `readelf -d` and `ldd`: zero `libcublas`, zero `libcudart`, zero Python) and captures repeated
  decode graphs via CoreX stream graph capture (`GGML_FLAGOS_GRAPH_CAPTURE=auto`).

### 4. SpacemiT K3 Native Execution & FlagGems AOT Investigation

- On K3, `libflagos-provider-spacemit.so` executes quantized `MUL_MAT`/`MUL_MAT_ID` and tiled
  `FLASH_ATTN_EXT` (`vfwmadot`, `16×32×8` FP16×FP16→FP32, `Mq ≥ 32`) inside each AI core's
  `384 KiB` on-chip TCM via persistent `spert::Stream` launches (`Grid{8}`), with load-time weight
  repacking offloaded to `spine-runtime`'s `spacemit-k3-x100` backend.
- **Empirical FlagGems AOT Investigation (`spine-triton`, `triton==3.6.0+spacemit.b1`,
  `FlagGems @ 24c288c6`; full report in
  [`docs/spacemit-flaggems-aot-investigation.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/docs/spacemit-flaggems-aot-investigation.md)):**
  we also built and measured a zero-Python AOT prototype on K3:
  - **Feasibility proven:** 27/29 unmodified FlagGems kernels compiled offline into ~9 KB `riscv64`
    `.so` artifacts (zero `libpython`, zero `libSpineTritonRuntime`); direct in-launch reuse of
    the live `spert::Context*` saved `7.18–7.77 us/step`; 1,000-iteration TCM coexistence stress
    passed with 0 errors and 0 `/dev/tcm` leaks; 120/120 Tier-1 `test-backend-ops` cases passed.
  - **Why native RVV/IME2 remains default on K3 in 2.3:** pointwise ops represent only `2.5%–2.8%`
    of LLM graph time (`Qwen3-0.6B-Q4_0`), while native RVV/IME2 remains `4.2×–11.9×` faster on
    quantized matmul and FlashAttention due to five concrete upstream gaps reported back to
    `spine-triton`/FlagGems: (1) `b0 → b1` TCM allocation regression lowering scratch buffers to
    glibc `@malloc` instead of `spine_thread_tcm_malloc`, (2) lack of quantized `Q4_0`/`Q8_0`
    matmul and `[KV, Hkv, D]` layout-native FlashAttention, (3) `BLOCK_SIZE=512, NUM_CTAS=8`
    prologue overhead on small decode tensors, (4) missing `libdevice.hypot` symbol in
    `spine-triton b1`, and (5) `CLAMP(NaN)` edge-case semantics.

### 5. Runtime Configuration Switches

| Variable | Scope | Effect |
| --- | --- | --- |
| `GGML_BACKEND_PATH` | Core | Path to `libggml-flagos.so` for stock `llama.cpp` dynamic loading |
| `GGML_FLAGOS_DISABLE_OPS` | Core | Comma-separated op names forced to `ggml-cpu` fallback |
| `GGML_FLAGOS_PLAN` | Core | `uid-trust` (default) \| `none` 1-slot graph plan cache |
| `GGML_FLAGOS_STATS` / `GGML_FLAGOS_OP_STATS` | Core | Emit per-graph / per-op JSON execution counters at exit |
| `GGML_FLAGOS_KERNEL_DIR` | Iluvatar | Root directory of compiled `manifest.json` (`schema_version: 2`) + `.cubin` bundle |
| `GGML_FLAGOS_AUTOTUNE` / `GGML_FLAGOS_AUTOTUNE_CACHE` | Iluvatar | Runtime `cuEvent` multi-config autotuner (`auto`/`on`/`off`) and winner cache path |
| `GGML_FLAGOS_GRAPH_CAPTURE` | Iluvatar | CoreX stream graph capture mode (`auto`, `on`, `off`) |

## Packaging

**(Required)**

**Supported vendors:** SpacemiT (K3 / A100 AI cores, `riscv64`), Iluvatar (BI-V150 / `ivcore11`, CoreX `4.5.0`)

**Can this feature be packaged as a wheel (`.whl`)?**
- **No.** `ggml-flagos` is a native C/C++ out-of-tree GGML dynamic backend (`libggml-flagos.so` +
  sibling `libflagos-provider-<vendor>.{so,dylib}` plugins) loaded directly by stock C++ `llama.cpp`
  executables via `GGML_BACKEND_PATH`. It is built and installed from source using CMake and Ninja
  (with offline Python/FlagTree/FlagGems compilation used only at AOT bundle build time for
  Iluvatar).

### Build & Install Artifacts

**1. SpacemiT K3 (`riscv64` — GCC ≥ 15 with IME2, `spine-runtime` `0.6.3` / `0.7.2`):**

```bash
git clone --recurse-submodules https://github.com/flagos-ai/ggml-flagos.git
cd ggml-flagos

cmake -S . -B build-spacemit -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_FLAGOS_SPACEMIT=ON -DGGML_FLAGOS_ILUVATAR=OFF \
  -DFLAGOS_SPACEMIT_SPERT_DIR="$HOME/spine-runtime"
cmake --build build-spacemit --target \
  ggml-flagos flagos-provider-spacemit \
  flagos-check-provider flagos-check-target \
  flagos-check-registry flagos-check-core flagos-check-spacemit \
  test-backend-ops llama-bench llama-completion llama-perplexity llama-server

# Install backend, sibling plugin, and public headers
cmake --install build-spacemit/ggml-flagos --prefix /path/to/prefix
```

**2. Iluvatar BI-V150 (`ivcore11` — CoreX `4.5.0`, FlagOS `iluvatar-corex4.5.0` Python stack):**

```bash
# Step A: Compile & autotune the FlagGems (_iluvatar) AOT .cubin kernel bundle
unset PYTHONPATH && source /opt/flagos-venv/bin/activate && export PYTHONPATH=/opt/flagtree
python ggml-flagos/providers/iluvatar/tools/compile_kernels.py \
  --autotune-mode offline \
  --out-dir "$HOME/flagos-iluvatar-kernels" --verify

# Step B: Build ggml-flagos + Iluvatar plugin (links libcuda.so only)
cmake -S . -B build-iluvatar -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=OFF -DGGML_NATIVE=OFF \
  -DGGML_FLAGOS_SPACEMIT=OFF -DGGML_FLAGOS_ILUVATAR=ON
cmake --build build-iluvatar --target \
  ggml-flagos flagos-provider-iluvatar \
  flagos-check-provider flagos-check-target \
  flagos-check-registry flagos-check-core flagos-check-iluvatar \
  test-backend-ops llama-bench llama-completion llama-perplexity llama-server

# Install backend + plugin (place AOT bundle at <prefix>/share/ggml/flagos/iluvatar/ivcore11/)
cmake --install build-iluvatar/ggml-flagos --prefix /path/to/prefix
```

**3. Host-test mode (Linux / macOS, no accelerator hardware required):**

```bash
cmake -S . -B build-host -DCMAKE_BUILD_TYPE=Release \
  -DGGML_FLAGOS_SPACEMIT=ON  -DFLAGOS_SPACEMIT_HOST_TEST_DEVICE=ON \
  -DGGML_FLAGOS_ILUVATAR=ON  -DFLAGOS_ILUVATAR_HOST_TEST_DEVICE=ON
cmake --build build-host -j --target \
  ggml-flagos flagos-checks test-backend-ops llama-bench
```

CI workflows are defined in
[`.github/workflows/ci.yml`](https://github.com/flagos-ai/ggml-flagos/blob/main/.github/workflows/ci.yml)
and
[`.github/workflows/spacemit-acceptance.yml`](https://github.com/flagos-ai/ggml-flagos/blob/main/.github/workflows/spacemit-acceptance.yml).

## Test Plan

**(Required)** `ggml-flagos` uses a four-tier verification pyramid (inventoried in
[`TESTING.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/TESTING.md)):

### Feature 1: Shared L0 Core, Plugin ABI Boundary, and Hardware-Free Host CI

- **Test commands:**
  ```bash
  ctest --test-dir build-host -L flagos --output-on-failure
  GGML_BACKEND_PATH="$PWD/build-host/bin/libggml-flagos.so" ./build-host/bin/llama-bench --list-devices
  GGML_BACKEND_PATH="$PWD/build-host/bin/libggml-flagos.so" ./build-host/bin/test-backend-ops test -b FlagOS:SpacemiT:0 -o ADD
  GGML_BACKEND_PATH="$PWD/build-host/bin/libggml-flagos.so" ./build-host/bin/test-backend-ops test -b FlagOS:Iluvatar:0 -o ADD
  ```
- **Expected results:** All unit suites (`flagos-check-{provider,target,registry,core,spacemit,iluvatar}`)
  pass on both `ubuntu-latest` and `macos-latest`; `PROT_NONE` mock CoreX driver catches zero host
  memory dereferences; stock `llama-bench --list-devices` enumerates both simulated devices;
  `test-backend-ops` passes `ADD` on both devices.

### Feature 2: Iluvatar BI-V150 FlagGems AOT Backend (Zero cuBLAS)

- **Test commands:**
  ```bash
  python3 ggml-flagos/providers/iluvatar/tools/iluvatar_check.py \
    --build-dir build-iluvatar \
    --kernel-dir "$HOME/flagos-iluvatar-kernels" \
    --model /path/to/Qwen3-0.6B-F16.gguf \
    --ppl-text /path/to/wikitext-2-raw/wiki.test.raw \
    --compare-graph-capture
  ```
  (Repeated for `/path/to/Qwen3-4B-f16.gguf`.)
- **Expected results:**
  - `readelf -d` / `ldd` link hygiene passes: `libggml-flagos.so` links zero vendor SDKs;
    `libflagos-provider-iluvatar.so` links **only `libcuda.so`** (zero `libcublas`, zero
    `libcudart`, including transitive dependencies).
  - `test-backend-ops` passes **2,700 / 2,700** cases across 20 FlagGems ops and 4 chained
    Transformer graphs (`RMS_NORM_MUL_ADD`, `ADD_RMS_NORM`, `RMS_NORM_MUL_ROPE`, `ROPE_SET_ROWS`).
  - Per-model acceptance passes **19 / 19** checks: byte-identical greedy output vs CPU across
    `-fa on/auto/off` (`splits=[2]`), PPL delta within `±1%` of CPU, mean KLD `< 0.01`, clean
    `GGML_FLAGOS_DISABLE_OPS=FLASH_ATTN_EXT` fallback, and 4-slot `llama-server --cache-reuse`
    multi-turn parity.

### Feature 3: SpacemiT K3 Provider (`spine-runtime 0.6.3 / 0.7.2` + RVV 1.0 / IME2)

- **Test commands:**
  ```bash
  # Quick hardware CI (ABI, X100 repack, all 28 ops + 5 graphs in native & reference modes)
  python3 ggml-flagos/providers/spacemit/tools/spacemit_check.py \
    --quick --build-dir build-spacemit

  # Full 63-check deep acceptance (model E2E, Q8_0 KV, 4-slot llama-server, PPL, KLD, llama-bench)
  python3 ggml-flagos/providers/spacemit/tools/spacemit_check.py \
    --build-dir build-spacemit \
    --model /path/to/Qwen3-0.6B-Q4_0.gguf \
    --ppl-text /path/to/ppl.txt
  ```
  (Repeated for `Qwen3-4B-Q4_0.gguf` automatically on push to `main` via
  `spacemit-acceptance.yml`.)
- **Expected results:**
  - `test-backend-ops support` matches the exact 28-op contract (**4,727** claimed cases passed in
    both native RVV/IME2 and `GGML_FLAGOS_KERNEL_VARIANTS=0` reference modes, including **2,260 /
    2,260** `FLASH_ATTN_EXT` cases; 20,378 unclaimed cases cleanly rejected).
  - All **63 / 63** acceptance checks pass with 1 graph split per token, PPL within `±1%` of CPU,
    KLD parity across batch sizes, and 4-slot `llama-server` reuse parity.

---

## Verified Hardware Results (FlagOS 2.3)

### 1. Iluvatar BI-V150 (`ivcore11`, CoreX `4.5.0`, `flag_gems==5.4.0`, `flagtree==0.7.1a1+iluvatar3.6`)

- **AOT bundle:** 236 SHA-256-verified FlagGems `.cubin` kernels (`manifest.json` v2), **zero
  `libcublas`**, **zero `libcudart`**.
- **Operator suite (`test-backend-ops`):** **2,700 / 2,700 PASS** (20 ops + 4 Transformer graphs).
- **End-to-end model acceptance (`iluvatar_check.py`, `-fa on/auto/off` byte-identical greedy
  parity to CPU, `splits=[2]`, 4-slot `llama-server --cache-reuse` PASS):**

| Model | Acceptance Checks | PPL vs CPU (`-fa on` / `-fa auto`) | Mean KLD (`512-tok` / `-ub 1`) | `llama-bench` (`pp128` / `tg128`) | Graph Capture Gain (`tg128`) |
| --- | :---: | :---: | :---: | :---: | :---: |
| `Qwen3-0.6B-F16.gguf` | **19 / 19 PASS** | `-0.01%` (`21.7293` vs `21.7321`) / `-0.06%` | `0.000908` / `0.000000` | **`2,579.31 t/s`** / **`104.71 t/s`** | **`1.12×`** (vs `93.78 t/s`) |
| `Qwen3-4B-f16.gguf` | **19 / 19 PASS** | `-0.14%` (`14.6373` vs `14.6579`) / `-0.07%` | `0.000075` / `0.000001` | **`473.11 t/s`** / **`32.64 t/s`** | **`1.05×`** (vs `31.16 t/s`) |

### 2. SpacemiT K3 (8× A100 AI Cores, RVV 1024-bit + IME2, `spine-runtime 0.6.3 / 0.7.2`)

- **Operator suite (`test-backend-ops`):** **4,727 / 4,727 PASS** across 28 ops + 5 multi-op
  graphs in both native and reference modes (`2,260 / 2,260` `FLASH_ATTN_EXT`; real K3 IME2
  `vfwmadot` max NMSE `9.18e-08`, worst row `6.93e-07`).
- **Automated Hardware CI:** Host CI (`ubuntu-latest` + `macos-latest`), K3 Quick CI, and K3 Deep
  Acceptance (`Qwen3-0.6B-Q4_0` + `Qwen3-4B-Q4_0`, 63 checks each) passing in GitHub Actions.
- **3-Model Throughput & Accuracy (`llama-bench`, 4-round rotated A/B with IME2 `vfwmadot` tiled
  `FLASH_ATTN_EXT`; 8-chunk WikiText-2 KLD vs verified 1-thread `b12828` CPU reference):**

| Model (`Q4_0`) | `pp128` (`d=0`) | `pp512` / `pp501` (`d=0`) | `pp128@d4096` | `pp512@d4096` | Decode (`d=0`) | Decode (`d=4096`) | 8-Chunk Mean KLD (vs Vendor Fork) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Qwen3-0.6B-Q4_0` | **`1,048 t/s`** (`+5.0%`) | **`889 t/s`** (`+14.7%`) | **`195.4 t/s`** (`+52.8%`) | **`189.9 t/s`** (`+53.6%`) | `58.8 t/s` (`tg32`) | `20.6 t/s` (`tg32`) | **`0.002866`** (`4.3×` lower vs `0.012203`) |
| `Qwen3-4B-Q4_0` | **`226 t/s`** (`+3.0%`) | **`230 t/s`** (`+11.1%`) | **`66.7 t/s`** (`+46.4%`) | **`66.6 t/s`** (`+48.1%`) | `11.2 t/s` (`tg32`) | `7.73 t/s` (`tg32`) | **`0.001706`** (`2.5×` lower vs `0.004372`) |
| `Qwen3.6-35B-A3B-Q4_0` (MoE) | `100.2 t/s` | **`123.6 t/s`** (`pp501`, `+1.8%`) | **`91.2 t/s`** (`+31.2%`) | **`108.9 t/s`** (`+41.1%`) | `10.14 t/s` (`tg64`) | `9.47 t/s` (`tg32`) | **`0.006847`** (`3.5×` lower vs `0.024451`) |

*(Percentages in prefill columns show the gain from adding IME2 `vfwmadot` tiled `FLASH_ATTN_EXT`
with `D=256` shared KV prepack; at `pp32@d4096`, the `th=32` threshold adds a further `+14.9%` to
`+19.0%` across all three models. Relative to `spacemit-com/llama.cpp`, `ggml-flagos` achieves
`+8.9%` to `+10.6%` faster `d=0` decode, `+16.0%` to `+77.4%` faster `d=4096` decode, `3×–12×`
faster medium-prompt `d=4096` prefill (`pp8`/`pp26`), and `2.5×–4.3×` lower mean KLD while running
against unmodified upstream `llama.cpp b12828`.)*

## Related PRs

- [x] [`flagos-ai/ggml-flagos@c824f9e`](https://github.com/flagos-ai/ggml-flagos/commit/c824f9e) —
  Initial out-of-tree `ggml-flagos` backend with shared L0 core, C11 `dlopen` plugin ABI, SpacemiT
  K3 provider (RVV 1.0 + IME2 + `vfwmadot` FlashAttention), and Iluvatar BI-V150 provider
- [x] [`flagos-ai/ggml-flagos@5cd912e`](https://github.com/flagos-ai/ggml-flagos/commit/5cd912e) —
  Light/dark English & Chinese architecture diagrams in `README.md` / `README_cn.md`
- [x] [`flagos-ai/ggml-flagos@8efcd72`](https://github.com/flagos-ai/ggml-flagos/commit/8efcd72) —
  Automated SpacemiT K3 deep acceptance workflow on push to `main`
- [x] [`flagos-ai/ggml-flagos@97c3781`](https://github.com/flagos-ai/ggml-flagos/commit/97c3781) —
  `spine-runtime 0.7.2` compatibility with version-agnostic CI discovery
- [x] [`flagos-ai/ggml-flagos@5848039`](https://github.com/flagos-ai/ggml-flagos/commit/5848039) —
  Iluvatar BI-V150 100% FlagGems AOT (`triton.compile` + autotune) execution and complete removal
  of `libcublas`
- [x] [`flagos-ai/ggml-flagos@f6739dd`](https://github.com/flagos-ai/ggml-flagos/commit/f6739dd) —
  SpacemiT K3 FlagGems AOT (`spine-triton`) vs. native RVV/IME2 investigation report
  (`docs/spacemit-flaggems-aot-investigation.md`)

## References

- [`flagos-ai/ggml-flagos`](https://github.com/flagos-ai/ggml-flagos)
- [`docs/spacemit-flaggems-aot-investigation.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/docs/spacemit-flaggems-aot-investigation.md)
- [`ggml-org/llama.cpp` (`b12828`)](https://github.com/ggml-org/llama.cpp/releases/tag/b12828)
- [`flagos-ai/FlagTree`](https://github.com/flagos-ai/FlagTree)
- [`flagos-ai/FlagGems`](https://github.com/flagos-ai/FlagGems)
- [`spacemit-com/spine-runtime`](https://github.com/spacemit-com/spine-runtime)
- [FlagOS `iluvatar-corex4.5.0` Runtime Release Info](https://flagos-ai.github.io/release-info/runtime/iluvatar-corex4.5.0/)

## Implementation History

- 2026-07-29: Initial exploratory draft targeting a Qualcomm Hexagon PoC.
- 2026-08-24: Owner recommended postponing to FlagOS 2.3 due to framework/code maturity.
- 2026-09-17: Status set to `Deferred` from FlagOS 2.2; retained as a FlagOS 2.3 candidate.
- 2026-12-04: Published [`flagos-ai/ggml-flagos`](https://github.com/flagos-ai/ggml-flagos)
  (`c824f9e`, `8efcd72`) against unmodified `llama.cpp b12828` with shared L0 core, SpacemiT K3
  (RVV 1.0 + IME2 + `vfwmadot` FlashAttention), Iluvatar BI-V150, host-test CI, and automated K3
  63-check deep acceptance.
- 2026-12-06: Added `spine-runtime 0.7.2` compatibility and version-agnostic CI discovery
  (`97c3781`).
- 2026-12-07: Landed 100% FlagGems AOT (`triton.compile` + autotune) and complete `libcublas`
  removal on Iluvatar BI-V150 (`5848039`), passing 2,700/2,700 `test-backend-ops` and 19/19
  end-to-end acceptance on both `Qwen3-0.6B-F16.gguf` and `Qwen3-4B-f16.gguf`; published the
  SpacemiT K3 FlagGems AOT investigation report (`f6739dd`); updated FEP-0084 to `Implemented` for
  FlagOS 2.3.
