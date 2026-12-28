# FEP-0139: Offline One-Click Installer for FlagOS Runtime and App

**Status:** `Provisional`

**Created:** 2026-10-14

**Owner:** @tengqm

**SIG:** sig-os

**Target Version:** FlagOS 2.3

---

## Summary

Provide an offline archive from [build-infra](https://github.com/flagos-ai/build-infra) that installs the FlagOS runtime and application Python layers without network access. The first target is vLLM on Linux x86_64 with the NVIDIA CUDA 12.8 backend. The host supplies the compatible driver and model weights.

## FlagOS 2.3 release

[GA manifest](https://github.com/flagos-ai/community/blob/main/release/2.3/release-2.3.yaml) · [vllm-plugin-FL `v0.3.1`](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.3.1) · [vllm-plugin-FL `v0.5.0`](https://github.com/flagos-ai/vllm-plugin-FL/tree/v0.5.0)

The offline installer and launcher are in build-infra. The [original vLLM 0.24 bundle recipe](https://github.com/flagos-ai/build-infra/blob/2da00067df391a0207b752fa0f28d335d781c3d1/packaging/vllm/app-versions.yaml) pinned plugin 0.3.0. The GA manifest pins v0.3.1.

**Known issues** — The CUDA 12.8 archive, its wheel hashes and a local-model serving result with plugin 0.3.1 have not been identified. [Acceptance #240](https://github.com/flagos-ai/community/issues/240)

**Next release** — Build the offline archive with the manifest-aligned plugin pin. [Bundle correction](https://github.com/flagos-ai/build-infra/pull/2508) [Follow-up #241](https://github.com/flagos-ai/community/issues/241)

## Motivation

Hosts without package-index access need a complete local dependency set, a Python runtime and an application launcher. Reusing the runtime/application build configuration keeps the offline distribution aligned with the container stack defined by [FEP-0019](0019-unified-package-integration.md).

### Goals

- **G1:** Build a runtime/app archive and install one bundled application version into a selected prefix without network access or host Python.
- **G2:** Record wheel provenance and hashes; verify the required dependency set and artifact integrity for each supported application version.
- **G3:** Provide compiler selection, vendor environment files and the application launcher, and verify actual device execution.
- **G4:** Verify offline installation and a local-model inference request on the target platform.

### Non-Goals

Bundling vendor drivers/SDKs, model weights or datasets; installing native deb/rpm packages; automatic support for additional vendors or arbitrary vLLM versions.

## Proposal

Extract the archive, then run its installer:

```bash
tar xzf flagos-vllm-nvidia-cuda12.8-2.3.0.tar.gz
cd flagos-vllm-nvidia-cuda12.8-2.3.0
./install.sh --prefix "$INSTALL_PREFIX" --app-version 0.24.0
```

The prefix must be writable by the installing user. The installer consumes the local wheelhouse and embedded Python payload, selects one bundled app version and creates environment files and `vllm-serve` under the prefix. The artifact is a regular `tar.gz` archive.

## Design Details

### G1–G2: Bundle construction and integrity

Resolve the runtime from `configs.yaml` and application pins from `packaging/vllm/app-versions.yaml`. Include only versions also present in the backend's matching `deps_app` entries. Validate the bundle dependency pins for each supported vLLM version against its GA plugin tag.

The archive contains `install.sh`, `meta.env`, `MANIFEST`, runtime and per-version requirements, `wheelhouse/` and Python/bootstrap payloads. `MANIFEST` records each wheel's filename, SHA-256 and source index. Reuse a shared wheel only when its hash matches; matching filenames or package pins alone do not prove artifact identity.

Compare the selected runtime/app requirements and resolved artifacts with the corresponding image build. Top-level name/version coverage does not establish transitive dependency or byte equality. Preserve the resolved dependency and hash records needed to check those properties.

### G1, G3: Installed layout

Install the environment under `$INSTALL_PREFIX`, with compiler packages in `$INSTALL_PREFIX/flagtree` and `$INSTALL_PREFIX/triton`. The managed CPython is installed under the installing user's `$HOME/.local/share/uv/python`; the environment depends on that location and is not independently relocatable.

Source the prefix's profile scripts to select the compiler in the current shell. The `compiler` shell function updates `PYTHONPATH`; running the standalone compiler shim cannot modify its parent shell. The application launcher sources the profile scripts before starting the vLLM API server.

Vendor drivers/SDKs remain host prerequisites. Import checks validate Python loading; a device operation and compiled kernel must also execute to validate the runtime path.

### G4: Version changes

Qualify each application version in a fresh prefix. Retain the previous prefix and its managed Python installation for rollback. In-place migration and prefix relocation are outside scope.

**TBD:** Complete dependency/hash comparison and collision rejection; release artifact URL; local-model serving case and output criteria; verified host/driver matrix.

## Packaging

**Target vendor/platform:** NVIDIA CUDA 12.8, Linux x86_64. The verification workflow uses Ubuntu 22.04 as its host-library baseline.

**Wheel packaging:** No. The deliverable is `flagos-<app>-<vendor>-<backend>-<version>.tar.gz`, containing wheels and bootstrap assets.

Build in build-infra:

```bash
python scripts/build_bundle.py vllm nvidia-cuda12.8 --dry-run
python scripts/build_bundle.py vllm nvidia-cuda12.8
```

The `.github/workflows/bundle.yml` workflow builds and publishes bundles under `flagos-filestore/bundle/`. Record the source revision, resolved pins, manifest and archive digest with the artifact.

## Test Plan

### T1 — G1, G2: Contents and offline installation

Set `BUNDLE` to the built archive and run from build-infra:

```bash
python scripts/verify_bundle.py "$BUNDLE" --check-wheels
bash scripts/verify_bundle.sh "$BUNDLE" --app-version 0.24.0
```

Expected: required top-level wheel names/versions are present, installation succeeds inside the network-disabled container, and the device/compiled-kernel smoke checks pass. Repeat for every bundled application version. The current verifier does not establish complete dependency/hash equality; that G2 check remains TBD.

### T2 — G3: Compiler selection and execution

On the installed target, with the build-infra smoke script available, run in Bash:

```bash
set -e
for profile in "$INSTALL_PREFIX"/etc/profile.d/*.sh; do source "$profile"; done
for selected_compiler in triton flagtree; do
  compiler "$selected_compiler"
  "$INSTALL_PREFIX/bin/python" -c \
    'import pathlib,sys,triton; assert pathlib.Path(triton.__file__).resolve().is_relative_to(pathlib.Path(sys.argv[1]).resolve())' \
    "$INSTALL_PREFIX/$selected_compiler"
  "$INSTALL_PREFIX/bin/python" "$BUILD_INFRA/scripts/bundle/smoke.py"
done
```

Expected: each bundled compiler resolves from its selected directory and completes the device and `torch.compile` execution checks. A printed compiler name or successful import alone is insufficient.

### T3 — G4: Serve a local model offline

With external network access disabled and model/tokenizer files already present, start the launcher:

```bash
"$INSTALL_PREFIX/bin/vllm-serve" --model "$MODEL_PATH" \
  --served-model-name offline-model --host 127.0.0.1 --port 8000
```

After readiness, send a request from a second shell:

```bash
curl --fail-with-body http://127.0.0.1:8000/v1/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"offline-model","prompt":"Hello","max_tokens":8,"temperature":0}'
```

Expected: the server loads the local model, executes on the selected device and returns a valid completion matching the case's agreed output criteria without remote downloads. A `--help` response is not serving acceptance. The model and numerical/output criteria remain TBD.

### Release acceptance

For every bundled version, require dependency/integrity checks, T1–T3 results and the tested host/driver configuration. Missing hardware, compiler or model-serving evidence remains incomplete.

## Related PRs

build-infra `main` · Offline bundle creation, launcher smoke test and per-version environment selection — [build-infra#1348](https://github.com/flagos-ai/build-infra/pull/1348), [build-infra#1365](https://github.com/flagos-ai/build-infra/pull/1365), [build-infra#2443](https://github.com/flagos-ai/build-infra/pull/2443).
