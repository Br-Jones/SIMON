# SIMON
Simple Intelligent Man On Network

Local-first assistant foundation, v0.1. Windows server, Raspberry Pi satellite planned.

## Windows quick start
Install Python 3.11 (64-bit), Git, then open PowerShell in this repository:
```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```
Open http://127.0.0.1:8000. Installation downloads dependencies; runtime is offline by default. No cloud AI account needed. Calculator, conversions, time and persistent timers work without a model. Browser must be open for timer notifications in this version.

## Local model
Install or build a llama.cpp CUDA server compatible with your GTX 1060 (Pascal, compute capability 6.1) and Phenom II (no AVX). Do not assume current prebuilt binaries support either. Obtain a Qwen3 1.7B Q4 GGUF from a trusted source. Example, after obtaining a compatible executable:
```powershell
.\llama-server.exe -m C:\models\qwen3-1.7b-q4.gguf --host 127.0.0.1 --port 8081 -ngl 99 -c 2048 --alias qwen3-1.7b
```
SIMON uses the local OpenAI-compatible endpoint. SIMON_LLM_PORT and SIMON_MODEL can override the port/model alias. No cloud fallback. Model compatibility and actual latency need hardware testing.

## Skills and privacy
Try "what is three hundred and forty five plus two hundred and fifty three and a half", "how many feet in one mile", "set a timer for two minutes", or "what time is it". Enable online lookup then explicitly say "look up Mount Everest". Only that query is sent to Wikipedia. The local model summarizes retrieved evidence if available; source shown in browser. General chat does not automatically browse in this release. Conversation history lives in browser memory; diagnostic events live in server memory; timer deadlines persist in SQLite. Online permission resets to off on restart. No audio recorded or uploaded. Localhost-only until authenticated satellite transport is implemented.

## Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Next milestones
Hardware diagnostic and compatible GPU runtime, local speech recognition and synthesis, authenticated Raspberry Pi satellite, wake word and echo suppression. No voice or LAN access is implemented yet. Original Privacy and NLP repositories are retained unchanged; the skills here are clean implementations inspired by them.

## v0.2 voice and evidence preview
On Windows, preview the installed local Windows speech voice in the dashboard. Optional Piper neural voice: obtain a compatible Windows x64 Piper executable and its DLLs, extract to voice/piper, and put en_GB-alan-medium.onnx and matching .onnx.json in voice/models. Alternatively set SIMON_PIPER_EXE and SIMON_PIPER_MODEL to absolute paths. No automatic model downloads; review upstream licenses and CPU requirements. The older Phenom II may not run modern Piper binaries. Windows speech is a fallback. Kokoro is not integrated yet. Voice WAV data is temporary and no external speech API is used.

Automatic factual lookup requires both privacy permission and the per-page opt-in. Current question only is sent to Wikipedia; avoid private information in questions when enabled. Source checking is a second local model pass plus conservative numeric matching; this does not establish truth or independent corroboration. Deep currently uses the same check as adaptive; multi-source retrieval is future work. Fast skips the model verification pass, but retains numeric validation. Unretrieved factual responses are marked unverified. Follow-up history remains local. No microphone capture yet.

## v0.3 Knowledge Library
Add text or import TXT, Markdown, CSV or JSON (plain text only, maximum 100,000 characters). Documents and research jobs are stored in data/knowledge.db. Search uses SQLite FTS5; no embedding model required. Public research uses Wikipedia and OpenAlex abstracts, up to five results per job. Jobs run sequentially while the SIMON process runs, can be cancelled, and interrupted jobs are marked on restart. Internet permission resets to off. Public cached results expire after 30 days for retrieval but can still be inspected/deleted. Manual documents do not expire. Only the current question or explicitly supplied topic is sent to external services; no conversation history or manual documents are uploaded. Do not include private data in public research topics. OpenAlex access may require an API key or be rate limited; failures are handled. Evidence checking is not proof of accuracy. Deep mode expands retrieval but does not guarantee independent corroboration. Back up data/knowledge.db locally. Use the dashboard to inspect sources and remove documents.

## v0.4 research projects and microphone preview
Research Projects plan up to four public subtopics using the local LLM (with a deterministic fallback), collect up to 20 unique documents, and link them to the project. Start from the dashboard or type "research project astronomy". Projects share the existing single research worker; cancel or disable internet to stop subsequent requests. Queued/running projects are marked interrupted on restart, not resumed automatically. Public generated subtopics are transmitted; do not include private information in a project topic. Local question rewriting uses conversation history only for local retrieval; external requests still use the current question alone. Retrieval is lexical, not vector semantic search.

For local microphone input, install a whisper.cpp Windows build compatible with the Phenom II and GTX 1060, with matching runtime DLLs, in voice/whisper (whisper-cli.exe), and a ggml-base.en.bin model in voice/models. Alternatively configure SIMON_WHISPER_EXE and SIMON_WHISPER_MODEL absolute paths. Use upstream trusted releases and models; no automatic download. Dashboard Mic records up to 30 seconds, sends 16 kHz PCM to localhost, transcribes via CLI, deletes temporary files and fills the text box for review. No cloud speech API. Speech synthesis remains Piper/Windows. No wake word, streaming TTS, satellite or Kokoro integration yet. Hardware compatibility must be tested.


## v0.5 bounded research agent
Recognized factual questions use local FTS evidence, registered public providers (Wikipedia, Wikidata descriptions, OpenAlex abstracts, Crossref abstracts), and optional self-hosted SearXNG. Set SIMON_SEARXNG_URL to your own configured instance with JSON output enabled, then restart. No automatic public SearXNG endpoint or arbitrary URL crawling. Search snippets are weaker evidence than full pages; the agent does not independently verify all sources. Provider failures are visible in Activity. The current question alone is used for outbound searches, and public lookup permission must be enabled. Claim extraction requires exact supporting quotes and numeric agreement, then a separate skeptical local-model pass. Failed checks trigger a bounded retry; unsupported answers are withheld. Multiple providers do not establish independent corroboration. No full-page fetching, vector embeddings, or guaranteed accuracy. Fast mode still checks claims; deep mode searches even when local documents are present. Existing deterministic skills and film index remain intact.


## LAN access (v0.5.1)
The normal start.ps1 remains localhost-only. Stop it, find the server's private IPv4 via ipconfig, and run powershell -ExecutionPolicy Bypass -File .\\start-lan.ps1 -LanIP 192.168.1.10 (substitute your address). Choose a unique password at least 16 characters; username simon. Open http://SERVER-IP:8000 on a trusted LAN computer. A Windows firewall inbound TCP 8000 rule limited to Private profile and LocalSubnet may be required; do not port forward. The launcher binds only to the selected IP and disables proxy-header trust. All users share the library, timers, settings and activity; browser chat histories remain separate. HTTP Basic credentials and data are NOT encrypted: use trusted home networks only, no guest/public Wi-Fi. For sensitive use configure trusted HTTPS before enabling access. Remote browser microphone requires secure context (HTTPS); text and audio playback work on HTTP. llama.cpp remains localhost-only. Password is held in process environment, not committed or written to disk; chosen each start. No individual user accounts yet.


## v0.5.2 retrieval diagnostics and practical verification
The factual agent uses plain short answers, numerical checks and a separate SUPPORTED/PARTIAL/UNSUPPORTED model pass rather than requiring exact JSON quotations from a 1.7B model. If verification fails, raw retrieved excerpts are shown with evidence_only status; no rejected model draft is presented as fact. Provider errors, empty searches and disabled lookup are distinguished. Use Activity > Search diagnostics after enabling online permission; this sends the fixed public query Albert Einstein to configured providers. Model output budget increased to 320 tokens and /no_think moved to the user prompt. General web search still requires configured SearXNG. Source consistency is not a calibrated confidence score or independent fact verification.

### Retrieval relevance correction
General factual requests prefer entity-first encyclopedia searches and exclude academic abstracts unless the question indicates research/science intent. Cached academic documents no longer block ordinary lookups. Relevant sentence selection and entity-title ranking improve evidence quality. Academic research projects are unchanged.


## v0.5.3 public HTTP identification
Public clients use one shared User-Agent, defaulting to the exact SIMONBot identifier confirmed to work against Wikimedia on the target server. Override via SIMON_PUBLIC_USER_AGENT with a descriptive application identifier and valid contact URL. TLS verification remains enabled. No changes to local llama.cpp requests. Provider-specific rate limits still apply.


## v0.6 experimental multi-agent engine
V2 is default in the dashboard; switch to Legacy to compare. Existing local skills bypass both. V2 uses Qwen for public query planning, independent exact-passage extraction, per-source relevance checks, evidence comparison, final composition and a final support check. No additional AI models. Set SIMON_SEARXNG_URL to a trusted self-hosted SearXNG instance with JSON format enabled BEFORE launching SIMON to enable broad search and public HTML reading. Without it, V2 uses Wikipedia and topic-appropriate Crossref only; general web search is NOT installed by this update. Reader rejects private/non-global addresses, credentials, nonstandard ports, unsupported content and revalidates redirects; connects to the validated address with TLS verification. It reads bounded HTML/plain text, no scripts or PDFs. Respect publisher access policies; full-page retrieval is best effort. V2 currently reads a limited number of candidate pages, not guaranteed independent domains. Exact quotes and model judgments do not prove truth. Public search planning receives only current question, not local documents/history. Online permission required. Existing research-project worker is unchanged. Test before relying on answers.


## v0.6.3 Intelligence Lab and search setup
The dashboard runs the original 12-question benchmark sequentially using current settings; results are keyword matches, not a factual accuracy guarantee. Export JSON for manual review; latest completed run is saved in browser localStorage. The private GPU question has online lookup disabled. Baseline v0.6.2: 9/12 correct by manual review, one incorrect, two incomplete (minor Tolkien initial omission accepted). The SearXNG compose template binds only to loopback port 8082, enables JSON, and uses a locally generated secret. Run powershell -ExecutionPolicy Bypass -File .\\search\\setup.ps1 only on a machine with a working Docker runtime. The Phenom II / Windows 10 server may not support current Docker Desktop; prefer a separate supported Linux host if needed. Do not expose the unauthenticated search service to the public Internet. Set SIMON_SEARXNG_URL in the same shell before starting SIMON. No automatic installation or public-instance fallback. Upstream search engines receive queries and may rate-limit. See https://docs.searxng.org/admin/installation-searxng.html. Full-page extraction remains best effort. Natural response prompt preserves numbers and expands units; no automatic conversions added. Research retry strategy remains bounded as before.


## v0.7.0 experimental fact-first QA
V3 is default; V2 and Legacy remain selectable. V3 extracts a short answer value and passage ID, verifies the value is copied from source text, asks a separate relevance check, groups normalized values by publisher, and avoids choosing between equally supported conflicting short facts. Source weights are heuristic retrieval preferences, not trust certifications; social media is excluded from general factual retrieval. Exact normalized grouping does not fully resolve unit equivalence, and all semantic checks share the same small model. Research Inspector shows actual candidate passages, agent outputs, query, sources and elapsed timestamps in each chat/benchmark response. Inspector data may contain private local passages; benchmark JSON export and browser storage are local but should be treated as private. No external history or private context is sent to search. Baseline v0.6.3 with SearXNG: 10/12 keyword matches, one incorrect landing date and one incomplete Everest answer. V3 remains experimental until live regression testing. Benchmark remains 12 fixed questions; Tolkien matching now requires all initials.


## v0.8.0 simple two-agent QA
Default engine is Simple; V2, V3 and Legacy remain available. Straightforward public questions are sent unchanged to SearXNG, no model planner. Python ranks prose passages; one local extraction call per source provides advisory plain text used to rank original source passages. No JSON or mandatory model verifier. The final local answer agent receives bounded original source passages, and numeric presence checking rejects unsupported numbers. Results use source_based, not verified, since this is not independent semantic validation. Main/article extraction and block boundaries improve web text; protected public-IP reader remains in place. No live model evaluation performed by development environment. Source limit is bounded, retries happen on weak retrieval, and cache fallback is title-filtered. Prior V3 failure baseline: 0/4 direct answers and 13.65s average. Research Inspector retains candidate text, extraction, actual selected evidence and final output.


## Password-free LAN testing (v0.8.1)
Add -NoPassword to start-lan.ps1 to skip the password prompt and HTTP Basic login for that run only. Normal launches still require authentication. Private-IP binding, host and origin checks remain enabled. Anyone on the reachable private network can use the API and access/change local knowledge in this mode; use only on a trusted isolated network, never port-forward it. /api/status reports lan_password_required.


## v0.8.2 Hybrid passage QA
New selectable default uses overlapping sentence-preserving chunks (approximately 90 words, 28 overlap), pure Python BM25, optional MiniLM semantic embeddings and cross-encoder reranking. RRF combines lexical and semantic ranks over a bounded lexical candidate pool. Complete chunks are assembled under a character budget. The final Qwen answer retains numeric presence checks. Simple QA remains available as baseline. Local manual documents may match body terms. Neural dependencies are not installed by normal startup; use setup-retrieval.ps1 only if hardware/runtime compatible. It installs a separate environment and downloads models for explicit setup. Inference runs offline in isolated subprocesses with timeouts; worker failures fall back to lexical ranking and appear in Research Inspector. This initial implementation reloads models per scoring call and may be slow. The no-AVX Phenom II may not support modern PyTorch; do not assume CUDA solves host CPU requirements. No runtime compatibility confirmed. Benchmark exports include ranking mode and ranked chunks. The optional neural path is not required to run the benchmark. To enable after a successful smoke test, set the environment variables printed by setup in the startup shell. To disable, remove Env:SIMON_RETRIEVAL_PYTHON. No private evidence goes to model providers; only original public question is sent to web search.


## v0.9.0 Adaptive Evidence Engine (experimental)
The new default engine classifies answer types, ranks individual answer-bearing sentences separately from article titles, limits repeated publishers, and retries after failed grounding. It uses the original current question only for public search, prioritizes manual local documents, retains the original five engines, and requires no additional model downloads. Structured extraction checks exact source quotes, but is advisory; the final local model performs a separate semantic check and numeric validation. These are heuristic checks, not independent truth verification. The retry budget limits rounds; individual blocking provider/model calls may exceed the soft elapsed-time limit. Research Inspector exposes plans, ranks, context, extraction and verdicts. Live accuracy and latency on target hardware are not yet measured. No change to LAN or voice configuration.


## v0.9.1 Evidence Consensus (experimental)
New default `consensus` engine preserves v0.9.0 as `adaptive`. Removes unconditional JSON extraction and YES/NO gating; direct measurement consensus uses normalized units, multiple publisher domains and conservative qualifiers. Other answers receive lightweight numeric grounding and are labelled source_based, not verified. Deep mode requests focused review. Search retries retain the original public query and strongest ranked evidence. HTML table cells stay together. Inspector includes bounded evidence snapshots for offline replay; snapshots may contain private local knowledge, so keep exports private. No extra dependencies. Publisher agreement is not proof of independence or truth, and general semantic validation remains heuristic. Live benchmark and CI must be checked before claiming performance gains.


## v0.9.2 Structured Evidence (experimental)
New `structured` engine preserves `consensus` as the prior baseline. Adds local hardware aliases, author-role checking and exact-title Wikipedia lookup, list-focused passage recovery, narrow count/date/author agreement, structured replay separate from truncated diagnostic traces, and optional expanded 100-question suite. Quick 12 remains unchanged. Expanded private tests use an ephemeral synthetic fixture through the structured engine, regardless of selected engine, and never enable internet permission. Scores are heuristic; ambiguity, explanations and conflicting facts need manual review. Replay uses ranked snapshots, not complete raw pages. Exports may contain private evidence. No new dependencies.


## v0.9.3 Semantic Evidence (experimental)
Adds role-specific parsing and qualifier separation, explicit enumeration extraction, focused explanatory searches, rejection of browser challenge pages and passage IDs, and supplemental normalized benchmark grades alongside historical grades. Prior engines remain available. Replay applies the new extraction logic to existing ranked snapshots; it cannot reproduce retrieval or model generation. Relationship and membership checks remain heuristic. No new dependencies.


## v0.9.4 Stable Evidence
Consolidated retrieval with explicit provider health, bounded cooldowns on errors, multiple encyclopedia candidates, verified page reads, limited Wikidata exact-entity property lookup, extractive answer spans and local semantic review. Previous engines remain selectable. `/api/research/health` reports in-process provider health. No new packages or paid APIs. Structured graph facts are attributed, not guaranteed correct. Model review is heuristic; the live benchmark remains necessary. Keep SearXNG configured with functioning upstream engines. Never commit local search settings or secrets.


## v0.9.5 Specialized QA
Optional persistent local MiniLM cross-encoder and deepset/minilm-uncased-squad2 reader. Run `./setup-retrieval.ps1 -Device cpu` and set the environment variables it prints in the same PowerShell session that starts SIMON. The setup downloads models; inference is offline. On old non-AVX CPUs or unsupported CUDA versions, setup may fail; the engine falls back explicitly to lexical retrieval and Qwen. The worker is reused across queries, not reloaded for each request. Deterministic count/measurement consensus is restored, numeric word normalization and entity ranking improved, answer echo rejected, mandatory Qwen self-veto removed. Model-assisted answers are labeled source_based. This is not a validated 95% accuracy release. `/api/research/health` includes worker configuration and running state.

### QA validation diagnostic experiment
Specialized QA defaults to shadow validation: final Qwen drafts are returned even when the old span validator rejects them, with `unvalidated` status and no asserted supporting citations. The trace records `validation_shadow` and `validation_bypassed`. UNKNOWN is also returned as emitted so failures remain visible. Set `SIMON_STRICT_VALIDATION=1` before startup to restore blocking validation. Retrieval, privacy, structured facts and extractive consensus are unchanged. This is a diagnostic mode, not a reliability guarantee. Setup pins the dependency versions used successfully on the Windows server.

## v0.9.6 — contextual answers and independent benchmark grading
The QA engine preserves neighboring evidence in bounded context windows, uses natural grounded response prompts, and retries explicit abstentions locally before another public search. Private questions can use the local extractive reader but retain network isolation. Final validation stays non-blocking by default. Exports retain historical `grade` and `normalized_grade` and add `answer_grade` (heuristic content match, not verified truth); the dashboard counts answer matches separately. Private benchmark network checks remain active. No new dependencies.

## SIMON Agent Engine (0.9.7)

SIMON now has a durable task queue in `data/agent.db`, with separate background
workers for Minecraft monitoring and public research. It uses fixed, typed
Python actions rather than letting the 1.7B model generate shell commands.
Keep SIMON running (one Uvicorn worker); tasks resume after an app restart,
but missed checks while the PC is asleep or off cannot be reconstructed.
The web interface has task reports, cancellation, and persistent notifications.
With the page open and Speak responses enabled, it also reads new notices aloud.
The standalone Raspberry Pi notification delivery is not implemented yet.

### Minecraft (Java Edition)

In PowerShell on the SIMON server, before launching the usual startup script:

```powershell
$env:SIMON_MINECRAFT_HOST = "127.0.0.1" # change if the game server is elsewhere
$env:SIMON_MINECRAFT_PORT = "25565" # change if needed
.\start.ps1
```

The server must expose standard Java server-list status. No RCON credentials or
server modifications are needed. Bedrock/UDP, TPS, CPU/RAM and player names are
not supported by this initial adapter. Status response time includes connection
and request processing; it is not a dedicated ICMP or in-game latency measure.
A failed check cannot distinguish a stopped server from a connection failure
or a disabled status endpoint.

Try: "Minecraft server status", "How many players are on my Minecraft server?",
"Monitor my Minecraft server for a week", "Monitor my Minecraft server",
"Stop monitoring my Minecraft server", "List tasks", "Report on task 1",
"Cancel task 1". Monitoring samples once a minute while SIMON is running,
records successes/failures, and notifies on initial state, changes in status
availability and task completion. The report contains actual check counts and
the most recent 100 observations, not invented data for missed intervals.

### Smart home: Home Assistant bridge

SIMON uses Home Assistant as a single integration point. Install Home Assistant
on a supported host (for example a VM on your Windows server), add your Kasa
devices using the [TP-Link integration](https://www.home-assistant.io/integrations/tplink/),
and your Nest using the [Google Nest integration](https://www.home-assistant.io/integrations/nest/).
Doorbell compatibility depends on its exact model/integration and whether it
exposes a camera entity with snapshots. Nest's official integration uses Google's
cloud API and Device Access setup; it is not entirely offline. Kasa devices may
also require initial credentials depending on their model.

Create an appropriate Home Assistant user/token; keep it on the SIMON server,
never in Git, chat, or the browser. Set environment variables in the local
PowerShell session before launching SIMON. Use the real entity IDs from Home
Assistant's Developer Tools / States. Example only:

```powershell
$env:SIMON_HOME_URL = "http://192.168.1.50:8123"
$secure = Read-Host "Home Assistant access token" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:SIMON_HOME_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$env:SIMON_HOME_DEVICES = '{"living room light":"light.living_room","lamp":"switch.lamp","thermostat":"climate.nest","doorbell":"camera.front_door"}'
.\start.ps1
```

For LAN access use the usual `start-lan.ps1 -LanIP ...` **without** `-NoPassword`.
SIMON refuses smart-home access in password-free LAN test mode. HTTP is not
encrypted; use a trusted isolated LAN or configure HTTPS for the connection.
Only allowlisted aliases can be accessed: no arbitrary service calls, entity
discovery, camera recording, door unlocking, generated code or temperature
changes outside conservative/device limits. Temperature changes require an
existing supported single-setpoint HVAC mode. No auto-changing HVAC mode.

Try: "List smart home devices", "Turn on the living room light", "Turn off lamp",
"Check thermostat", "Set thermostat to 74 degrees Fahrenheit", "Check doorbell".
Camera stills can be requested via the Smart Home panel's Snapshot button;
actual image availability depends on Home Assistant integration support.
The bridge sends a command and then reads the entity state; state may update
asynchronously. A camera is not interpreted by the 1.7B text model.

### Research and knowledge

Enable public internet lookups in the existing Privacy panel, then say
"Research Saturn", "Learn about radio astronomy", "Research local AI models
every week", or "Research Mars daily". Explicit knowledge tasks collect up to
five Wikipedia/OpenAlex sources per run, retain source metadata and durable
local documents, and save into the existing searchable Knowledge Library.
They do not train model weights or treat retrieved content as instructions.
Recurring jobs pause when internet permission is off (including after restart)
and resume when permission is explicitly enabled. Existing Research Projects
and Q&A research engines remain available. Public queries leave the server;
do not submit confidential topics to scheduled public research.

### Timers

Try "Set a timer for two minutes", "How much time is left on my timer?",
"List timers", "Cancel my timer", "Dismiss finished timers", "Cancel next timer",
"Cancel all timers". When several timers are present, a singular cancellation
asks you to specify next, finished, or all rather than silently choosing one.
With recent timer chat context, "How long is left?" and "Dismiss it" also work.

### Web portal and existing kitchen dashboard integration

The web portal now has dedicated Overview, Chat, Agent tasks, Local knowledge,
Smart home, Timers, Benchmarks and Settings pages. Overview shows live task,
timer, notification and visible-library counts. No extra JS build or external
frontend service is needed. Navigation is responsive and works on a tablet or
desktop. Benchmarks keep their existing engines, inspectable answers and export.

If your earlier kitchen dashboard's **actual Python backend** is already running,
SIMON can talk directly to its Kasa group endpoints and camera status endpoints.
This avoids a second Kasa integration. Configure its base URL (the direct
backend, or its existing /smarthome reverse proxy) and an explicit list of
aliases mapping to backend group IDs; replace the examples with your real
address and IDs:

```powershell
$env:SIMON_DASHBOARD_URL = "http://127.0.0.1:8001"
$env:SIMON_DASHBOARD_DEVICES = '{"kitchen lights":"kasa.kitchen","entry camera":"dashboard_camera.cam1"}'
.\start.ps1
```

The configured backend must be reachable from the SIMON server. Keep it on the
trusted private network; the legacy backend's Kasa routes may not have their
own authentication. SIMON requires its normal authenticated LAN mode for
device access. No dashboard credentials, private settings, notes, local
addresses or other archive data are copied into SIMON. Set your configuration
locally. Both backend types may be used simultaneously, but their aliases must
be unique. The existing dashboard reports a Kasa group as on if any member is
on, so this is not a per-bulb health check; the bridge inherits its upstream
status semantics. Camera status via the dashboard is reachability only (live
view remains in the original portal). A configured Home Assistant camera can
request a snapshot in SIMON. The earlier dashboard's thermostat component
uses simulated state; SIMON only exposes real temperature data and controls via
the configured Home Assistant bridge. No device readings are simulated.

Use the Smart home page to see refreshed device states, switch lights directly,
set supported thermostat targets in the native unit, and request supported
camera snapshots. The same allowlisted integration is accessible via chat.

### Run the Kasa backend inside SIMON (recommended)

No separate kitchen-dashboard Python process is needed for Kasa. SIMON includes
native `python-kasa` LAN discovery and control. Run this once from the SIMON
folder on Windows, with the original dashboard ZIP available on that computer:

```powershell
py -3.11 scripts/import-home-dashboard.py "C:\path\to\smart-home-kitchen-dashboard.zip"
.\start.ps1
```

For LAN access use the normal password-protected `start-lan.ps1` instead. The
startup scripts install the added python-kasa dependency. The importer accepts
the ZIP or the old `python-backend/main.py` directly. It reads only literal
mappings (never executes the old code), writes `data/home-devices.json` (ignored
by Git), and never copies credentials. No Kasa backend URL is required.
Remove conflicting `SIMON_DASHBOARD_URL` configuration if switching to native
control. Existing local configuration is not overwritten unless `--force` is
explicitly supplied.

To edit the file manually, replace the example device labels with actual Kasa
aliases:

```json
{ "lights": {"kitchen lights":["Kitchen Left","Kitchen Right"],"lamp":["Desk Lamp"]}, "cameras":{} }
```

SIMON discovers devices on demand, keeps its own device connections, and checks
each group member before issuing a command. The state is `on`, `off` or `mixed`,
with a count of members on. A missing or ambiguous member makes the group
unavailable; an unverified or partially successful command is reported as such.
SIMON and the devices must be on a network where discovery is reachable.
If devices require credentials, set both `SIMON_KASA_USERNAME` and
`SIMON_KASA_PASSWORD` privately in the server environment (never in Git or chat).

The old dashboard ZIP references relative camera reverse-proxy paths rather
than direct image URLs. The importer skips those unless you supply
`--camera-base http://<private-host>:<port>` for the existing camera proxy.
The native camera adapter supports local HTTP(S) status and static snapshots
when a real `snapshot_url` is explicitly configured. Example camera config:

```json
{ "front door": {"status_url":"http://192.168.1.20:8080/status","snapshot_url":"http://192.168.1.20:8080/snapshot.jpg"} }
```

Only private IP, localhost, or .local addresses are accepted; redirects and
embedded credentials are not supported. Status indicates endpoint reachability,
not verified video. The original thermostat UI was simulated; real Nest control
still needs Home Assistant or a future Google Device Access integration.
Music, weather, notes, and calendar are not imported in this smart-home migration.
The separate LLM server and search/QA services remain unchanged.

### Natural-language smart home names

Chat now resolves configured device names without requiring their exact spelling:

- "Master lights on" matches "master bedroom lights" when it is the only match.
- "Lamps off" matches the sole configured lamp group.
- "Turn the kitchen light on" matches "kitchen lights".
- "Turn off the food making room" matches "kitchen lights" if unique.
- "Primary bedroom lights on" matches "master bedroom lights" if unique.
- "Are the lamps off?" reads the current state without changing it.

Exact names take precedence. Unique whole-word matches allow shortened names
and singular/plural forms. A small set of common room paraphrases (such as
"cooking room" and "primary bedroom") also resolves directly when unique,
while preserving device-type qualifiers. Multiple matching groups prompt for clarification
without issuing a command. For less obvious phrasing, SIMON asks the local Qwen
model to suggest a single configured device by ID; the user must confirm with
the suggested explicit command before SIMON acts. The model receives only the
requested name and allowlisted device names, never credentials, IP addresses,
or chat history. If the model is unavailable, exact and unique shortened names
continue to work. The response also distinguishes no model match, an invalid
model response, and model unavailability or timeout. This does not add
unrestricted model device control.


### Fast clock and current weather

"What time is it?", "what date is it?" and related phrases use the server's
local system clock, with no model or internet call. Make sure Windows (or
the future Raspberry Pi host) has the correct time zone.

"What is the weather?", "what is the current weather?" and "how hot is it
outside?" use Open-Meteo directly rather than the QA research engine. The
response includes current modeled outdoor conditions, temperature, feels-like
temperature, humidity, wind, and the provider's local timestamp. Only the
configured city coordinates are sent to the weather API; no conversation or
knowledge data is sent. Enable **Allow public internet lookups** in Settings
for live weather (an explicit weather question does not require Automatic
factual lookup). No weather request is made when public lookups are disabled.
Successful responses are cached in memory for five minutes; stale or malformed
data and network failures are reported rather than guessed. A request uses a
four-second HTTP operation timeout. The first response depends on network
latency; subsequent requests can use the cache.

The default is Gilbert, Arizona (approximate city-center coordinates, not
a home address). To change the default, set all three variables in the
PowerShell session before starting SIMON:

```powershell
$env:SIMON_WEATHER_CITY = "Gilbert, Arizona"
$env:SIMON_WEATHER_LATITUDE = "33.35"
$env:SIMON_WEATHER_LONGITUDE = "-111.79"
```

This first version supports current weather at the configured location only,
not multi-city queries or forecasts. See https://open-meteo.com/en/docs for
provider details. No API key or added Python dependency is required.
