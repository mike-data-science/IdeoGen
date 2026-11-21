# IDEOGEN VM restore runbook v1

## Restore boundaries

Keep `/data/IDEOGEN` and `/data/ideogen` on the new machine initially. Frozen locators, jobs and historical benchmark manifests contain these absolute paths. The current user's `~/.ideogen` is a symlink to `/data/ideogen`. Changing paths before verifying recovery makes missing evidence harder to diagnose.

This VM's remote Git main is older than the unpublished Gold/System Lab work. A normal GitHub clone alone is insufficient. Use the private **base Git bundle through 9c8266a** and the new incremental migration bundle. Both can contain historical sensitive blobs; restrict access.

## 1. Transfer and verify before retiring the old VM

Follow `artifacts/migration_readiness_v1/scp_commands_windows.txt`. Copy the Git bundle pair, recovery reports and P0 state/truth archives first. Then copy the P1 CAS/job media needed for full cached evidence recovery. Never assume “cache” means reproducible: saved model outputs and manual edits are scientific evidence.

Run `sha256sum` on the old VM after creating each archive and `Get-FileHash -Algorithm SHA256` after downloading. Planned archive checksums are UNKNOWN until those files exist. Do not shut down the old VM until a new-VM restore check and required file hashes pass.

## 2. Restore code without losing branch/history

On the new VM, after uploading backups to `/data/migration_backups`:

```bash
umask 077
mkdir -p /data
# Base is self-contained. Incremental bundle requires its 9c8266a prerequisite.
git clone /data/migration_backups/repository.bundle /data/IDEOGEN
cd /data/IDEOGEN
git bundle verify /data/migration_backups/ideogen_migration_incremental.bundle
git fetch /data/migration_backups/ideogen_migration_incremental.bundle \
  refs/heads/checkpoint/pre-vm-migration-2026-10:refs/heads/checkpoint/pre-vm-migration-2026-10
git switch checkpoint/pre-vm-migration-2026-10
```

The source-only tar archive can recover code if Git history transfer is delayed, but does not recreate the branch/history. Extract it only into an empty recovery directory, never over unrelated work.

## 3. Restore private state and data

Archive lists use `/data` as their tar base and contain relative paths. Inspect archive members before extraction; extract only trusted checksummed archives with `tar --zstd -xf <archive> -C /data --no-same-owner`. Do not run `prepare`/`freeze` scripts to manufacture missing benchmark truth.

- Review-truth archive: E3 frozen cases/images/holdout groups, real ledgers and reset backups; DatasetRegistry JSONLs and locators.
- Private app-state archive: consistent SQLite snapshot, job JSON/checkpoints/transcripts, config/OAuth/pairing. Place `migration_backups/private/ideogen_db_snapshot.sqlite3` at `/data/ideogen/db.sqlite3` only on the fresh target, before starting services.
- Important-artifact archive: frozen Analyzer/canonical/E1/E2 outputs, benchmark evidence and experiment history.
- JSON-analysis-object archive: restore hash-verified cached detector facts in the CAS before attempting real evidence/replay tests.
- CAS archive: restore `IDEOGEN/data/dataset_registry/ideogen_dataset/objects/` verbatim. Object-name hashes are saved assertions; transfer archive checksums are independently verified.
- Job-media archive: restores media outside the CAS. Gold is already in the base Git bundle; separate Gold archive is an optional extra copy.

Restore SSH/OAuth/cookies separately with restrictive permissions. Do not publish the private archives, add them to Git or copy device auth blindly. Re-authentication may be preferable for OAuth/tool sessions. The laptop's Azure PEM stays on the laptop.

```bash
export IDEOGEN_HOME=/data/ideogen
export IDEOGEN_DATASET_REGISTRY=/data/IDEOGEN/data/dataset_registry/ideogen_dataset
# If the new user's default home path is needed, create its symlink only when absent.
[ -e "$HOME/.ideogen" ] || ln -s /data/ideogen "$HOME/.ideogen"
```

## 4. Recreate dependencies explicitly

Do not copy `.venv` or node_modules. Captured versions are under `artifacts/migration_readiness_v1/environment/`. Current baseline: Python 3.12, Node 22.23.3, npm 12.1.0, FFmpeg, Linux/libseccomp and T4-class GPU. NVIDIA driver version and the PyTorch CUDA build are separate facts; use `runtime_versions.json`, not the driver's advertised maximum CUDA version.

```bash
cd /data/IDEOGEN
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.txt -e ./pipeline
.venv/bin/python -m pip install jsonschema
# For the existing optional Azure storage paths:
.venv/bin/python -m pip install azure-identity azure-storage-blob
# GPU ONNX overlay is explicit and must match the tested CUDA provider setup:
.venv/bin/python -m pip install -r requirements-gpu.txt
npm --prefix app ci
```

This is a reconstruction recipe, not a guarantee that unconstrained new releases match the captured environment. Compare package versions against `python_freeze.txt` before accepting model results. It is a reference, not a blind replacement for declared requirements. Installed OpenCV CPU/headless distributions currently overlap; do not silently assume identical resolver behavior on a new VM. Torch/torchaudio/transformers/numpy and other direct imports currently rely on transitive declarations; see the declaration audit.

Downloadable model families and pinned HF snapshot revisions are in `model_manifest.json`. No custom trained model was found in the audited locations; UNKNOWN assets must be preserved until identified. Standard models can be downloaded later by existing tooling after explicit authorization. No model download is required for metadata/schema/frontend tests.

Optional browser tests currently expect `/tmp/ideogen-ui-test/node_modules/playwright`; recreate the recorded Playwright 1.64.x test harness and browser installation rather than copying node_modules. Graphify is the `graphifyy` uv tool in this environment; preserve/reinstall the recorded version and the repository skill instructions, then perform AST-only `graphify update .`. Semantic community labels are optional retained P2 material.

## 5. Check before starting anything

```bash
PYTHONPATH=.:pipeline .venv/bin/python scripts/check_migration_restore_v1.py --json
PYTHONPATH=.:pipeline .venv/bin/python -m pytest \
  pipeline/tests/test_regional_provenance_contract_v2.py \
  pipeline/tests/test_regional_visual_ground_truth_v1.py -q
node --test app/tests/systemLabTrace.test.mjs app/tests/systemLabSandbox.test.mjs
npm --prefix app run build
```

The checker never installs, runs inference or changes a ledger. MISSING data is not an empty benchmark, UNKNOWN is not negative evidence, and an intentionally empty E3 ledger must not be populated from archived/reset reviews.

## 6. Start deliberately

Do **not** use `start.sh` as a restore installer: its cwd/entrypoint sequence is stale. `start-ssh.sh` uses the existing venv and correct backend entrypoint, but normal backend startup resumes/reconciles pending research and collections. Audit the restored queues first.

Safe initial metadata-only server (no production worker startup):

```bash
PYTHONPATH=.:pipeline .venv/bin/python -m uvicorn backend.system_lab_sandbox_api:app --host 127.0.0.1 --port 8000
```

After data/queue review, normal application startup is:

```bash
export IDEOGEN_HOME=/data/ideogen
PYTHONPATH=.:pipeline .venv/bin/python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000
# Separate terminal:
npm --prefix app run dev -- --host 127.0.0.1 --port 5173
```

Windows tunnel:

```powershell
ssh -i "C:\Users\Mike\Desktop\ideogen\ai.pem" -L 5173:127.0.0.1:5173 -L 8000:127.0.0.1:8000 azureuser@<NEW_VM_IP>
```

Ollama is a separate systemd service, currently using `/data/ollama`, with public qwen3:8b and qwen3-embedding:0.6b tags. It is optional for read-only System Lab/replay. Do not restart workers or issue analysis jobs as a migration validation step.

## Recovery acceptance

Code build/tests, required ledger/artifact checks, media/CAS reachability and private DB recovery must all be accepted separately. The old VM may be removed only after off-VM checksums and the intended new-VM paths are verified. A local commit or a backup archive sitting on the same VM is not durable backup.
