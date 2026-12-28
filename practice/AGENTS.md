# Practice module — browser audio engineering

Follow root AGENTS.md. Current phase is consolidation only: no new features,
TypeScript migration, dependencies or refactoring without maintainer approval.

- Keep the Web Audio engine independent of UI, storage and network code. For
  future approved work, prefer strict TypeScript with explicit interfaces,
  typed public APIs and small classes for meaningful state and resource ownership.
- Keep one explicit audio clock and aligned sample grids; document time units,
  source scheduling, codec priming, resampling and resource disposal.
- Measure full decoded PCM allocation separately from encoded file sizes.
  Retain memory limits; do not bypass them to make a test pass. Bounded buffering
  is a future approved phase, not part of current consolidation.
- Run npm test (Node 24) and browser integration tests using generated signals;
  report WAV and AAC/M4A independently. Record offline marker timing separately
  from real-time playback, CPU, memory and glitches on actual devices.
- Use a trusted HTTPS deployment for capabilities needing secure contexts;
  do not weaken browser security to work around certificate errors. Record the
  exact failure and device/browser before diagnosing.
- Record test evidence in STATUS.md, including the Git SHA and environment;
  do not publish private host addresses or licensed content.

- For each published Practice implementation revision, update the version
  in src/version.js and package.json together (increment patch by default);
  keep it visible on both player pages and in new diagnostic runs. Verify
  the version test and document the commit. Documentation-only changes do
  not require a version increment.

## Mandatory diagnostic handoff (Codex and other coding agents)

When asked to analyze Practice playback reports, first run the local
standard-library analyzer from the `practice` directory:

```powershell
python tools/analyze_logs.py --latest 3
```

The default directory matches diagnostic_server.py. If the server was
started with a custom `--log-dir`, pass exactly that path to the analyzer.
Use `--latest 2` for the last two distinct runs, `--json` for automated
comparison, and `--details 1` or `--details 0` for an even shorter handoff.
Do not begin by opening or printing complete JSON reports or raw logs.
Use the compact output and allowlisted anomaly evidence; only inspect a
specific missing field/line locally if the summary is insufficient, never
dump full logs into an agent conversation. Distinguish reported format
from actually selected format, partial checkpoints from final reports,
and retained observations from missing/truncated evidence. Do not infer
a playback failure merely because a final report is absent. Keep IDs,
IP addresses, client headers and private source data out of handoffs and Git.
This tool is read-only; analyzing reports does not authorize code changes.
