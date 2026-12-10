# FEP-0084: ggml-flagos — Out-of-Tree FlagOS Backend for llama.cpp

**Status:** `Implemented`

**Created:** 2026-07-29

**Owner:** @badle0, @kevinzs2048

**SIG:** sig-edge

**Target Version:** FlagOS 2.3

---

## Summary

**(Required)** [`ggml-flagos`](https://github.com/flagos-ai/ggml-flagos) is an out-of-tree FlagOS
backend for unmodified upstream [`llama.cpp`](https://github.com/ggml-org/llama.cpp) (pinned at
`b12828`), replacing the deferred FlagOS 2.2 exploratory Hexagon draft with a hardware-validated
FlagOS 2.3 implementation on two targets:

- **SpacemiT K3 (`FlagOS:SpacemiT:0`, `riscv64`):** `spine-runtime` (`libspert 0.6.3 / 0.7.2`) +
  RVV 1.0 / IME2 kernels (`vfwmadot` tiled FlashAttention, X100 weight repack). Supports Dense
  (`Qwen3`), Hybrid GDN (`Qwen3.5`), and MoE (`Qwen3.6-35B-A3B`) `Q4_0` models.
- **Iluvatar BI-V150 (`FlagOS:Iluvatar:0`, `ivcore11`):** 100% unmodified
  [FlagGems](https://github.com/flagos-ai/FlagGems) (`_iluvatar`, `5.4.0`) kernels AOT-compiled via
  [FlagTree](https://github.com/flagos-ai/FlagTree) `triton.compile(ASTSource)` (236 `.cubin`
  kernels) + CoreX stream graph capture, linking **only** `libcuda.so` (**zero `libcublas`**,
  **zero `libcudart`**). Supports Dense FP16/BF16/F32 models (`Qwen3-0.6B-F16`, `Qwen3-4B-f16`).

Stock `llama.cpp` binaries (`llama-bench`, `llama-completion`, `llama-perplexity`, `llama-server`,
`test-backend-ops`) load `libggml-flagos.so` at runtime via `GGML_BACKEND_PATH` with **zero patches
to `llama.cpp`** and **zero vendor SDKs linked into `libggml-flagos.so`**.

## Motivation

Maintaining a separate `llama.cpp` fork per chip is costly and lags upstream model support.
`ggml-flagos` keeps `llama.cpp` unmodified while isolating each hardware stack behind a C11
`dlopen` plugin boundary, so both FlagTree/FlagGems AOT GPU backends and native edge RISC-V
backends share one backend loader, test discipline, and automatic CPU fallback.

### Goals

**(Required)**

- Load `libggml-flagos.so` into unmodified `llama.cpp` (`b12828`) via `GGML_BACKEND_PATH`, with
  automatic `ggml-cpu` fallback for unsupported ops.
- Keep `libggml-flagos.so` free of vendor SDK dependencies; isolate vendor libraries (`libspert`,
  CoreX `libcuda.so`) strictly inside sibling `dlopen` plugins.
- Pass operator, perplexity/KLD parity, multi-slot `llama-server`, and `llama-bench` verification
  on both **SpacemiT K3** and **Iluvatar BI-V150** (with zero `libcublas` on BI-V150).
- Support hardware-free Linux/macOS host CI via simulated K3 and `PROT_NONE` mock CoreX devices.

### Non-Goals

- Patching or forking upstream `llama.cpp`.
- Supporting hardware outside SpacemiT K3 and Iluvatar BI-V150 in FlagOS 2.3.
- Enabling FlagGems AOT (`spine-triton`) by default on SpacemiT K3 in FlagOS 2.3 (evaluated
  end-to-end and kept native RVV/IME2 for now; see
  [`docs/spacemit-flaggems-aot-investigation.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/docs/spacemit-flaggems-aot-investigation.md)).

## Proposal

```text
Stock llama.cpp (b12828, unmodified)
  └─ GGML_BACKEND_PATH=libggml-flagos.so  (shared L0 core, ZERO vendor SDKs)
       ├─ dlopen ──▶ libflagos-provider-spacemit.so  (libspert + RVV 1.0 / IME2 on K3 A100 cores)
       ├─ dlopen ──▶ libflagos-provider-iluvatar.so  (libcuda.so ONLY + FlagGems AOT .cubin + Graph Capture)
       └─ unsupported ops ──▶ automatic ggml-cpu fallback
```

| Target | Device Name | Execution Stack | Supported `MUL_MAT` Types | Validated Models |
| --- | --- | --- | --- | --- |
| **SpacemiT K3** | `FlagOS:SpacemiT:0` | `libspert` (`0.6.3 / 0.7.2`) + RVV 1.0 / IME2 | `Q4_0`, `Q4_1`, `Q5_0`, `Q8_0`, `Q6_K`, `F32`, `MUL_MAT_ID` | `Qwen3-0.6B-Q4_0`, `Qwen3-4B-Q4_0`, `Qwen3.5`, `Qwen3.6-35B-A3B-Q4_0` |
| **Iluvatar BI-V150** | `FlagOS:Iluvatar:0` | `libcuda.so` only + FlagGems AOT `.cubin` + Graph Capture | `F32`, `F16`, `BF16` (`linear` / `mv` / `bmm`) | `Qwen3-0.6B-F16.gguf`, `Qwen3-4B-f16.gguf` |

*Note on K3 kernel route:* We evaluated offline FlagGems AOT (`spine-triton`, `triton==3.6.0+spacemit.b1`)
on K3 — 27/29 unmodified FlagGems kernels compiled cleanly with zero Python and passed 120/120
Tier-1 ops, but native RVV/IME2 remains `4.2×–11.9×` faster on quantized matmul and FlashAttention
pending upstream `spine-triton` TCM and quantized kernel support (full report in
[`docs/spacemit-flaggems-aot-investigation.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/docs/spacemit-flaggems-aot-investigation.md)).
For L0 core invariants and full runtime switches, see
[`README.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/README.md) and
[`ggml-flagos/core/README.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/ggml-flagos/core/README.md).

## Packaging

**(Required)**

**Supported vendors:** SpacemiT (K3, `riscv64`), Iluvatar (BI-V150 / `ivcore11`, CoreX `4.5.0`)

**Can this feature be packaged as a wheel (`.whl`)?**
- **No.** `ggml-flagos` produces native C/C++ shared libraries (`libggml-flagos.so` and
  `libflagos-provider-<vendor>.so`) loaded directly by `llama.cpp` binaries via `GGML_BACKEND_PATH`.
  It is built and installed from source via CMake/Ninja (`cmake --install`).

### Pinned Versions

| Component | Version / Commit |
| --- | --- |
| [`flagos-ai/ggml-flagos`](https://github.com/flagos-ai/ggml-flagos) | `main` (`f6739dd`) |
| `llama.cpp` submodule (unmodified) | Tag `b12828` |
| SpacemiT K3 | GCC ≥ 15 (IME2), `spine-runtime` (`libspert`) `0.6.3` / `0.7.2` |
| Iluvatar BI-V150 | CoreX `4.5.0`, `torch==2.10.0+corex.4.5.0`, `flag_gems==5.4.0`, `flagtree==0.7.1a1+iluvatar3.6` (`triton==3.6.0`) |

### Build Commands

```bash
git clone --recurse-submodules https://github.com/flagos-ai/ggml-flagos.git
cd ggml-flagos
```

**1. SpacemiT K3 (`riscv64`):**
```bash
cmake -S . -B build-spacemit -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_FLAGOS_SPACEMIT=ON -DGGML_FLAGOS_ILUVATAR=OFF \
  -DFLAGOS_SPACEMIT_SPERT_DIR="$HOME/spine-runtime"
cmake --build build-spacemit --target \
  ggml-flagos flagos-provider-spacemit \
  flagos-check-provider flagos-check-target \
  flagos-check-registry flagos-check-core flagos-check-spacemit \
  test-backend-ops llama-bench llama-completion llama-perplexity llama-server
```

**2. Iluvatar BI-V150 (`ivcore11`):**
```bash
# Step A: Compile & autotune offline FlagGems AOT .cubin bundle (236 kernels on flag_gems==5.4.0)
unset PYTHONPATH && source /opt/flagos-venv/bin/activate && export PYTHONPATH=/opt/flagtree
python ggml-flagos/providers/iluvatar/tools/compile_kernels.py \
  --autotune-mode offline --out-dir "$HOME/flagos-iluvatar-kernels" --verify

# Step B: Build ggml-flagos + Iluvatar plugin (links libcuda.so only)
cmake -S . -B build-iluvatar -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=OFF -DGGML_NATIVE=OFF \
  -DGGML_FLAGOS_SPACEMIT=OFF -DGGML_FLAGOS_ILUVATAR=ON
cmake --build build-iluvatar --target \
  ggml-flagos flagos-provider-iluvatar \
  flagos-check-provider flagos-check-target \
  flagos-check-registry flagos-check-core flagos-check-iluvatar \
  test-backend-ops llama-bench llama-completion llama-perplexity llama-server
```

**3. Host-only build (Linux / macOS, no hardware):**
```bash
cmake -S . -B build-host -DCMAKE_BUILD_TYPE=Release \
  -DGGML_FLAGOS_SPACEMIT=ON  -DFLAGOS_SPACEMIT_HOST_TEST_DEVICE=ON \
  -DGGML_FLAGOS_ILUVATAR=ON  -DFLAGOS_ILUVATAR_HOST_TEST_DEVICE=ON
cmake --build build-host -j --target \
  ggml-flagos flagos-checks test-backend-ops llama-bench
```

*(Optional install: `cmake --install <build-dir>/ggml-flagos --prefix /path/to/prefix`.)*

## Test Plan

**(Required)** Each target has a quick smoke check and a single automated acceptance script (zero
external Python dependencies; full inventory in
[`TESTING.md`](https://github.com/flagos-ai/ggml-flagos/blob/main/TESTING.md)).

### 1. Host Verification (No Hardware — Linux / macOS)

- **Test commands:**
  ```bash
  ctest --test-dir build-host -L flagos --output-on-failure
  GGML_BACKEND_PATH="$PWD/build-host/bin/libggml-flagos.so" ./build-host/bin/llama-bench --list-devices
  GGML_BACKEND_PATH="$PWD/build-host/bin/libggml-flagos.so" ./build-host/bin/test-backend-ops test -b FlagOS:SpacemiT:0 -o ADD
  GGML_BACKEND_PATH="$PWD/build-host/bin/libggml-flagos.so" ./build-host/bin/test-backend-ops test -b FlagOS:Iluvatar:0 -o ADD
  ```
- **Expected results:**
  - All CTest `flagos-check-*` tests pass (`PROT_NONE` mock GPU catches zero invalid host reads).
  - `llama-bench --list-devices` lists both `FlagOS:SpacemiT:0` and `FlagOS:Iluvatar:0`.
  - Both `test-backend-ops -o ADD` runs pass.

### 2. SpacemiT K3 Hardware Verification

> **Model-format note for QA:** Use pure `Q4_0` models (`Qwen3-0.6B-Q4_0.gguf`,
> `Qwen3-4B-Q4_0.gguf`) for full-offload acceptance. Mixed `Q4_K_M`/`Q5_K_M` files fall back `q4_K`
> weights to CPU (numerically correct, but causes expected graph splits).

- **Quick smoke (~25 min, no model required):**
  ```bash
  python3 ggml-flagos/providers/spacemit/tools/spacemit_check.py \
    --quick --build-dir build-spacemit
  ```
- **Full end-to-end acceptance (63 checks per model):**
  ```bash
  python3 ggml-flagos/providers/spacemit/tools/spacemit_check.py \
    --build-dir build-spacemit \
    --model /path/to/Qwen3-0.6B-Q4_0.gguf \
    --ppl-text /path/to/wiki.test.raw
  ```
  *(Repeat with `Qwen3-4B-Q4_0.gguf`.)*
- **Expected results:**
  - `test-backend-ops` passes **4,727 / 4,727** claimed cases across 28 ops + 5 graphs in both
    native RVV/IME2 and reference modes (including `2,260 / 2,260` `FLASH_ATTN_EXT`).
  - Acceptance summary prints all **63 / 63** checks passed: 1 split/token, greedy parity, PPL
    within `±1%` of CPU, KLD within threshold, 4-slot `llama-server` parity, and `llama-bench`
    throughput report.

### 3. Iluvatar BI-V150 Hardware Verification

- **Quick device & operator smoke:**
  ```bash
  export GGML_BACKEND_PATH="$PWD/build-iluvatar/bin/libggml-flagos.so"
  export GGML_FLAGOS_KERNEL_DIR="$HOME/flagos-iluvatar-kernels"
  ./build-iluvatar/bin/llama-bench --list-devices
  ./build-iluvatar/bin/test-backend-ops test -b FlagOS:Iluvatar:0
  ```
- **Full end-to-end acceptance (19 checks per model):**
  ```bash
  python3 ggml-flagos/providers/iluvatar/tools/iluvatar_check.py \
    --build-dir build-iluvatar \
    --kernel-dir "$HOME/flagos-iluvatar-kernels" \
    --model /path/to/Qwen3-0.6B-F16.gguf \
    --ppl-text /path/to/wiki.test.raw \
    --compare-graph-capture
  ```
  *(Repeat with `Qwen3-4B-f16.gguf`.)*
- **Expected results:**
  - Link hygiene passes: `libggml-flagos.so` links zero vendor SDKs;
    `libflagos-provider-iluvatar.so` links **only `libcuda.so`** (zero `libcublas`, zero
    `libcudart`).
  - `test-backend-ops` passes **2,700 / 2,700** cases across 20 FlagGems ops + 4 Transformer graphs.
  - Acceptance summary prints **`19/19 checks passed`**: exact greedy text parity with CPU across
    `-fa on/auto/off` (`splits=[2]`), PPL delta within `±1%`, mean KLD `< 0.01`, clean
    `FLASH_ATTN_EXT` fallback, 4-slot `llama-server --cache-reuse` parity, and `llama-bench`
    graph-capture speedup.

### Reference Verified Results (FlagOS 2.3)

**Iluvatar BI-V150** (`CoreX 4.5.0`, `flag_gems==5.4.0`, 100% FlagGems AOT, zero `libcublas`):

| Model | Acceptance | `test-backend-ops` | PPL vs CPU (`-fa on` / `auto`) | Mean KLD (`512` / `-ub 1`) | `pp128` / `tg128` | Graph Capture (`tg128`) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Qwen3-0.6B-F16.gguf` | **19/19 PASS** | **2,700 / 2,700** | `-0.01%` / `-0.06%` | `0.000908` / `0.000000` | **`2,579.31`** / **`104.71 t/s`** | **`1.12×`** (vs `93.78`) |
| `Qwen3-4B-f16.gguf` | **19/19 PASS** | **2,700 / 2,700** | `-0.14%` / `-0.07%` | `0.000075` / `0.000001` | **`473.11`** / **`32.64 t/s`** | **`1.05×`** (vs `31.16`) |

**SpacemiT K3** (8× A100 AI cores, `libspert 0.6.3 / 0.7.2`, RVV 1.0 + IME2 `vfwmadot` FlashAttention; **4,727 / 4,727** `test-backend-ops`, **63/63** CI deep acceptance):

| Model (`Q4_0`) | `pp128` / `pp512` (`d=0`) | `pp128` / `pp512` (`d=4096`) | Decode (`d=0` / `d=4096`) | 8-Chunk Mean KLD (vs Vendor Fork) |
| --- | :---: | :---: | :---: | :---: |
| `Qwen3-0.6B-Q4_0` | **`1,048`** / **`889 t/s`** | **`195.4`** / **`189.9 t/s`** (`+53%`) | `58.8` / `20.6 t/s` (`tg32`) | **`0.002866`** (`4.3×` lower) |
| `Qwen3-4B-Q4_0` | **`226`** / **`230 t/s`** | **`66.7`** / **`66.6 t/s`** (`+48%`) | `11.2` / `7.73 t/s` (`tg32`) | **`0.001706`** (`2.5×` lower) |
| `Qwen3.6-35B-A3B-Q4_0` | `100.2` / **`123.6 t/s`** (`pp501`) | **`91.2`** / **`108.9 t/s`** (`+41%`) | `10.14` (`tg64`) / `9.47 t/s` | **`0.006847`** (`3.5×` lower) |

*(IME2 `vfwmadot` FlashAttention delivers `+31%` to `+54%` faster long-context prefill; overall K3
decode leads `spacemit-com/llama.cpp` by `+9%` to `+77%` with `2.5×–4.3×` lower KLD on unmodified
`llama.cpp b12828`.)*

## Related PRs

- [x] [`flagos-ai/ggml-flagos@c824f9e`](https://github.com/flagos-ai/ggml-flagos/commit/c824f9e) — Initial `ggml-flagos` backend (shared L0 core, SpacemiT K3 & Iluvatar BI-V150 providers)
- [x] [`flagos-ai/ggml-flagos@8efcd72`](https://github.com/flagos-ai/ggml-flagos/commit/8efcd72) — Automated K3 deep acceptance CI on push to `main`
- [x] [`flagos-ai/ggml-flagos@97c3781`](https://github.com/flagos-ai/ggml-flagos/commit/97c3781) — `spine-runtime 0.7.2` compatibility & version-agnostic CI discovery
- [x] [`flagos-ai/ggml-flagos@5848039`](https://github.com/flagos-ai/ggml-flagos/commit/5848039) — Iluvatar BI-V150 100% FlagGems AOT (`triton.compile` + autotune) and zero-`libcublas` cleanup
- [x] [`flagos-ai/ggml-flagos@f6739dd`](https://github.com/flagos-ai/ggml-flagos/commit/f6739dd) — SpacemiT K3 FlagGems AOT investigation report (`docs/spacemit-flaggems-aot-investigation.md`)

## Implementation History

- 2026-07-29: Initial exploratory draft targeting a Qualcomm Hexagon PoC.
- 2026-09-17: Deferred from FlagOS 2.2 to FlagOS 2.3.
- 2026-12-04: Published `flagos-ai/ggml-flagos` (`c824f9e`, `8efcd72`) on unmodified `llama.cpp b12828` with SpacemiT K3 and Iluvatar BI-V150 providers and automated CI.
- 2026-12-06: Added `spine-runtime 0.7.2` support (`97c3781`).
- 2026-12-07: Completed Iluvatar BI-V150 100% FlagGems AOT + zero-`libcublas` verification (`5848039`) and published K3 FlagGems AOT investigation (`f6739dd`); updated FEP-0084 to `Implemented` for FlagOS 2.3.
