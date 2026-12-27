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
