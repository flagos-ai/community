# FEP-0170: FlagPrism Multi-Backend Debugging and Profiling

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** [@menchunlei](https://github.com/menchunlei)

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

Extend FlagTree's FlagPrism debugging and profiling tools to Enflame, MetaX, Kunlunxin, T-Head and Hygon. Provide source/IR-correlated debugging, profiling reports and machine-readable execution data while retaining a core-only FlagTree build.

Repositories: [FlagTree](https://github.com/flagos-ai/FlagTree) (compiler/build integration) and [FlagPrism](https://github.com/flagos-ai/FlagPrism) (debugger/profiler components).

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [FlagPrism `v0.1.0`](https://github.com/flagos-ai/FlagPrism/tree/v0.1.0) · [FlagTree `0.8.0+triton3.6`](https://github.com/flagos-ai/FlagTree/tree/0.8.0+triton3.6)

The FlagPrism tag includes Enflame debugger and TOPSPTI profiling support. The Triton 3.6 tag includes Enflame, MetaX and Hygon integration. [FlagPrism#12](https://github.com/flagos-ai/FlagPrism/pull/12) [FlagTree#1239](https://github.com/flagos-ai/FlagTree/pull/1239) [FlagTree#1496](https://github.com/flagos-ai/FlagTree/pull/1496) [FlagTree#1661](https://github.com/flagos-ai/FlagTree/pull/1661)

**Open acceptance:** Record the five-backend capability matrix, including Kunlunxin and T-Head. Attach source-correlated reports, enabled/core-only build results and session-recovery tests for the required devices.

## Motivation

Cross-chip kernel development needs a consistent way to connect source and IR operations to runtime values, memory behavior and execution cost. The tool should preserve these common semantics while exposing hardware-specific counters only where supported.

### Goals

- **G1:** Deliver the agreed capability checklist on Enflame, MetaX, Kunlunxin, T-Head and Hygon, with device-specific validation and a documented delta from the v0.1.0 baseline.
- **G2:** Preserve source/operation IDs and collect numerical/memory summaries, optional full values, execution context and timing through the current FlagPrism interfaces.
- **G3:** Build FlagTree with FlagPrism enabled or disabled, preserving ordinary kernel execution in both configurations.
- **G4:** Provide backend usage instructions and readable example reports for the supported debugging/profiling workflows.

### Non-Goals

Replacing vendor profiling tools, identical hardware counters on every chip and mandatory instrumentation in a core-only compiler build.

## Proposal

Developers use `flagtree.debugger` to collect runtime information from selected regions or through automatic instrumentation, then correlate exported records with kernel source and IR operations. They use `flagtree.profiler` to associate execution scopes with device kernel timing and available vendor metrics. Collection must preserve the workload's numerical results.

The five target backends will use the same public modules, with explicit device/SDK prerequisites and supported collection modes. Users can also choose a FlagTree wheel built without FlagPrism and continue running ordinary kernels.

## Design Details

### Interfaces and instrumentation

Use the current public APIs:

```python
import flagtree.debugger as debugger
import flagtree.profiler as profiler
```

Extend compiler instrumentation, launch adapters and device-buffer transfers through the existing optional-component hooks. Instrumented launches carry the required collection state; ordinary launches retain their argument contract. Collection settings that change instrumentation must participate in compilation/cache selection.

Debugger reports retain source/operation IDs, numerical summaries, supported memory information and optional full-value artifacts. Profiler reports identify execution scopes, device/kernel events, timing units and metric availability. Host API intervals and summaries calculated on the host from captured tensors must be labeled by their actual origin.

### Backend matrix

| Backend | Integration boundary | Limits to preserve in the capability checklist |
|---|---|---|
| Enflame | GCU compiler/launcher, TOPS transfers and TOPSPTI device activity | Define the required additions to the v0.1.0 baseline. GCU300 address collection has SDK limitations; the common smoke test uses `addr_level=0`. Hardware counters are not advertised. |
| MetaX | MACA launcher/runtime and MCPTI collection | Device activity timing is available in the implementation; instruction timelines and achieved occupancy are unavailable. Explicit hardware-counter ranges are session ranges, not per-kernel values. |
| Kunlunxin | Planned XPU instrumentation, runtime and profiling integration | FlagPrism-enabled XPU builds are not yet accepted by the current build allowlist. Adapter and test commands remain TBD. |
| T-Head | Planned PPU instrumentation, runtime and profiling integration | FlagPrism-enabled PPU builds are not yet accepted by the current build allowlist. Adapter and test commands remain TBD. |
| Hygon | HCU launcher, HIP/DTK transfers and ROCtracer device activity | Instruction timeline clock calibration remains unresolved. ROCProfiler hardware counters use a separate explicit application run and supported counter groups. |

For MetaX and HCU, theoretical occupancy is a resource bound; IR-derived logical bytes are not hardware DRAM traffic. Their meanings must remain explicit in reports.

**Pending design inputs:** the mandatory per-backend checklist, exact device/SDK configurations, workload/parameter inventory and any required counter subset. Classify each entry as supported, unavailable or pending; an unavailable or pending mandatory entry prevents acceptance. AI-facing schema/consumer requirements and instrumentation-overhead limits remain TBD. The five backend names do not establish support for every device model.

### Reports and documentation

Debugger exports summary/operation reports and optional full-value artifacts. Profiler uses `.hatchet`, `.timeline.json`, `.meta.json` and `.vendor.json` where supported. Document available outputs, device identity, collection options, timing units, unsupported metrics and degradation reasons; absent data must not appear as a successful zero measurement.

Distribute FlagPrism through the integrated FlagTree wheel and `flagtree.*` interfaces. Document migration from the separate wheels and `triton.*` interfaces, including package and API changes.

## Packaging

**Target vendors:** the five-backend matrix above. Current enabled-build selectors among those targets are `enflame`, `metax` and `hcu`; Kunlunxin/T-Head packaging remains pending.

**Wheel:** the enabled FlagTree wheel includes the debugger/profiler Python packages and native extensions. Use separate clean FlagTree build trees and isolated dependency environments for the enabled and core-only variants. From each FlagTree root, after selecting the backend's SDK/LLVM dependencies:

```bash
FEP_BACKEND=enflame  # or metax / hcu, with matching vendor dependencies
FLAGTREE_BACKEND="$FEP_BACKEND" FLAGPRISM_BACKEND="$FEP_BACKEND" \
FLAGPRISM_SOURCE_DIR=/absolute/path/to/pinned/FlagPrism \
TRITON_BUILD_FLAGPRISM=ON TRITON_BUILD_PROTON=OFF \
python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist/flagprism
```

```bash
FEP_BACKEND=enflame  # use the same backend in the separate core-only tree
FLAGTREE_BACKEND="$FEP_BACKEND" \
TRITON_BUILD_FLAGPRISM=OFF TRITON_BUILD_PROTON=OFF \
python3 -m pip wheel . \
  --no-deps --no-build-isolation --wheel-dir dist/core
```

FlagPrism and the bundled Proton build cannot both be enabled. Pin and record **both repository commits**, backend SDK/driver, LLVM/MLIR, Python ABI and backend dependencies; the FlagPrism checkout supplied through `FLAGPRISM_SOURCE_DIR` must match the host ABI. A fresh automatic dependency download is not a release pin. Release commit/dependency selections remain TBD. Backend prerequisites: [Enflame](https://github.com/flagos-ai/FlagPrism/blob/main/docs/enflame.md), [MetaX](https://github.com/flagos-ai/FlagPrism/blob/main/docs/metax.md), [HCU](https://github.com/flagos-ai/FlagPrism/blob/main/docs/hcu.md).

## Test Plan

Use the matching FlagPrism source checkout for its test commands. Record both repository revisions, wheel hashes, device model, SDK/driver and runtime versions with the results. Commands below cover the currently integrated backends; add executable XPU/PPU cases when their adapters are supplied.

### T1 — Install each wheel and run ordinary kernels (G1, G3)

In separate clean environments with matching vendor prerequisites, install the enabled or core-only wheel (`FLAGTREE_WHEEL` is its absolute path):

```bash
python3 -m pip install --no-deps "$FLAGTREE_WHEEL"
```

For the enabled wheel, verify that the public modules resolve from the installed package:

```bash
python3 - <<'PYTEST'
import flagtree.debugger as debugger
import flagtree.profiler as profiler
assert debugger.is_available()
print(debugger.__file__)
print(profiler.__file__)
PYTEST
```

For the core-only wheel, verify that component packages are absent:

```bash
python3 - <<'PYTEST'
import importlib.util
for name in ("flagtree.debugger", "flagtree.profiler"):
    assert importlib.util.find_spec(name) is None, name
PYTEST
```

In both environments, run from FlagPrism:

```bash
python3 test.py --stages execute --ops abs,add,addmm,sum --min-ops 1
```

**Pass:** the same unchanged kernels actually launch and match the runner's independent CPU references in both environments. Retain its existing tolerances (`rtol=1e-3`, `atol=1e-4`, `equal_nan=True`) for these cases. This small inventory is a smoke test, not the complete release matrix.

### T2 — Collect debugger and profiler reports (G1, G2)

Run on each configured device with the enabled wheel:

```bash
python3 test.py --stages debugger profiler \
  --ops abs,add,addmm,sum --min-ops 1
```

The runner selects the active backend; Enflame can be selected explicitly with `--torch-extension torch_gcu --profiler-backend enflame`, MetaX with `--profiler-backend metax`, and HCU with `--profiler-backend hcu`. Debugger stages include L1 summaries and L2 full values. These commands use address level 0; address collection requires the backend-specific cases in T3.

**Pass:** output matches the same CPU reference, every actual kernel has debugger records and measured finite positive device timing, reports are readable, and buffers do not overflow. L2 artifacts must have valid shapes and payload sizes; T3 additionally checks captured contents. Host timing fallback cannot establish device timing.

Run `python3 test.py --list` to save the available case inventory, then select the agreed release cases using the [runner instructions](https://github.com/flagos-ai/FlagPrism/blob/main/docs/TESTING.md). Require **actual `PASS` for every mandatory case/stage**: the runner can return success and include `WARNING` in `passed_api_ids` when both collection and an uninstrumented retry fail. Warnings, skips, missing cases and unavailable tooling do not establish acceptance. Preserve `manifest.json`, `summary.json`, per-case results/logs and raw reports.

### T3 — Validate collection semantics and session recovery (G1, G2)

Run the matching backend's retained regressions from FlagPrism:

| Backend | Command |
|---|---|
| Enflame | `python3 -m pytest -q Debugger/test/python/runtime/test_debug_collect_runtime.py Profiler/test/test_enflame.py -k enflame` |
| MetaX | `python3 -m pytest -q Debugger/test/python/runtime/test_metax_debugger_e2e.py Profiler/test/test_metax.py` |
| HCU | `python3 -m pytest -q Debugger/test/python/runtime/test_hcu_debugger_e2e.py Profiler/test/test_hcu.py` |

**Pass:** applicable assertions pass on the intended device, including captured tensor contents, numerical summaries and session membership/recovery. MetaX/HCU cases also check value/address contents and overflow recovery. Skipped hardware cases remain unverified.

For every mandatory mode, check source/scope/operation IDs against the known kernel and compiled metadata; vary record capacity to check instrumentation/cache separation and overflow handling. Retain checks that failed launches and repeated sessions restore hooks and release buffers. Complete per-backend commands and required counter/timeline tests must be selected with the capability checklist; these selected regressions alone do not cover that entire checklist.

### T4 — Follow the documentation and compare with the baseline (G3, G4)

Follow each backend guide to reproduce T1–T3 and read the resulting debugger/profiler files. Verify identifiers, units, field origins and unsupported-metric descriptions against the captured workload. Retain the v0.1.0 regression scope for NVIDIA, Iluvatar, Ascend, MThreads and Enflame on agreed devices. Existing Ascend examples are demonstrations: they are not portable five-backend acceptance tests, and a printed comparison is not an assertion.

For an existing supported deployment, save its results, install the candidate wheel in a separate environment, repeat the same workload, then verify that restoring the previous environment restores baseline behavior. Keep hardware, inputs and dependencies fixed where possible; identify necessary full-stack changes. Measure collection overhead separately from ordinary execution and first-use compilation; acceptance limits remain TBD.

Supporting host/build checks, run from the matching FlagTree checkout with FlagPrism sources available:

```bash
python3 -m pytest -q python/test/unit/test_flagprism.py
```

These include mocked host/build contracts and do not replace device tests. Required cases must execute rather than skip because component sources or dependencies are missing.

### Release acceptance

All mandatory entries in the agreed five-backend checklist must have usable packages, passing device tests and reproducible documentation, with retained baseline regressions passing. Record actual devices, configurations and evidence in the tracking issue. Any reduction in delivered scope must be agreed explicitly; unresolved mandatory entries remain incomplete.

## Related PRs

### FlagPrism

- `release/v0.1.0` · v0.1.0 baseline: Enflame, MetaX and Hygon profiling/debugging — [#12](https://github.com/flagos-ai/FlagPrism/pull/12), [#17](https://github.com/flagos-ai/FlagPrism/pull/17), [#18](https://github.com/flagos-ai/FlagPrism/pull/18), [#19](https://github.com/flagos-ai/FlagPrism/pull/19).
- `release/v0.1.0` · v0.1.0 baseline: operator tests, vendor instructions and host dialect compatibility — [#13](https://github.com/flagos-ai/FlagPrism/pull/13), [#20](https://github.com/flagos-ai/FlagPrism/pull/20), [#21](https://github.com/flagos-ai/FlagPrism/pull/21).

### FlagTree

- `release/v0.8.0-triton3.6` · Enflame, MetaX and Hygon integration — [#1239](https://github.com/flagos-ai/FlagTree/pull/1239), [#1496](https://github.com/flagos-ai/FlagTree/pull/1496), [#1661](https://github.com/flagos-ai/FlagTree/pull/1661).
