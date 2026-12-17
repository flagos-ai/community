# FEP-0168: FlagTree Multi-Platform Support and Triton API Compatibility

**Status:** `Provisional`

**Created:** 2026-11-05

**Owner:** [@zhzhcookie](https://github.com/zhzhcookie)

**SIG:** sig-compiler

**Target Version:** FlagOS 2.3

## Summary

For FlagOS 2.3, extend [FlagTree](https://github.com/flagos-ai/FlagTree) to new backends and accelerator generations, complete the planned unified Python/C++ backend specialization, and prioritize the Triton 3.7 Python APIs required by [vLLM-Plugin-FL](https://github.com/flagos-ai/vllm-plugin-FL) for vLLM 0.32.0. Preserve existing Triton 3.6 interfaces so FlagGems operators do not need implementation changes for API compatibility.

## Motivation

Backend adaptations that directly modify shared code or duplicate the source tree make it harder to reuse common functionality and follow Triton upgrades. FlagTree needs a common specialization mechanism that keeps backend-specific implementations in backend directories while reusing shared code, supporting both new backend integration and device-generation upgrades. In parallel, vLLM-Plugin-FL's move to vLLM 0.32.0 requires identifying and providing the Triton Python APIs used by that stack while preserving existing 3.6 interfaces, so API differences do not force changes to FlagGems operator implementations.

### Goals

- **G1 — Add three backends:** Integrate Intellifusion, D-Robotics S600 and EVAS Intelligence. Each delivered backend must provide an installable FlagTree package that compiles and executes its supported Triton operators on the target device.
- **G2 — Extend existing backends to five new-generation chips:** Enable NVIDIA B200, Iluvatar BI300, T-Head 890, Hygon BW1100 and Huawei Ascend 950 through existing vendor backends and matching toolchains, with each backend's supported operators compiling and executing on the corresponding delivered device.
- **G3 — Complete unified Python/C++ backend specialization:** Complete 100% of the planned migration items on `main` for `hcu`, `iluvatar`, `metax`, `mthreads`, `ppu`, `xpu`, `enflame`, `rpu`, `spacemit` and `sunrise`. Reuse shared code and keep backend-specific implementations in backend directories, preserving documented exceptions and existing operator behavior.
- **G4 — Provide Triton API compatibility for vLLM-Plugin-FL with vLLM 0.32.0:** Identify and implement the Triton 3.7 Python APIs used by this deployment while retaining existing 3.6 interfaces. The existing native Triton 3.6 operator cases on NVIDIA and supported FlagGems operators must continue to run without implementation changes for API compatibility.

### Non-Goals

Full upstream Triton 3.7 feature parity, migration of every vendor to a new 3.7 branch, model-serving support on backends with compiler/operator-only scope, and a universal performance-gain target.

## Proposal

### User scenarios

#### Use existing operators on an additional device (G1–G2)

An operator developer installs the matching FlagTree package and vendor SDK/driver, then compiles and runs existing Triton operators on an additional device. The developer checks supported inputs against reference results to establish the usable operator scope for application integration. This applies to both new backends and new chips within existing backends.

#### Upgrade the serving framework while retaining existing operators (G4)

A framework integrator upgrades a FlagGems-based vLLM-Plugin-FL deployment to vLLM 0.32.0 while some FlagTree backends remain based on Triton 3.6. A matching FlagTree version must satisfy the framework's required Python APIs and continue serving supported model requests without changing existing FlagGems operator implementations solely for API compatibility.

#### Incorporate shared compiler changes while retaining backend adaptations (G3)

A backend maintainer incorporates shared changes on `main` while keeping Python/C++ adaptations in the backend directory. The installed package must select those implementations, reuse code that is not overridden and preserve existing operator behavior. Changes affecting an overridden component still require reviewing and, where necessary, updating its backend implementation.

### Functional scope

#### G1–G2 — Backend integration and device enablement

- **G1 adds compiler and runtime support for each new backend:** connect device detection and target selection, Triton kernel compilation, and kernel loading/execution through the vendor runtime; integrate these components into an installable FlagTree package. Vendor SDKs and drivers provide the underlying device environment.
- **G2 extends existing backends to the listed chips:** address the gaps in device identification, architecture-specific compilation and toolchain/runtime adaptation required by each target chip, so the backend's supported operators compile and execute on that chip. Existing supported device generations remain in regression coverage.

| ID | Target platform | Integration path |
|---|---|---|
| G1.1 | Intellifusion | New compiler/runtime backend for `ifwa:100` on `triton_v3.8.x`. |
| G1.2 | D-Robotics S600 | Add compiler and runtime integration for S600. |
| G1.3 | EVAS Intelligence | Integrate the `evas` backend on `main`, targeting `evaca/epoch100` through the EVAS SDK and PyTorch `lpu` device, with automatic dual-die scheduling, local-window planning, read-only replica preparation, explicit single-die/dual-die parallel scopes, and LPU Graph stream capture. |
| G2.1 | NVIDIA B200 | Extend the NVIDIA backend on `main` / Triton 3.6 to the target device. |
| G2.2 | Iluvatar BI300 | Enable the target device through the Iluvatar backend and matching vendor toolchain. |
| G2.3 | T-Head 890 | Enable the target device through the PPU backend and matching vendor toolchain. |
| G2.4 | Hygon BW1100 | Enable the target device through the HCU backend and matching vendor toolchain. |
| G2.5 | Huawei Ascend 950 | Enable the target device through the Ascend backend and matching Ascend toolchain. |

Each platform must define its supported operator list, shapes, dtypes and layouts. Model-serving scope depends on the framework support for that platform and configuration. Dependency combinations and pending decisions are described in Design Details.

#### G3 — Unified backend specialization

Maintain the item-level migration checklist and documented exceptions for the ten G3 backends in [#189](https://github.com/flagos-ai/community/issues/189). The 100% target applies to those planned migration items; each requires build and regression evidence.

| ID | Function | Required behavior |
|---|---|---|
| G3.1 | Python specialization | Load backend-specific modules and function overrides through the shared specialization mechanism while reusing common Python code. Installed packages must select the intended backend implementations. |
| G3.2 | C++ specialization | Keep backend source overrides under `spec_cpp/lib`; select those overrides for the corresponding build targets and reuse the remaining shared sources. The resulting package must preserve the backend's existing operator behavior. Documented backend exceptions remain applicable. |

#### G4 — Framework API and operator compatibility

| ID | Function | Required behavior and boundary |
|---|---|---|
| G4.1 | Required Triton 3.7 APIs | Provide the Python symbols, signatures and runtime behavior used by vLLM-Plugin-FL with vLLM 0.32.0 on applicable FlagTree lines, while retaining existing 3.6 interfaces. The concrete API inventory must be identified from framework callers; full upstream 3.7 parity is outside scope. |
| G4.2 | Existing native Triton operators | Existing NVIDIA Triton 3.6 operator cases must compile and execute from unchanged source on FlagTree, preserving their computational behavior. Other backends cover their supported native examples. |
| G4.3 | FlagGems application calls | Within each backend's declared operator scope, existing FlagGems implementations must remain usable through its public PyTorch integration interfaces. Triton API compatibility must not require rewriting those operator implementations. |

## Design Details

### Implementation approach

- **G1:** Register each new compiler/runtime backend with FlagTree and integrate it into the build and packaging configuration. The EVAS target design includes the changes proposed in [#1972](https://github.com/flagos-ai/FlagTree/pull/1972). EVAS lowers ordinary `@triton.jit` kernels through pinned FLIR (`e64025a`) to Linalg, SDK `kernel` operations and `memref` (including `triton.language.extra.evas.topk`, EVAS `libdevice` overrides, masked gather/scatter, scalar local-memory bridging, half-precision matmul K-padding and signed-word index fast paths), then uses EvoFC (`fc-opt`/`fc-translate`) and `evcc` for executable compilation. Its runtime provides automatic dual-die scheduling with closed-form local-window planning (falling back to a full-buffer shared bridge when local proofs are unavailable), scoped `ReadonlyDataCache` / `prepare_for_kernel` immutable data reuse, and proactive per-device module-pool LRU eviction. Ordinary launches remain synchronous on the SDK default stream and do not use the Triton stream argument for asynchronous execution; explicit `die_affinity` / `dual_die_parallel` scopes execute concurrently across persistent per-die affinity streams with an exit barrier, and the proposed graph capture path submits asynchronously onto the capturing stream. S600's concrete integration remains TBD.
- **G2:** Reuse the corresponding existing backend. Use the target device's architecture to select the applicable compilation pipeline, code generation and toolchain, adding the adaptations required by that chip and its runtime. Validate each target chip's supported operators on hardware; the presence of a backend alone does not establish support for the chip.
- **G3.1:** Use the existing [Python specialization mechanism](https://github.com/flagos-ai/FlagTree/blob/20e0d0880518c9c77e445a579446337cdcacf4d7/python/triton/_flagtree_spec.py) for backend-specific module paths and function overrides while reusing common code.
- **G3.2:** Use the existing [CMake specialization mechanism](https://github.com/flagos-ai/FlagTree/blob/20e0d0880518c9c77e445a579446337cdcacf4d7/cmake/FlagTreeBackendSpec.cmake) to select backend source overrides under `spec_cpp/lib`. Backend-only sources without a shared counterpart need explicit backend CMake registration. Preserve documented exceptions and validate both build and execution after migration.
- **G4.1–G4.3:** Keep supported operator implementations unchanged. Identify the framework callers and Python API differences, then provide the required compatibility on the applicable FlagTree lines. Confirm signatures and runtime behavior as well as imports. The API inventory and per-platform version combinations remain TBD.

### Compatibility and dependencies

G4.1 adds the required Triton 3.7 interfaces to applicable existing FlagTree lines, including 3.6. It does not require every backend to move to a new 3.7 branch. G1.1 uses `triton_v3.8.x`; G2.1 uses the NVIDIA backend on `main` / Triton 3.6. Other platform configurations must name the compiler line and matching SDK/driver before acceptance.

Use [vLLM FEP-0140](https://github.com/flagos-ai/community/blob/main/fep/sig-framework/0140-vllm-multi-version-platform-compatibility.md) and [SGLang FEP-0141](https://github.com/flagos-ai/community/blob/main/fep/sig-framework/0141-sglang-multi-platform-upgrade-and-model-support.md) for framework configurations. For vLLM 0.32, start from vLLM-Plugin-FL's [`0.5.0-dev` platform guides](https://github.com/flagos-ai/vllm-plugin-FL/blob/f87abe955bf279bcb406d564b8474fc23cb2a252/README.md#supported-chips); reconcile the guide, image recipe and dependency pins before selecting the acceptance environment. Record the image digest and actual compiler revision/path, including any source overlay. A vendor guide for an earlier chip does not establish support for its G2 device. Framework installation must preserve the candidate as the active `triton` provider.

### Upgrade and rollback

Upgrade through the documented wheel or application-image path and rerun the applicable operator and model workloads. Keep application and operator sources unchanged. When other dependencies must change, validate the whole deployment and report it as a full-stack upgrade. Roll back by restoring the previous working image and rerunning the same workload.

### Risks and mitigations

- S600's integration and BI300's device adaptation remain unconfirmed. EVAS execution requires a separately supplied compatible SDK and hardware, even though its source build does not require the SDK. Confirm operator scope and dependencies for each delivered platform.
- CModel execution, merged CI configuration and API imports provide partial evidence. Require physical-device results, actual test execution and framework/API invocation evidence for the corresponding support claims.

Final release packages, supported operator/API lists, dependency combinations and workload-specific acceptance limits remain TBD.

## Packaging

**Planned vendor scope:** vendors of the G1–G2 entries selected for delivery, plus existing supported backends.

**Format:** backend-specific Python wheels (`.whl`). The default distribution name is `flagtree`, with a build-time `FLAGTREE_WHEEL_NAME` override; the Python import namespace remains `triton`.

Build in the backend's documented environment with dependencies installed. Set `FLAGTREE_BACKEND` to its build selector; leave it unset for standard NVIDIA builds, following the [installation guide](https://github.com/flagos-ai/FlagTree#environment-setup):

```bash
python3 -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
```

For EVAS, use its [dedicated build script and prerequisites](https://github.com/flagos-ai/FlagTree/blob/dbdaab9dad1e72bca1efe94309f0f43995093595/third_party/evas/README.rst#build-flagtree) from the FlagTree root, with `python3` from the prepared build environment:

```bash
PYTHON=python3 bash third_party/evas/scripts/build_flagtree_evas.sh --wheel
```

This produces the EVAS wheel in `dist/`, including `libtriton.so`, `triton/FLAGTREE_BACKEND`, EVAS compiler/runtime/language modules and license notices (`LICENSE.FLIR`), while excluding SDK binaries, non-target backends, vendor `triton.spec.*` packages, diagnostic plugins and `triton-opt`, stripping debug symbols and regenerating `RECORD`. Source builds support CPython 3.10–3.14; release wheels must match the target SDK Python and system glibc ABI, and non-default host GCC toolchains are selected explicitly via `EVAS_GCC_INSTALL_DIR` without automatic GCC detection. Record the actual LLVM and FLIR revisions. The target uses LLVM `f6ded0be` and FLIR `e64025a`, while [#1671](https://github.com/flagos-ai/FlagTree/pull/1671) pinned FLIR `4ad96efa`. A pre-existing FLIR checkout is reused without revision validation. Companion scripts under `third_party/evas/scripts/` provide release wheel auditing including ELF section header checks (`verify_release_evas.sh`), offline SDK deployment verification (`deploy_evas.sh`) and session environment setup (`env_evas.sh`).

## Test Plan

Each test configuration requires the candidate package or image, installation guide, matching dependencies, and a case list with runnable commands, supported inputs and reference checks. Retain environment checks, commands and results. Missing required artifacts, cases or acceptance limits leave the affected check pending; configurations outside the declared support scope are not applicable.

| User scenario | Functional coverage | Test workflow |
|---|---|---|
| Use existing operators on an additional device | G1.1–G1.3, G2.1–G2.5 | T1 installation → T2 operator execution on each delivered device. |
| Upgrade the serving framework while retaining existing operators | G4.1–G4.3 | T1 installation check → T3 FlagGems application → T4 model requests; reuse T2 for retained NVIDIA Triton 3.6 cases. |
| Incorporate shared compiler changes while retaining backend adaptations | G3.1–G3.2 | T6 build, install and validate the specialized backend package. |

T5 covers upgrade, performance regression and rollback for these scenarios where a previous working deployment exists.

### Scenario 1 — Use existing operators on an additional device

#### T1 — Install FlagTree and run the first computation (G1–G4)

**Prerequisites:** the candidate artifact and installation guide for the target device, matching SDK/driver and application dependencies, and the expected compiler version and backend target. Use a clean environment for first installation. For T5, apply steps 2–3 to the upgraded or restored environment, checking the version expected in that state.

**Procedure:**

1. Install the candidate and all required application dependencies following the supplied guide. Use the application's Python outside the source checkout. Record the physical chip model and SDK/driver versions using the guide's vendor diagnostics; a compiler target identifier alone does not establish the installed chip model.
2. Run the following check, setting `FEP_DIST_NAME` if the distribution name differs from `flagtree`. If the guide requires a runtime extension, set `FEP_RUNTIME_MODULE` to its import name (for example, `torch_ifwa` or `torch_lpu`) so it is imported in the probe process. Compare the output with the expected version and target:

```bash
python3 - <<'PYTEST'
import os
import sys
import importlib
from importlib.metadata import version

runtime_module = os.environ.get("FEP_RUNTIME_MODULE")
if runtime_module:
    importlib.import_module(runtime_module)

import triton
from triton.runtime import driver

print("Python:", sys.executable)
print("Distribution:", version(os.environ.get("FEP_DIST_NAME", "flagtree")))
print("Triton:", triton.__version__, triton.__file__)
print("Driver:", type(driver.active).__module__)
print("Target:", driver.active.get_current_target())
PYTEST
```

3. Run `python3 -m pip check`, then the applicable T2 operator example. Repeat the environment check and example in a fresh process. Test editable installation separately where offered.

**Pass and evidence:** dependencies are consistent, the loaded compiler matches the expected artifact after application dependencies are installed, the recorded physical chip and selected backend match the test configuration, and the operator's reference assertions pass. No manual `site-packages` changes are needed. Save the environment checks, device information and operator results.

#### T2 — Compile and execute existing Triton operators (G1–G2, G4.2)

**Prerequisites:** T1's environment checks pass; the backend's required native-operator cases, shapes, dtypes, layouts and reference tolerances are available. On NVIDIA, also prepare an independent upstream Triton 3.6 environment on the same device for G4.2. New backends do not require a previous FlagTree version on that device.

**Procedure:**

1. Run the applicable initial case below on the physical target device. Keep its operator source and input unchanged between compiler environments.

| Platform | Initial case and coverage |
|---|---|
| NVIDIA, including B200 acceptance | Existing fused-softmax case below, plus the agreed NVIDIA native-operator inventory. |
| Intellifusion | Existing IFWA vector-add and masked load/store cases below, plus the agreed IFWA inventory. |
| EVAS Intelligence | Existing ordinary JIT add example below, tiered host/SDK verification scripts, plus the EVAS FlagGems and FlagGems-vLLM operator inventories in [`fep/sig-operator/0218-evas-backend-operator-libraries.md`](../sig-operator/0218-evas-backend-operator-libraries.md). |
| S600, BI300, T-Head 890, BW1100, Ascend 950 | Backend-specific runnable entries and required inventories remain TBD; examples for other devices do not substitute for these tests. |

On NVIDIA, run the existing [fused-softmax example](https://github.com/flagos-ai/FlagTree/blob/20e0d0880518c9c77e445a579446337cdcacf4d7/python/tutorials/02-fused-softmax.py) in both environments. It compares FP32 input of shape `(1823, 781)` with PyTorch using `torch.allclose`. Set `FEP_TREE_ROOT` to the absolute path of the pinned source checkout:

```bash
python3 "$FEP_TREE_ROOT/python/tutorials/02-fused-softmax.py" --only_unit_test
```

On Intellifusion, configure the IFWA environment and run the existing [vector-add and masked load/store cases](https://github.com/flagos-ai/FlagTree/blob/b6775869b99df358d7afbba3e15d4bf7afdfd1b0/third_party/intellifusion/examples/test_vector_add.py) from the 3.8 checkout:

```bash
python3 third_party/intellifusion/ci/check_install.py --torch-ifwa
python3 -c 'import torch_ifwa, pytest; raise SystemExit(pytest.main(["-q", "third_party/intellifusion/examples/test_vector_add.py"]))'
```

On EVAS, prepare the SDK environment using its guide, save the complete [ordinary JIT add example](https://github.com/flagos-ai/FlagTree/blob/dbdaab9dad1e72bca1efe94309f0f43995093595/third_party/evas/README.rst#run-an-ordinary-jit-kernel) as `fep_evas_add.py` outside the source tree, and run:

```bash
python3 fep_evas_add.py
```

The example imports `torch_lpu`, launches an FP32 masked add on `lpu` with 1,000 elements and block size 128, and asserts that the output matches the CPU tensor filled with 2.0. EVAS driver selection and `deploy_evas.sh --check` alone do not execute a device kernel.

For EVAS compiler, runtime and release-wheel verification from the FlagTree source checkout (separate from physical-device numerical acceptance):

```bash
# Standalone runtime and packaging regressions (no Triton build or SDK required)
bash third_party/evas/scripts/test_evas.sh --standalone
# Full host frontend/runtime regression (MLIR lit + host pytest)
bash third_party/evas/scripts/test_evas.sh --host
# Real EVAS SDK ELF compilation gate
bash third_party/evas/scripts/test_evas.sh --sdk --sdk-root /path/to/evas-sdk
# Release wheel static audit (RECORD, ELF headers, licenses) and isolated smoke
bash third_party/evas/scripts/verify_release_evas.sh --wheel dist/flagtree-*.whl
```

2. Run the platform's complete required inventory, covering the supported shapes, dtypes and layouts for reductions, matrix multiplication, attention and other agreed operators. Use the supplied runner's in-process repetition entry and rerun in a fresh process under the documented cache configuration.
3. Compare all required results with their reference assertions and, for G4.2, the NVIDIA Triton 3.6 run. Check missing, skipped and failed cases using the supporting-test rules below.

**Pass and evidence:** required operators compile and execute from unchanged case sources on the intended device and pass their existing numerical assertions. IFWA vector-add results are exact and masked stores preserve surrounding data; `check_install.py` alone only checks installation. Save results for each device and input set, including failures and skips. CModel results are separate from physical-device acceptance. Passing an initial example does not replace the required inventory, and tolerances must not be relaxed to obtain a pass.

### Scenario 2 — Upgrade the serving framework while retaining existing operators

**Prerequisites:** T3 requires declared FlagGems operator support; T4 requires a supported vLLM-Plugin-FL deployment with vLLM 0.32.0 and its model/mode configuration. T4 requires the Triton API list mapped to framework callers and executable cases, with invocation checks for each API. APIs not covered by model requests need focused compiled cases. The final API mapping and unconfirmed platform configurations remain TBD.

Run T1 in the final application environment. Retain existing NVIDIA Triton 3.6 compatibility by executing T2 on NVIDIA. Then perform T3 and T4 within the platform's declared scope.

#### T3 — Run the existing PyTorch application through FlagGems (G4.3)

**Procedure:**

1. On a configuration supporting FP32 softmax, fix the FlagGems revision and run the following application with the candidate compiler. Where a supported compiler baseline exists, run the same application there as well. Use a separate working directory for each run.
2. Execute the same ordinary PyTorch calls through the public [`use_gems` interface](https://github.com/flagos-ai/FlagGems/blob/4d584c59fc5cff365473695663c7b0ca64e46868/docs/content/en/usage/selective.md):

```python
import torch
import flag_gems
from flag_gems.testing import assert_close

torch.manual_seed(0)
host_inputs = [
    torch.randn(shape, dtype=torch.float32, device="cpu")
    for shape in [(1, 256), (4096, 256), (200, 2560, 3)]
]
references = [torch.softmax(x.to(torch.float64), dim=1) for x in host_inputs]
inputs = [x.to(flag_gems.device) for x in host_inputs]

with flag_gems.use_gems(
    include=["softmax"], record=True, path="./flaggems-softmax.log"
):
    outputs = [torch.softmax(x, dim=1) for x in inputs]

for x, output, reference in zip(inputs, outputs, references):
    assert output.device == x.device
    assert_close(output.cpu(), reference, torch.float32)
```

Use [FlagGems' dtype-specific tolerances](https://github.com/flagos-ai/FlagGems/blob/4d584c59fc5cff365473695663c7b0ca64e46868/src/flag_gems/testing/__init__.py), with independent CPU references computed before FlagGems is enabled.

3. Inspect `./flaggems-softmax.log` for actual invocation. The [generic implementation](https://github.com/flagos-ai/FlagGems/blob/4d584c59fc5cff365473695663c7b0ca64e46868/src/flag_gems/ops/softmax.py) logs `GEMS SOFTMAX`; for vendor implementations, use the documented call marker or device-trace check.
4. Run the platform's complete supported FlagGems operator suite through its supplied command or workflow, using the supporting-test rules below.

**Pass and evidence:** application and operator implementations remain unchanged between compiler versions; results have the expected device, shape, dtype and values; and invocation evidence confirms FlagGems executed. All required operator cases pass. Save the invocation log or trace and the full results. Registration or a single softmax pass alone is insufficient.

#### T4 — Upgrade vLLM-Plugin-FL and serve model requests (G4.1)

**Procedure:**

1. Use FEP-0140's vLLM 0.32 deployment with real Qwen3.6-27B and Qwen3.6-35B-A3B weights on its supported configurations. From the matching `0.5.0-dev` plugin checkout, run the existing [adaptation gate cases](https://github.com/flagos-ai/vllm-plugin-FL/tree/f87abe955bf279bcb406d564b8474fc23cb2a252/tools/adaptation-gate-cases). Set TP and `MAX_MODEL_LEN` according to the supplied device configuration; the command below illustrates TP=2:

```bash
cd tools/adaptation-gate-cases
VLLM_PLUGINS=fl MODEL_PATH=/models/Qwen3.6-27B \
  SERVED_MODEL_NAME=Qwen3.6-27B PORT=8000 TENSOR_PARALLEL_SIZE=2 \
  ./run_serve_eager.sh
```

2. In a second terminal, enter the same directory, set `FEP_MODEL_RESULT_DIR` to a new absolute results directory and send the requests:

```bash
MODEL_PATH=/models/Qwen3.6-27B SERVED_MODEL_NAME=Qwen3.6-27B \
  PORT=8000 BASE_URL=http://127.0.0.1:8000/v1 \
  RESULTS_DIR="$FEP_MODEL_RESULT_DIR" ./run_test.sh
```

3. Inspect the test exit status and JSON reports under `FEP_MODEL_RESULT_DIR` for all 26 requests:

| User task | Requests | Existing output checks |
|---|---|---|
| Ask for a detailed text response | 1 | Minimum response length and required terms. |
| Read text from an image | 1 | Expected words appear in the required order. |
| Submit concurrent text questions | 8 | Each response contains its expected answer terms. |
| Submit concurrent image questions | 8 | Expected terms for colors, shapes, counts and visible text, in the required order. |
| Submit text and image questions together | 8 | Each of four text and four image requests passes its checks. |

4. Stop the foreground service and repeat for the MoE model, changing both the model path and served name in the server and client commands. Where graph mode is supported, run `run_serve_graph.sh` with `VLLM_PLUGINS=fl`, `PORT=8001` and the platform's graph settings (`GRAPH_COMPILATION_CONFIG` where required), then repeat `run_test.sh` with the same served name, port and `BASE_URL=http://127.0.0.1:8001/v1`. Use separate result directories for every model/mode and confirm actual graph capture and execution through the supplied log checks.
5. Execute the documented API coverage cases and check their coverage evidence. Run the framework's agreed task-accuracy suite; its dataset, command and tolerance must be supplied before that check can be accepted.

**Pass and evidence:** the FL plugin and candidate compiler are active, the request tests exit successfully, and every request result has `passed: true`, including the existing empty, malformed and repetitive-output checks. Required API cases actually execute and pass, with no API, JIT, device-launch or applicable graph-capture errors. Task accuracy meets the agreed limits. Save server logs, request reports and API coverage results. Successful imports or startup alone do not establish compatibility; the 26 requests alone do not establish full API coverage or task accuracy.

### Scenario 3 — Incorporate shared compiler changes while retaining backend adaptations

#### T6 — Build and use the specialized backend package (G3.1–G3.2)

**Prerequisites:** the candidate source and previous working package for each planned `main` backend, its Python/C++ specialization checklist and documented exceptions, and regression entries that verify backend override selection and reuse of code that is not overridden. Each regression entry must specify its expected result; the XPU host tests below cover only their stated scope. Remaining backend-specific entries are TBD.

**Procedure:**

1. Run the backend's existing operator cases using T2 and, where FlagGems is supported, T3 in the previous working environment. Save the baseline results.
2. Build the candidate wheel using Packaging's command and the backend's documented environment. Retain the build output.
3. Execute the supplied Python specialization regressions. For each required C++ override, compare the build log's `SPEC: <relative source> -> <target>` entries and compilation commands with the checklist. Verify selection of the backend implementation and reuse of the remaining shared sources.
4. Install the built wheel into a clean environment and perform T1. Repeat the operator cases from step 1 on the same device, keeping sources, inputs and reference tolerances unchanged, and compare with the baseline results. Verify editable installation separately where offered.
5. Record the build, selection and execution results against each planned migration item, including documented exceptions. If dependencies must change, identify the comparison as a full-stack upgrade.

**Pass and evidence:** the wheel builds and installs, the intended Python/C++ backend implementations are selected while code that is not overridden remains shared, and required existing operator cases continue to pass without manual installed-file changes. All planned specialization items require passing evidence; a host-only test or build-log entry alone does not establish installed-package behavior on hardware. Retain the build log, specialization results and device regression reports.

### T5 — Upgrade, assess regressions and restore the previous environment (G1–G4)

**Prerequisites:** a previous working deployment on the tested device and the applicable scenario's baseline results. Performance/stability commands, workloads, run duration and acceptance limits must be specified. A first-time backend or device without a supported baseline uses reference-based correctness checks; rollback is not applicable to a nonexistent deployment. Unconfirmed limits remain TBD.

**Procedure:**

1. Run the applicable operator or model workload in the baseline environment and save correctness and performance results.
2. Upgrade through the documented package/image path. Repeat T1 and the applicable T2–T4 or T6 installed-package checks, including supported earlier chip generations. Keep hardware, inputs and other dependencies fixed where possible; label required dependency changes as a full-stack upgrade.
3. Measure first-use compilation and steady-state performance separately, with diagnostic operator logging disabled. For supported model deployments, use FEP-0140/FEP-0141's agreed performance, load and stability cases, including throughput, TTFT/TPOT and resource behavior.
4. Restore the previous working image, repeat T1 and rerun the same representative operator or model workload.

**Pass and evidence:** required correctness checks continue to pass, performance and stability meet the supplied workload-specific limits, and rollback restores baseline behavior. Save before/after/rollback results and investigate regressions before acceptance. Missing required limits leave the corresponding performance or stability decision pending.

### Supporting tests (G3.1–G3.2, G4.2–G4.3)

For G3.1, use the [XPU specialization regressions proposed in #1422](https://github.com/flagos-ai/FlagTree/blob/0448987d1e0fe0e56d3262a4b87bc75f4ee8a915/third_party/xpu/python/test/unit/test_xpu_python_specialization.py). With pytest and an XPU-configured FlagTree package built from that revision, run from the matching checkout:

```bash
python3 -m pytest third_party/xpu/python/test/unit/test_xpu_python_specialization.py -q
```

**Pass:** shared disassembly code remains shared; TensorDescriptor selection, language exports and root-module function hooks use the intended XPU implementations. These import/behavior tests do not build or inspect wheel contents or launch a device kernel; T6 remains required. For G3.2, check build-log selection and compilation commands, then run the applicable T2/T3 workloads.

- Use the [FlagTree test action](https://github.com/flagos-ai/FlagTree/tree/20e0d0880518c9c77e445a579446337cdcacf4d7/.github/actions/run-flaggems-test) with the platform's required operator list and full parameter set, setting the action input `first-parameter-only: false`. Pin the same runner and operator-library revisions for baseline and candidate. Apply the matching `assets/gems/<tag>/conftest.py` override where provided; otherwise verify the checkout's collection/reporting support. FlagGems-vllm requires its separate `assets/gems-vllm/<tag>/conftest.py` and the action input `repo-kind: flaggems-vllm` (`--repo-kind flaggems-vllm` when invoking the runner directly).
- Every required case must execute and pass. Check raw results and case counts for failures, skips, missing cases, collection errors and timeouts; exclusions cannot remove required cases. Require `marks_collection_ok: true` and zero `failed`, `errors` and `not_found` for required cases. The runner can return zero with failures or label an all-skipped operator `Passed`.
- Use the [result comparator](https://github.com/flagos-ai/FlagTree/blob/20e0d0880518c9c77e445a579446337cdcacf4d7/.github/actions/compare-flaggems-test/scripts/compare_test_result.py) with `--exit-code` for baseline regressions, alongside the required-case checks. New backends still need complete required-case results without a historical baseline. The test runner's `--quick` and `--first-parameter-only` options are for smoke tests, not release acceptance.
- Verify each planned specialization item through its build and regression results. Skipped tests and unavailable hardware do not establish a pass.

Where PyTorch Inductor is supported, compare the compiled workload with eager execution. For supported SGLang deployments, use FEP-0141's applicable cases.

### Release acceptance criteria

- Each delivered G1 backend and G2 device has a usable package and passing physical-device tests for its declared scope. G4.1 API/framework cases and G4.2–G4.3 operator cases pass in the release environment.
- G3.1–G3.2 meet 100% of the planned specialization checklist. Record completed items and documented exceptions, with passing build and regression results.
- Required upgrade/regression checks pass. Any change to the delivered scope is explicit; a pending platform, API or test is not recorded as completed support.

## Related PRs

Baseline: [FEP-0098](https://github.com/flagos-ai/community/blob/main/fep/sig-compiler/0098-flagtree-multi-backend-architecture.md).

| Function | Implementation / related PRs | Acceptance |
|---|---|---|
| G1.1 | [#1598](https://github.com/flagos-ai/FlagTree/pull/1598), merged into `triton_v3.8.x`: Intellifusion backend, CModel CI and wheel-delivery workflow. | T1/T2: wheel and physical-device results pending; FlagGems/framework scope TBD. |
| G1.2 | Implementation PRs TBD. | T1/T2: S600 backend, SDK, hardware and operator scope unconfirmed. |
| G1.3 | [#1671](https://github.com/flagos-ai/FlagTree/pull/1671), merged into `main`: EVAS compiler/runtime backend and wheel packaging. [#1972](https://github.com/flagos-ai/FlagTree/pull/1972) proposes the FLIR upgrade, mask lowering, module-cache limits, wheel checks and LPU Graph capture. [FlagGems #10830](https://github.com/flagos-ai/FlagGems/pull/10830) and [FlagGems-vLLM #1593](https://github.com/flagos-ai/FlagGems-vllm/pull/1593) merged the initial [operator backends](../sig-operator/0218-evas-backend-operator-libraries.md). | T1/T2: SDK-matched wheel and physical-device acceptance pending; FlagGems and FlagGems-vLLM operator-suite acceptance tracked alongside the `sig-operator` EVAS FEP. |
| G2.1 | Existing NVIDIA 3.6 backend; B200-specific implementation PRs, if needed, TBD. | T1/T2: B200 package and device acceptance pending. |
| G2.2 | Vendor adaptation and implementation PRs TBD. | T1/T2: SDK, package and hardware acceptance pending. |
| G2.3 | Existing PPU backend and Qwen benchmark infrastructure; 890-specific PRs TBD. | T1/T2: exact SKU, SDK/driver and device acceptance pending. |
| G2.4 | [#1514](https://github.com/flagos-ai/FlagTree/pull/1514) and [#1597](https://github.com/flagos-ai/FlagTree/pull/1597), merged: BW1100 build, FlagGems and Qwen CI configurations. | T1–T4 where supported: release-environment acceptance pending. |
| G2.5 | [#1637](https://github.com/flagos-ai/FlagTree/pull/1637), merged: Ascend 3.6 backend port, including 950 architecture detection and related compilation handling; complete 950 support scope remains to be confirmed. | T1/T2: 950 toolchain, hardware and device acceptance pending. |
| G3.1 | [#1422](https://github.com/flagos-ai/FlagTree/pull/1422), open against `main`: XPU Python specialization. Remaining item-to-PR mapping TBD. | T6, applicable T5 regressions and the specialization checklist pending. |
| G3.2 | Existing `main` foundations: [#1107](https://github.com/flagos-ai/FlagTree/pull/1107) (MetaX) and [#1293](https://github.com/flagos-ai/FlagTree/pull/1293) (Iluvatar), merged; #1293 retains CMake work for a later step. [#985](https://github.com/flagos-ai/FlagTree/pull/985), Draft: MThreads C++ specialization. Remaining item-to-PR mapping TBD. | T6, applicable T5 regressions and completion of the planned checklist remain pending. |
| G4.1 | Required API implementation PRs TBD. Related [#1507](https://github.com/flagos-ai/FlagTree/pull/1507) is open and restores `triton_key` on Ascend 3.5 only. | T4: required API inventory and caller coverage pending; #1507 does not establish 3.7 API coverage. |
| G4.2–G4.3 | Existing examples and FlagGems tests linked in T2/T3; additional compatibility-fix PRs TBD. | T2/T3/T5 and full operator regression pending for the agreed release configurations. |

Test infrastructure: [#1443](https://github.com/flagos-ai/FlagTree/pull/1443) and [#1647](https://github.com/flagos-ai/FlagTree/pull/1647), merged, provide the shared FlagGems CI assets and FlagGems-vllm test integration. [#1874](https://github.com/flagos-ai/FlagTree/pull/1874), open, restores EVAS build/test CI; it is separate from the merged backend and device acceptance.
