# FEP-0084: Run llama.cpp on SpacemiT K3 with ggml-fl

**Status:** `Implemented`

**Created:** 2026-07-29

**Owner:** @badle0, @kevinzs2048

**SIG:** sig-edge

**Target Version:** FlagOS 2.3

---

## Summary

[ggml-fl](https://github.com/flagos-ai/ggml-fl) lets users run GGUF models on SpacemiT K3 with unmodified llama.cpp tools.
FlagOS 2.3 hardware acceptance covered cloud K3. The current source pins llama.cpp v1.2.0 (`b13368`).

## Motivation

A separate ggml backend lets hardware developers optimize kernels without maintaining a fork of llama.cpp.
Users keep the same model files and commands for local generation and HTTP serving.

### Goals

- Discover K3, verify accelerated operators and retain CPU fallback.
- Run dense and mixture-of-experts models and compare accuracy and throughput with the same board’s CPU.
- Verify that a single-slot server accepts a new request after a client disconnects.

### Non-Goals

Multi-user capacity, Qwen4 workloads and BI-V150 hardware qualification are outside this release’s scope.
The Iluvatar CoreX provider remains a work in progress. This round used a mock CoreX driver for host tests.

## Proposal

llama.cpp loads `libggml-fl.so` through `GGML_BACKEND_PATH`. The ggml scheduler assigns supported operations to K3 and can route unsupported operations to the CPU.
The K3 adapter plans each graph split. The provider plugin, `libflagos-provider-spacemit.so`, links to SPERT and submits work to the K3 AI cores. The shared backend has no vendor SDK dependency.

## Packaging

Build from [revision `097c826`](https://github.com/flagos-ai/ggml-fl/tree/097c826cde69d0d9166368fd45e1b96e7da14459) with its pinned submodule on Linux riscv64.
Use GCC 15+ with SpacemiT IME2 support, CMake 3.18+, Ninja and [SPERT 0.7.2](https://github.com/spacemit-com/spine-runtime/releases/tag/0.7.2).
The deliverables are native shared libraries loaded by llama.cpp, so this integration does not ship a Python wheel.
For container deployment, the host supplies the K3 driver, SPERT and TCM libraries, and GGUF model.

## Test Plan

Follow section 2 of the [English](https://github.com/flagos-ai/ggml-fl/blob/097c826/TESTING.md#2-environment-setup) or [Chinese](https://github.com/flagos-ai/ggml-fl/blob/097c826/TESTING_cn.md#2-环境准备) guide using the commit above and the SHA-only checkout path.
Run each command in the same Bash session with the variables and build from that section.

### Device discovery, operators and CPU fallback

```bash
"$bin/llama-bench" --list-devices
python3 "$tools/spacemit_check.py" --build-dir "$build" --quick
FLAGOS_SPACEMIT_DISABLE=1 "$bin/llama-completion" -m "$dense" -t 8 -no-cnv -p "The capital of France is" -n 8 -lv 4
```

Expect `FlagOS:SpacemiT:0` in the device list and all quick checks to pass. With K3 disabled, verify CPU execution in the log and successful text generation.

### Model accuracy and throughput

```bash
"${check[@]}" --model "$dense" --ppl-text "$corpus" --fast-ppl
"${check[@]}" --model "$moe" --ppl-text "$corpus" --fast-ppl --lazy-mmap --skip-cache --skip-server
```

Use Qwen3-4B `Q4_0` and Qwen3.6-35B-A3B `UD-Q4_K_M`. The 35B command skips cache and server checks.
Require a passing `ACCEPTANCE` summary and verify layer and KV cache placement on K3 in the default run.
Against the same CPU inputs, flag perplexity increases above 2% and fail above 5%. Record mean KL divergence above 0.01 and fail above 0.05.
Report throughput for 128 prompt tokens and 32 generated tokens separately on both backends.

### Single-slot recovery

```bash
out=$(mktemp -d "$build/cancel-XXXXXXXX") &&
python3 "$tools/spacemit_ttft.py" --build-dir "$build" --model "$dense" \
  --out-dir "$out" --ime-build "$out/no-ime" --cases cancel --quick
```

In both trials, confirm the server accepted the request before the client disconnected and no reply arrived first.
In `$out/ttft.jsonl`, require `error=null` and `finished_before_close=false` for each disconnect, then HTTP 200 and `as_asked=true` for each follow-up.

## Validation Results

- **Independent QA.** On cloud K3 with SPERT 0.7.2, [`v0.1.0rc` at `906bf64`](https://github.com/flagos-ai/ggml-fl/tree/906bf64fe00c202975f5f572705fbfdb4653b2f7) used llama.cpp `b13186`. All 37 cases passed (22 planned and 15 additional). Three cases passed on rerun after a correction to the streaming slot check in the test harness. No product code changed.
- **Accuracy.** The four-chunk Qwen3-4B `Q4_K_M` run raised a perplexity warning (+2.82% versus CPU) within the 5% limit. See the [K3 benchmark report](https://github.com/flagos-ai/ggml-fl/blob/906bf64/docs/spacemit-k3-benchmarks.md) for the measurement conditions.
- **Subsequent v1.2.0 checks.** All nine host tests passed at `097c826`. A separate K3 container built from `727971c` with external llama.cpp v1.2.0 passed Qwen3-4B generation and HTTP inference before and after restart. It required an AppArmor exception on the test host. The 37-case result applies only to the original release candidate.

## Related PRs

- [x] [Initial backend and provider plugins](https://github.com/flagos-ai/ggml-fl/commit/c824f9e60b44a7e3b77e104871695a6e96f181cd)
- [x] [K3 execution and kernel optimizations](https://github.com/flagos-ai/ggml-fl/commit/782b4d6)
- [x] [Backend rename](https://github.com/flagos-ai/ggml-fl/commit/02d7448) and [llama.cpp v1.2.0 pin](https://github.com/flagos-ai/ggml-fl/commit/8844a18)
- [x] [SPERT 0.7.2 support in K3 CI](https://github.com/flagos-ai/ggml-fl/commit/97c378140ebf8cdefadd0e86dcdc7d00ea08a9a5)

## Implementation History

- **December 4–11, 2026** — Added the backend and two provider plugins, enabled K3 CI with SPERT 0.7.2 and updated llama.cpp from `b12828` to `b13186`.
- **December 20–22** — Improved K3 worker synchronization and dense prompt processing. Compatible expert gate and up projections began sharing packed activations.
- **December 22–24** — Published bilingual test guides and completed independent cloud K3 acceptance against `906bf64`.
- **December 24** — Renamed the backend to ggml-fl, pinned llama.cpp v1.2.0 and verified the separate K3 container prototype.
