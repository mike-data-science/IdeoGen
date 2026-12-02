# Campaign discovery worker

This collector belongs to Campaigns → Discover campaigns. My campaigns retains the existing local source-video workspace. Discovery records live separately in `IDEOGEN_HOME/campaign_discovery.sqlite3`; they are not automatic enrollments or generated-video jobs.

The official public discovery page is <https://contentrewards.com/c/discover>. On 28 November 2026 the public page exposed campaign links. The observed Pranos campaign at <https://contentrewards.com/c/campaigns/5d2dc18b-a699-460f-8390-7b0074c5d998> exposed public description and payout metadata but displayed **Visible once you join** for full content requirements. No enrollment, payment or private access was performed. Public description is not a substitute for a complete brief.

The collector should report inaccessible requirements honestly, retain previously verified rule revisions, and expose the campaign link for authorized manual access. It must not interpret inaccessible rules as empty rules or a missing campaign as proof of closure.

## VM operation

1. Transfer new source files as well as edits; a clone of the previous commit is insufficient.
2. Start **one** backend process/worker with the existing environment and this additional variable:

   ```bash
   export IDEOGEN_ENABLE_CAMPAIGN_WORKER=1
   ```

3. Open the frontend with `?demo=0#campaigns`. Confirm the live workspace is selected. Configure allowed public sources in Discover campaigns and enable automatic checks. Default interval is **8 hours**, approximately three checks per day while the VM/backend is running. This is elapsed scheduling, not three guaranteed wall-clock slots. Missed downtime is not replayed as a burst.
4. Use Check now for a bounded first collection. Inspect the source and rule-access statuses. Do not treat partial results as exhaustive platform coverage.
5. Configure the saved-session support below when an account is available. If a campaign requires membership or approval, that access still needs to be obtained manually; the collector does not automatically join campaigns or bypass restrictions.

## Dedicated account and saved session

The collector now supports an optional, private Playwright storage-state file. Create the dedicated account and sign in manually on Content Rewards. Passwords and one-time codes stay in that browser; do not paste them or the session file into chat. Login and campaign membership are separate: only a campaign the account can actually access can expose its complete requirements.

Run this command yourself in a graphical session when ready:

```powershell
node app/scripts/createCampaignSession.mjs
```

It opens a new browser for manual login. When finished, type `SAVE` in the terminal to capture site-scoped session state. No campaign is automatically joined, applied to, paid for or submitted to. An ordinary terminal exit/cancellation does not replace a previous session.

The default private file is `IDEOGEN_HOME/private/campaign-session.json`, or `~/.ideogen/private/campaign-session.json`. An explicit outside-repository path can be selected with `--state` and configured for the backend through `IDEOGEN_CAMPAIGN_SESSION_FILE`. On Linux the file must have owner-only permissions (600); protect it as an account credential. The capture helper filters out unrelated domains and the repository ignores these session filenames defensively. No cookie values are returned by the API or stored in campaign tables.

The current lightweight worker reuses **HTTP cookies** for allowlisted campaign/discovery pages. It does not convert localStorage/IndexedDB tokens into guessed API headers or execute page JavaScript. If that site/account flow needs browser-only storage or JavaScript to expose the brief, an authenticated browser worker is still needed; this mode is explicitly unverified until tested with the real account. The capture helper preserves supported site browser state for that future adapter, but the HTTP collector does not claim to consume all of it.

The page reports public access, saved-session availability, expiration/invalid state and a need to sign in again. A loaded cookie file is never labeled verified account access. Expired configured sessions fail closed; capturing a fresh session is picked up on the next check. Session-cookie refreshes survive within the running HTTP worker, but automatic refresh-token login and automatic state export are not implemented; recapture if the session expires or stops surviving a worker restart.

Mechanism reference: [Playwright authentication-state documentation](https://playwright.dev/docs/auth). Content Rewards still displays membership gates on the [public campaign checked during development](https://contentrewards.com/c/campaigns/5d2dc18b-a699-460f-8390-7b0074c5d998). We have not created the dedicated account or verified private requirements with it.

## Campaigns actually stored in the application

The original two-row probe remains separate. A later public check on 28 November saved **83 observed campaign listings in the application's actual database**, `C:\Users\Mike\.ideogen\campaign_discovery.sqlite3`. Only two detail pages were checked in that bounded run; both required membership, and the other **81 listings are marked Details pending**. No private rules were obtained. Automatic scheduling remains off on the laptop.

All observed listing URLs are now saved before bounded detail retrieval. Pending rows appear in Discover campaigns instead of being absent until inspected. The detail worker still rotates through at most 20 per run. Successful detail checks also retain bounded visible page sections and their source hash; these may include observed descriptions, budgets and requirements, but are not a normalized or exhaustive export of the platform. Script content and pre-campaign navigation are excluded from those section snapshots. A source-access marker distinguishes public retrieval from a saved-session attempt.

Use the normal real backend with `?demo=0#campaigns` to read the application's database. `?demo=1` intentionally uses isolated preview data and will not show these real rows. Transfer the database consistently to the VM along with the new source files; do not overwrite an existing VM database blindly. SQLite's backup API can create a consistent copy while preserving the current WAL state. Move the private session separately, if needed; moving it between machines may require a fresh login.

Session/listing update validation: **27 focused Python tests**, **2 browser tests** and TypeScript passed. Tests cover cookie domain/path/expiry isolation, no cookie values in status responses, fail-closed configured sessions, login redirects, pending listings, observed page sections without script tokens, API projection and honest session/membership states. The interactive login helper passed syntax/help checks; actual account creation/login and private-rule retrieval remain untested because no dedicated account/session has been supplied.

A consistent SQLite backup for VM handoff was created at `C:\Users\Mike\Desktop\IdeoGen-research\vm_handoff\campaign_discovery_20261128T184126Z.sqlite3`, with its adjacent manifest/hash. It contains 83 listing records and no private session. The backup is ready for transfer, not deployed. Keep the existing database if the VM already has newer records and reconcile before replacing it.

The scheduler is not enabled on the laptop by this task. Saving an enabled preference without the VM worker running does not create a laptop background service. The UI reports whether the automatic worker is actually running.

## API

- `GET /api/campaign-discovery/status`
- `GET/PUT /api/campaign-discovery/settings`
- `GET /api/campaign-discovery/campaigns`
- `GET /api/campaign-discovery/campaigns/{id}/history`
- `POST /api/campaign-discovery/run` starts a background text-only run (202); overlapping requests return 409.

This is an in-process scheduler, not a system service or distributed queue. Keep the backend alive on the VM; use the VM's existing service management. The application does not install a service, OS timer, credentials or browser session automatically.

## Verification on 28 November 2026

Gemini 4 Argon was invoked through MCP and established the interface/checkpoint, but its CLI attempts did not deliver code within the execution window. Gemini 4 Neon then implemented the standalone collector and its initial tests. Codex integrated the Campaigns UI/API/scheduler and reviewed the collector, adding stricter robots/backoff handling, rotating detail selection, direct-link collection, durable source identity and interrupted-run recovery.

Local checks: **19 focused Python tests passed**; the demo browser test passed at desktop, 390px and 768px with no JavaScript errors or backend API requests. Tests cover rule changes, retained rules after access failures, robots denial, rate limiting, cross-instance exclusion, background execution, source URL validation, scheduler dispatch and real-store API payloads. Graphify update was attempted but its executable is unavailable on the laptop.

A single live, text-only probe used an isolated database under `IdeoGen-research/campaign_discovery_probe_20261128`, with automatic scheduling disabled and a two-detail-page limit. The initial 1 MB response cap was too small for the public app shell; the bounded HTML cap is now **4 MB**. The successful probe found **83 campaign links**, checked **2** details, and saved **2 access-required campaigns** with **0 full rule revisions**. This verifies public listing discovery and honest gating, not access to private requirements or exhaustive platform coverage. The probe database is separate from the live application's database.

Run focused tests on the VM with:

```bash
PYTHONPATH=.:pipeline python -m pytest \
  pipeline/tests/test_campaign_discovery.py \
  pipeline/tests/test_campaign_discovery_guards.py \
  backend/tests/test_campaign_discovery_runtime.py -q
```

`Check now` can bypass the ordinary 8-hour interval, but it cannot bypass a recorded access/rate-limit backoff. Automatic checks use the greater of the configured interval and server-provided retry delay. A backend restart records unfinished collection as interrupted rather than leaving the UI permanently busy. Use one backend process as described above.
