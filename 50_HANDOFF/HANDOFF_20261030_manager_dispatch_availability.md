# Supervised manager: dispatch, availability and recovery

Builder: Codex, exposed by this session as based on GPT-6; finer runtime SKU unavailable. CJ explicitly authorized implementation over the normal auditor restriction. Starts from b3180af; shared-agent checkpoint 94f0812 is pushed. This record is builder evidence, not independent review or READY.

## Confirmed implementation; configuration limits

Migration 15 adds exact-payload approvals and project jobs. Each approval binds a nonce, kind, canonical action hash and expiry. Consume occurs under a write lock before a launch, preventing replay. Configuration and executable/helper hashes are checked again. A per-project waiver is restricted to the exact reviewed prompt/configuration, bounded uses and expiry; revocation invalidates pending automatically approved launches. Manual approval remains default. A failure after consumption never automatically launches again.

The sphere project and Board controls share persisted configuration and the local approval inbox. The initial CLI capability is **draft-only in an isolated Jarvis folder**, with reviewed project text supplied on stdin. Repository editing is unfinished. Fixed PowerShell source receives a JSON request; model text never becomes PowerShell code or an executable argument. A Windows Job Object contains the suspended helper before it resumes. Only held handles may be stopped; startup never adopts a PID. Independent same-named processes are untouched.

Real CLI accounts/executables/profiles are **UNCONFIGURED and UNVERIFIED**. Codex requires a configured permission profile; CJ must separately verify existing account access and consent to sharing the exact prompt. Native .exe adapters only; .cmd/.ps1 shims unsupported. No subscription/API billing equivalence is assumed. The optional GPT drafting connection stores account/model/cap references off; there is no paid API executor. No real provider CLI was exercised.

Primary references for the adapter: [Codex noninteractive](https://developers.openai.com/codex/noninteractive/), [CLI reference](https://developers.openai.com/codex/cli/reference/), [configuration](https://developers.openai.com/codex/config-reference/), [Claude CLI](https://code.claude.com/docs/en/cli-reference). Installed-version compatibility needs configuration-time verification. No new dependency.

Migration 16 preserves append-only delivery rows while adding a visible muted outcome. Default availability is 24/7; ordinary quiet hours are 23:00–05:30 in configured home time (default America/New_York). Windows installed timezone rules provide a read-only fallback where Python tzdata is absent. DST boundaries are tested. Monitoring and worker heartbeats continue. Team planning/ordinary claims wait overnight. Explicit custom-agent Run now remains a conscious exception; ongoing multi-tool agent checkpoint/resume across quiet-hour boundaries is unfinished. Per-item critical wake defaults off. Ordinary mute excludes critical unless CJ explicitly includes it, with hour/morning/manual choices. All levels otherwise wait overnight. Digest defaults 05:30; backup remains 02:00. Explicit Backup now can run while paused.

The old generic hourly alert cap no longer holds important changes. Bounded warning email aggregation retains a delivery row per represented event and pending state. Duplicate suppression, per-channel retries, urgent reminders, outbound deadlines, health age, drive polling and digest retry numbers remain. More contextual minimal-content agent notices remain unfinished.

Migration 17 persists model-busy waits and model-only failure retries. Busy jobs wait 300 seconds without increasing execution failures. Failures get up to six separately recorded attempts, 300 seconds apart; failed model-only jobs expose manual Retry. After tool activity or an uncertain worker crash, automatic/manual replay is refused. This conservative slice does not resume arbitrary tool transcripts or replay effects.

## Validation and known evidence

Disposable real PowerShell/native-Python fixtures prove literal multiline Unicode prompt transport and that stopping a held process tree leaves an independently launched same-named fixture alive. Fake providers test exact-payload change/expiry/replay, waiver revocation, concurrent consumption, stop and uncertain restart. No real provider, sign-in, send, upload, backup/restore, live Tailscale policy, deployment or release tag.

The first full C clean-copy suite at 94f0812 ran 1249 tests: four failures, 17 skips. Failures exposed an outdated exact JS asset list (also its staging-copy cascade), a static path-write scanner matching the relationship method name unlink, and a networking text scanner matching the ordinary word requests. Current corrections retain those gates, document the new fixed spawn/native sites and use unambiguous names. The old stage-C upgrade fixture incorrectly used all-but-last migration; it now explicitly constructs schema 13, so adding later migrations does not invalidate its premise.

An old team test helper looped forever on the new correct quiet state. A captured faulthandler stack is in 70_LOGS/continuation_team_stack.txt. The helper now accepts quiet as a safe stop and caps its drain loop. Only the builder's exact logged test commands were terminated, verified by parent command line and process creation identity. No process-name-only termination.

Focused recovery/availability/profile/outbound checks: 29 OK (continuation_recovery_focus.txt). Broader stage checks and final clean-copy/live results must be recorded after completion; earlier failing logs remain. Independent different-model review follows final code and must run its own tests and inspect the implementation. Do not infer approval from this handoff.

## Resume

Finish current validation, commit/push this checkpoint, then continue guided creation, broader guarded project reads, prospecting/source/scoring/draft workflow and remaining memory/skills/account/voice/remote capabilities. Credentials or external setup leave a capability off rather than block other work. Maintain truthful About/capability state. Final reviewer receives CJ's requirements and start/final commits, writes only 60_AUDIT; builder fixes separate commits and reviewer rechecks. No deployment authorized.

Checkpoint validation: **99 focused tests OK in 56.939 s** (70_LOGS/continuation_d_final_focus.txt); **22 team-manager/real-process tests OK in 26.442 s** (continuation_team_quiet_corrected.txt). The focused set includes approvals, native process isolation, quiet/DST/mutes, job recovery, profiles, source/outbound gates, registry pins, grants, shared queues, schema-13 upgrade and scheduler behavior. Existing test expectations changed only for CJ's explicit default/profile/aggregation/wake policy; safety gates remain. Final full-suite and independent audit still pending.
