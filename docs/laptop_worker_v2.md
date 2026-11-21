# IDEOGEN Laptop Worker v2

2026-10-14. Acquisition only. Existing collection/Analyzer, SourceIdentity, matching, ReferenceDNA, Editor Brain and rendering retain ownership.

## Architecture and ownership

Video Intelligence collection → acquisition coordinator in the **existing jobs SQLite database** → scoped laptop worker → local authenticated yt-dlp → resumable upload → existing content-addressed Assets/collection registration → existing Azure Analyzer. No second acquisition database or intelligence pipeline.

Tables: `acquisition_pairings_v2`, `acquisition_workers_v2`, `acquisition_jobs_v2`. Local per-job cache JSON is a resumable client journal, not a second server registry. Original unpaired campaign/research/source worker endpoints remain compatible and do not receive v2 collection jobs. The new client must explicitly pair; its token does not authorize those legacy endpoints.

`AcquisitionResultV1` has platform/item ID, canonical URL, creator, allowlisted metadata, media/hash, thumbnail, metrics, audio metadata and acquisition provenance (`cloud` / `local_worker`, worker ID, tool/version, capture time). Cloud collection downloads and local completions use this shared portable contract. Unknown metadata stays null. It establishes no professional provenance, review approval, verified source/edit match or learning eligibility.

## Security

- A server-local command issues a 10-minute, single-use pairing code scoped to explicit collection IDs. Azure stores only SHA-256 digests of high-entropy pairing/worker secrets. Pairing returns the bearer token once.
- Token can be rotated or revoked. Every lease/progress/upload/completion validates worker, collection, job and lease ownership. Expired leases cannot complete. Pairing issuance/revocation is not an unauthenticated administrative HTTP API.
- HTTPS is mandatory remotely. Localhost HTTP is allowed through an SSH tunnel. Redirects are not followed with worker credentials. Do **not** use the legacy plain public-IP HTTP endpoint for v2 tokens.
- Cookies, cookie files, browser profile paths, signed format URLs, extractor headers and passwords do not enter Azure metadata. Worker stdout exposes classifications, not extractor stderr, raw requests or credentials.
- Browser cookies are read by local yt-dlp. Authentication configuration is local-only. Local credentials live in `~/.ideogen/laptop-worker-v2.json`, mode 0600 on POSIX; on Windows keep it in the user's protected profile and do not share/sync it. Native Windows ACL behavior has not been validated on this VM.
- Local paths are generated from validated opaque job IDs, never remote filenames. Requests permit public HTTPS platform hosts only. Media is capped at 20 GiB, chunks at 8 MiB and metadata pages at 4 MiB/1,000 records.
- SHA-256 and exact size are rechecked on Azure before attachment. Source/creator identity conflicts fail rather than merge probable records. Source/media role conflicts remain explicit.
- Existing application's collection controls retain their existing app access boundary. This task does not add global user authentication to the legacy application or harden its unrelated unauthenticated endpoints; keep the backend behind your existing trusted access/proxy.

## Supported acquisition

| Platform | Local path | Access behavior |
| --- | --- | --- |
| YouTube | Creator videos/Shorts, playlists, individual metadata and downloads through existing yt-dlp | Browser-cookie availability is not proof of authenticated extraction. Auth/challenge/private/unavailable states are explicit. |
| Instagram | Public profile/reels enumeration and individual post/Reel extraction through existing yt-dlp | Upstream extractor reliability remains a limitation. Challenge/CAPTCHA/checkpoint/cookie-access errors return USER_INTERACTION_REQUIRED; no bypass or challenge solving. |
| TikTok | Boundary/status vocabulary only | Not advertised by default worker; unsupported instead of fake support. |
| Hashtag/search | Existing cloud adapters remain unchanged | Local profile enumeration is preferred; no new hashtag scraper. |

Public-only use is required. Known private/subscriber-only metadata is rejected; local login must not be used to collect private accounts. No top-performing filter is applied. Extractor owns pagination. Discovery results are normalized, deduplicated by stable platform identity, uploaded in pages and queued under the same collection. Complete creator discovery authorizes its results only when the user starts collection acquisition.

## Job lifecycle / resources

Operations: DISCOVER_CREATOR, DISCOVER_CHANNEL, DISCOVER_PLAYLIST, INSPECT_URL and bounded individual DOWNLOAD_ITEM. A batch is a durable set of item jobs, not a separate execution engine.

QUEUED → LEASED → DISCOVERING or DOWNLOADING → UPLOADING → COMPLETE.
Terminal access/failure states: AUTH_REQUIRED, RATE_LIMITED, USER_INTERACTION_REQUIRED, UNAVAILABLE, UNSUPPORTED, FAILED.

Lease: 180 seconds; client renews every 25 seconds. Restart reconnects to the same lease/cache. Expired leases can be reclaimed; three lease attempts require explicit retry thereafter. Server/transport failures preserve cache and are bounded before reporting failure where the server is reachable. One item's failure does not fail the queue. Priority: reference downloads, explicit likely matching source candidates, remaining sources; creator discovery precedes downloads.

Default resource ceiling: one download, one upload worker, 50 GiB cache. Optional CLI ceilings are 1–2; coordinator currently grants one active job per worker, so choosing two does not increase per-device concurrency. yt-dlp supports optional bandwidth limit; this implementation adds no parallel media chunk fan-out. Do not start additional copies of the client against the same state/cache.

## Upload and resume

`POST /api/worker/v2/jobs/{id}/upload` with media SHA-256/size returns the committed offset or `already_present`. `PUT` accepts the next bounded chunk with lease header and offset. Chunk writes flush/fsync before committing offset to SQLite. A file tail left by an interrupted DB commit is truncated to the last acknowledged offset. Existing content objects avoid uploading duplicate bytes; final hash verification still runs.

Completion attaches through existing `_acquired`/Assets registration and marks DOWNLOADED plus durable analysis-pending state. Analyzer wake-up processes only acquired pending items, not unrelated failed downloads or full-catalog rediscovery. Startup recovery recognizes this pending flag. The existing collection resource lock bounds analysis. A paused collection remains paused; resume through existing collection controls when desired.

Worker keeps media and metadata checkpoints after failed transfer. It deletes local media only after remote COMPLETE confirms persistence. Server partials use generated `.part` names; operator cleanup only removes old non-resumable/terminal uploads (see command below). Files needed by unresolved access/network jobs remain protected from automatic cleanup.

## Windows setup and commands

Download `artifacts/laptop_worker_v2/laptop_worker_v2_windows.zip` using SCP from your Azure SSH host. It contains the worker and only its portable pipeline dependencies, **no secrets**. Use Python 3.10+ with existing `requests`/`httpx`; FFmpeg must be on PATH for stream merging. yt-dlp can be on PATH or use the existing managed binary mechanism. No WSL or Analyzer/model installation is required.

```powershell
scp azureuser@<AZURE_SSH_HOST>:/data/IDEOGEN/artifacts/laptop_worker_v2/laptop_worker_v2_windows.zip .
Expand-Archive .\laptop_worker_v2_windows.zip -DestinationPath .\ideogen-worker -Force
cd .\ideogen-worker
# Keep this tunnel open in a separate terminal:
ssh -N -L 8001:127.0.0.1:8000 azureuser@<AZURE_SSH_HOST>
# In another terminal, inside ideogen-worker:
py laptop_worker.py pair --server-url http://127.0.0.1:8001 --cookies-from-browser firefox
py laptop_worker.py start
```

Use your actual browser. `firefox:PROFILE` / `edge:PROFILE` and other yt-dlp-supported profile strings are accepted. Browser/Windows cookie encryption or locked profiles may require normal user interaction; do not weaken encryption or bypass challenges. A local Netscape cookie file may be selected with `--cookies "C:\Users\Your Name\cookies.txt"` instead, but is never uploaded. Do not combine browser and file options. yt-dlp authentication guidance: [official FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ).

```powershell
py laptop_worker.py status
py laptop_worker.py pause
py laptop_worker.py resume
py laptop_worker.py open-browser
py laptop_worker.py retry
py laptop_worker.py rotate
py laptop_worker.py logout
```

Pause stops new leases; an in-progress job finishes. Ctrl+C stops the client, preserving cache. Retry only requeues this worker's existing failed jobs; it does not discover new content. After token rotation, restart an already running client so it reloads credentials. Logout revokes its token and deletes its local pairing file.

Optional pairing settings: `--cache "D:\IDEOGEN Cache" --max-downloads 1 --max-upload-workers 1 --max-cache-gb 50 --bandwidth 8M`. Generated filenames are short ASCII job IDs, so creator Unicode names never become media filenames. Windows path/import behavior is covered synthetically; native Windows/DPAPI success still needs user validation.

## Server-local operations

From `/data/IDEOGEN` on Azure:

```bash
export PYTHONPATH=pipeline:.
.venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli pairing --name "Windows laptop" --collection analysis_collection_928f7302bcae4be9 > ~/.ideogen/laptop-worker-pairing.txt
chmod 600 ~/.ideogen/laptop-worker-pairing.txt
cat ~/.ideogen/laptop-worker-pairing.txt
.venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli worker-status analysis_collection_928f7302bcae4be9
.venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli route-to-worker analysis_collection_928f7302bcae4be9 --preview
.venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli retry-worker-failures analysis_collection_928f7302bcae4be9
.venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli revoke <worker_id>
.venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli cleanup-uploads --older-than-days 7
```

**Only after approving the full run**, execute:

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.worker_cli route-to-worker analysis_collection_928f7302bcae4be9
```

Or Video Intelligence → Analyze → Double Coverage → Laptop acquisition → Send to laptop → review counts → Start full acquisition. No mass run starts from pairing, heartbeat, preview or opening the collection. User must explicitly start. Do not start while the collection engine is running/queued; pause it first.

For a bounded test, `route-to-worker ... --item-id <existing-collection-item-id>` queues only that item. No Instagram full-profile discovery was run as part of validation.

## UI

Existing collection workspace gains one compact acquisition strip: connected worker, per-platform queue/progress, Needs interaction, Refresh and Send to laptop. Full-run confirmation shows waiting downloads, blocked discovery inputs, cached items and Unknown media GB where unmeasured. Polling is bounded to 10 seconds while connected/queued; reference/source evidence caches are unchanged. Errors remain classified rather than exposing raw logs. See `artifacts/laptop_worker_v2/worker_connected_progress.png` (fixture UI, not a claim that all real jobs succeeded).

## Persistence / portability

Back up the existing jobs SQLite database consistently (including these worker/job tables), Dataset registry, content-addressed objects and existing SourceIdentity/job artifacts. Worker tables are already inside the existing DB; they are not exported by the older collection-only metadata snapshot. Do not rely on that snapshot alone to restore worker leases. Local cache is resumable, but browser sessions/cookies are local secrets and are **not** part of Azure backup. After VM loss, restore DB/objects; pair again if bearer credentials were lost/revoked. Remote backup verification was not performed here.

## Validation and acceptance state

Automated fixtures cover one-time pairing/scope, heartbeat, expiry/reclaim/restart, rotation/revocation, cloud failure fallback, Instagram access states, chunk resume/unacknowledged tails, SHA mismatch, exact-hash dedupe, collection attachment, isolated analysis handoff, metadata redaction, Windows-compatible imports/paths and refusal of arbitrary file/nonplatform URLs. Browser checks mock write actions and prove confirmation precedes full-run queueing. Production frontend build passes; no full suite.

Real Windows worker `worker_f223c1fcaa1bc439` paired and heartbeated against Azure on 2026-10-14. Only two authorized real YouTube items were queued:

| Item | Kind | Result observed |
| --- | --- | --- |
| `0A_93LsehFM` | 23-second Short | USER_INTERACTION_REQUIRED |
| `CUXbgqvVOrU` | 1,629-second long-form source | USER_INTERACTION_REQUIRED |

No successful real media upload/analysis handoff can be claimed from these two attempts. Exact local challenge cause is intentionally not inferred from the generic state; no cookie or extractor diagnostic was sent to Azure. Instagram real validation was not attempted: user elected self-service closure before supplying a public Reel URL. Synthetic challenge classification is verified, not real Instagram authentication.

At preview: 189 waiting downloads, one blocked Instagram discovery input, 32 source records, 22 cached items; GB unknown. No full acquisition launched. Pairing/backend queue flow is live, but **end-to-end real authenticated acquisition remains unverified** until the user resolves local access and retries. The user may proceed independently using the controls/commands above.

## Cookie-file compatibility fix

The initial v2 pairing stored a browser choice and omitted the old worker's implicit script-local `cookies.txt` fallback. Existing cookie files were therefore not used unless selected during pairing. This was a local configuration regression, not evidence that the user's sessions expired. The exact browser read failure cannot be established from the original generic USER_INTERACTION_REQUIRED classification.

`start --cookies` now overrides/saves the local authentication method without re-pairing or changing worker identity. `start --cookies-from-browser` is mutually exclusive. With neither a saved nor explicit method, the worker reuses `IDEOGEN_COOKIES_FILE` or script-local `cookies.txt`, then the browser environment setting. An explicit saved browser continues to win over an incidental local file. File existence/Netscape header is checked locally; no cookie bytes or filename are sent to Azure. Local safe diagnostics distinguish browser decryption, inaccessible cookie DB, invalid file, rejected session and platform challenge without printing raw errors.

A platform AUTH_REQUIRED/RATE_LIMITED/USER_INTERACTION_REQUIRED now blocks further leases for that platform on that worker until explicit resume/retry. Other platforms are unaffected. This prevents one broken login from draining a whole batch. Existing tasks/partials remain intact.

For the user's current paused queue, stop the old process and update the worker files from the newest ZIP (or SCP `laptop_worker.py` and `laptop_worker_v2.py` into the existing worker folder). Keep the SSH tunnel open:

```powershell
py laptop_worker.py resume
py laptop_worker.py start --once --cookies "C:\path\to\cookies.txt"
# Only after that one-item check succeeds:
py laptop_worker.py retry
py laptop_worker.py start
```

The cookie path is a **Windows-local** path. Do not upload the file to Azure. Start saves the selected method for later runs. The presence/format check does not establish cookie freshness or platform permission; an expired session still needs normal renewal.

During the user's subsequent self-service full-run attempt, 29 jobs reported USER_INTERACTION_REQUIRED and 161 remained queued. The worker was paused to prevent further identical failures. No successful real authenticated download was observed before this fix; the updated Windows cookie-file path still requires the user's one-item retry.
