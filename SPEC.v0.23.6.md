# SPEC

## Fix

- **Gateway s6 selection**
  - Select s6 supervision only when a registered Hermes root gateway exists.
  - Use unmanaged startup without a registered gateway and run no s6 commands.
  - Keep service detection working for unprivileged users.
  - Preserve home identity checks for registered s6 gateways.
  - Reject missing, empty, or mismatched home identity for registered gateways.

- **Hygiene and background compaction status for local viewers**
  - Publish off-turn compressing status to local viewers on turn-hold deferral.
  - Scope turn-hold status updates to watermark-fenced detached compression.
  - Register detached completion callbacks before publishing start status.
  - Guard local status and count updates so publish errors never abort work.
  - Always publish compacted status when the detached worker finishes.
  - Report completion only when compression committed.
  - Report non-commit and unchanged transcript if compression did not commit.
  - Clear stale prompt-token counts and evict cached agents on detached commit.
  - Increment local session compaction counts on committed hygiene compactions.
  - Publish local warning status for non-turnhold hygiene failure notices.
  - Count and publish compacted status after background compaction commits.
  - Mark prompt cache cold after committed hygiene or background compaction.
  - Apply local stream updates to local sessions only.

- **Off-turn slash status text in TUI**
  - Show working status in the status bar during gateway slash execution.
  - Show compressing status in the status bar during canonical `/compress`.
  - Restore prior status on success or failure unless newer state replaced it.
  - Keep other canonical session controls free of compressing status.

- **Slow `/compress` timeout handling in TUI**
  - Capture the session revision before sending canonical `/compress`.
  - On RPC timeout, inspect current session state instead of showing an error.
  - Never re-send the compress mutation after a timeout.
  - Treat compression as committed when pre-send revision exists and changed.
  - On commit, refresh transcript and usage, then show confirmation.
  - Show a non-error slow notice when revision matches or is unknown.
  - Discard the result if the user switched sessions or the command is stale.
  - Keep normal error reporting for non-timeout errors and other timeouts.

- **Indicator-bar context updates on compaction in TUI**
  - On committed compacted status, reset usage to zero and add one count.
  - On non-committed compacted status, clear compacting and keep usage.
  - Apply late compress updates to reload transcript, usage, and notice.
  - Skip late compress updates during local `/compress` or old generations.

- **Off-turn compression face animation in TUI**
  - Animate the status-bar face whenever the session is busy or compacting.
  - Use the compacting verb on the status-bar face while compacting.
  - Mark the session compacting around canonical and legacy `/compress`.
  - Clear compacting when manual `/compress` finishes.
  - Keep off-turn compression across turn end until done, compacted, or reset.
  - Keep normal in-turn compaction clearing when the turn becomes idle.
  - Clear off-turn compression state on session switch or full reset.
  - Give the animating face priority over idle notices and reserve its width.

## Feat

- **Steer process and subagent completions into the running turn**
  - Steer qualifying process and subagent completions into the active turn.
  - Qualify only completions that resume or wake the parent session.
  - Retry queued qualifying completions when a turn attaches its live agent.
  - Cover completions admitted before attachment or returned by a prior turn.
  - Keep machine completion text outside the user-authority steer marker.
  - Apply that isolation to standalone notices and mixed user-notice drains.
  - Preserve machine-provenance attribution on every steered completion.
  - Never mark the turn as user-intervened for a machine completion steer.
  - Require per-item steer tracking and withdrawal before steering completions.
  - Preserve machine-notice handling when replaying an in-flight steer.
  - Keep non-completion events (liveness ticks, diagnostics) as whole turns.
  - Leave or return completions to the queue on refusal or turn-end races.
  - Run attachment retries safely from any thread and tolerate loop shutdown.
  - Never hold session stream locks across storage writes or blocking waits.
