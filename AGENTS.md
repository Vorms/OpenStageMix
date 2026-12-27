# OpenStageMix — engineering rules

These instructions apply to every contributor and coding agent. Read
CONTRIBUTING.md, the relevant requirements, architecture, roadmap, STATUS
and any module-specific AGENTS.md before changing anything.

## Current phase: consolidate the existing baseline

- Do not introduce new features, dependencies, major refactoring, or architectural
  changes until the maintainer explicitly approves the next development phase.
- Reproduce and document existing behavior before proposing a modification.
- Separate observed results from hypotheses and targets. Preserve a working
  baseline; never present a prototype as production-ready.
- If testing exposes a failure, record the environment, steps, expected and
  actual results. Propose a focused correction and obtain approval before
  implementing it during this consolidation phase.

## Code quality (for subsequently approved implementation work)

- Use clear, small modules and classes where they own meaningful state or
  resources; keep pure calculations as functions. Prefer composition, explicit
  interfaces, single responsibility and encapsulation over needless inheritance.
- Use the language and toolchain already selected for each module. Prefer
  strict TypeScript for new production browser code; the dependency-free JS
  proof of concept remains unchanged until migration is authorized.
- Include validation, explicit error handling and resource cleanup. Document
  public APIs, parameters, units, invariants, timing assumptions and limitations
  in English. Explain *why* when the code cannot express the reason.
- Avoid duplication, unmanaged global state, magic numbers, dead code and
  unnecessary dependencies. Preserve stable APIs, and justify breaking changes.

## Verification and documentation

- Define measurable acceptance criteria before implementation. Run existing
  regression tests and add suitable unit tests for changed behavior, including
  invalid inputs and boundary conditions; use integration tests where meaningful.
- Record exact commands, toolchain/browser/board versions and actual results.
  Never claim tests passed if not run. Distinguish mocked, offline-rendered,
  simulated and physical-device measurements.
- Update the affected README, requirements, architecture, test plan and STATUS
  when facts change. Use English for repository documentation.
- Prefer deterministic non-musical test signals and explicitly redistributable
  public-domain examples. Never commit purchased music, private recordings,
  scores without redistribution rights, credentials, device identifiers, private
  network details or local settings.
- Keep hearing safety, conservative output defaults and fallback monitoring in
  scope for real hardware; do not claim AES67 interoperability without evidence.

## Git workflow and collaboration

- Before edits: inspect branch, status and relevant diffs; do not overwrite
  another contributor's work or reset/force-push a branch.
- Work on an appropriate feature branch. Make focused descriptive commits;
  include tests and documentation with approved changes. Push only the authorized
  scope, verify remote commit and CI, and report remaining failures.
- Use a reviewable pull request and do not merge unvalidated code. Documentation
  and status updates can be published to main when authorized by the maintainer.
- Keep module STATUS.md files current for handoffs between local Codex and ChatGPT.
  Report commit SHA, environment, findings, unresolved issues and next proposed
  action. A handoff does not authorize the next implementation phase.

## Existing test entry points

Practice: cd practice && npm test (Node 24; requires the prototype branch).
See practice/README.md for generated fixtures and browser integration tests.
For firmware, gateway and simulator, consult the module's own documentation;
do not invent a build command for a scaffold.
