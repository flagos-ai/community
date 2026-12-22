# FEP-0084: Run llama.cpp on SpacemiT K3 with ggml-flagos

**Status:** `Implementable`

**Created:** 2026-07-29

**Owner:** @badle0, @kevinzs2048

**SIG:** sig-edge

**Target Version:** FlagOS 2.3

---

## Summary

[ggml-flagos](https://github.com/flagos-ai/ggml-flagos) is an out-of-tree backend
for unmodified llama.cpp. The proposed FlagOS 2.3 hardware tests cover **cloud
SpacemiT K3 only**. Independent testing is pending.

## Motivation

Hardware vendors can update their kernels without maintaining separate forks of llama.cpp.

### Goals

- Verify device discovery and operator correctness.
- Compare dense and mixture-of-experts inference with the same board's CPU.
- Check that a single-slot server recovers after a client disconnects.

### Non-Goals

This round excludes multi-user capacity testing and Qwen4 workloads.
Iluvatar CoreX remains a work in progress. Only host tests with a mock driver
cover CoreX in this candidate. BI-V150 measurements come from earlier builds.

## Proposal

llama.cpp loads `libggml-flagos.so` through `GGML_BACKEND_PATH`. Only the K3
plugin, `libflagos-provider-spacemit.so`, links to SPERT. The ggml scheduler
can assign unsupported operations to the CPU.

## Packaging

Build native shared libraries from source at the supplied ggml-flagos revision
with llama.cpp `b13186`. The loader uses these libraries directly, so no Python
wheel is required. Use Linux riscv64, IME2-capable GCC 15+, CMake 3.18+,
Ninja and [SPERT 0.7.2](https://github.com/spacemit-com/spine-runtime/releases/tag/0.7.2)
on SpacemiT K3. The examples assume the SDK is under `/usr/local`.
Section 2 of `TESTING.md` and `TESTING_cn.md` provides the Linux riscv64 download and checksum.

```bash
cmake -S . -B build-k3-qa -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_FLAGOS_SPACEMIT=ON -DGGML_FLAGOS_ILUVATAR=OFF \
  -DGGML_FATAL_WARNINGS=ON -DLLAMA_BUILD_UI=OFF \
  -DFLAGOS_SPACEMIT_SPERT_DIR=/usr/local &&
cmake --build build-k3-qa --parallel 8 --target ggml-flagos flagos-provider-spacemit \
  flagos-checks test-backend-ops llama-bench llama-completion llama-perplexity llama-server
```

## Test Plan

Select cases from `TESTING.md` or add your own. Run from
the repository root in a clean Bash session with Python 3.

```bash
build="$PWD/build-k3-qa"
tools=ggml-flagos/providers/spacemit/tools
dense="$HOME/models/Qwen3-4B-Q4_0.gguf"
moe="$HOME/models/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"
export LD_LIBRARY_PATH="$build/bin:/usr/local/lib" NO_PROXY=127.0.0.1,localhost
```

### Device and operators

```bash
python3 "$tools/spacemit_check.py" --build-dir "$build" --quick
```

Expect `FlagOS:SpacemiT:0`, a passing `QUICK` summary and exit code 0. No model is required.

### Dense and mixture-of-experts inference

```bash
opts=(--build-dir "$build" --model-only --ppl-text "$HOME/ppl.txt"
      --fast-ppl --cpu-threads 8 --bench-gen 32)
python3 "$tools/spacemit_check.py" "${opts[@]}" --model "$dense"
python3 "$tools/spacemit_check.py" "${opts[@]}" --model "$moe" --lazy-mmap --skip-cache --skip-server
```

- Expect a passing `ACCEPTANCE` summary per model, all layers and the KV cache on K3.
- On four chunks of the same corpus, allow at most 5% higher perplexity than CPU
  (warning above 2%) and mean KL divergence up to 0.05.
- Record prompt processing (128 tokens) and generation (32 tokens) in tokens/s
  for both backends. Published rates are for reference.

Other reference variants are Qwen3-4B `Q4_K_M` and Qwen3.6-35B-A3B `Q4_0`.
The 35B command skips cache and server checks.

### Single-slot recovery on Qwen3-4B

```bash
out=$(mktemp -d "$build/cancel-XXXXXXXX") &&
python3 "$tools/spacemit_ttft.py" --build-dir "$build" --model "$dense" \
  --out-dir "$out" --ime-build "$out/no-ime" --cases cancel --quick
```

Check both trials in `$out/ttft.jsonl`. Confirm the server accepted each long
request via its HTTP 200 status line or a matching task in `$out/server-cancel.log`.
Require `error=null`, `finished_before_close=false` and a close near 500 ms.
If data arrived first, repeat that trial. Each follow-up must return HTTP 200
with `as_asked=true`.

### Reporting

See `docs/spacemit-k3-benchmarks.md` for reference measurements and input hashes.
Record the commit, inputs, results, warnings, skips and logs in `docs/spacemit-k3-test-results.csv`.
Use the custom case row for disconnect recovery.

## Related PRs

- [x] [Initial backend and providers](https://github.com/flagos-ai/ggml-flagos/commit/c824f9e60b44a7e3b77e104871695a6e96f181cd)
- [x] [K3 CI support for SPERT 0.7.2](https://github.com/flagos-ai/ggml-flagos/commit/97c378140ebf8cdefadd0e86dcdc7d00ea08a9a5)
- [ ] Link the published test revision and independent acceptance record.

## Implementation History

- **July–September 2026** — The original proposal targeted a Qualcomm Hexagon
  prototype. On September 17, the work moved from FlagOS 2.2 to 2.3.
- **December 4–6** — The first ggml-flagos implementation added SpacemiT K3
  and Iluvatar BI-V150 plugins for unmodified llama.cpp `b12828`. K3 CI
  gained automated model checks and support for SPERT 0.7.2.
- **December 11** — The project updated its pinned llama.cpp version to `b13186`.
- **December 20–22** — The K3 backend improved worker synchronization,
  accelerated prompt processing and reused packed inputs across compatible
  mixture-of-experts projections.
- **December 22–23** — Maintainers tested `5e89a45` on cloud K3 with
  Qwen3-4B and Qwen3.6-35B-A3B, then added English and Chinese testing
  guides for independent QA. CoreX checks used a mock driver on the host.
