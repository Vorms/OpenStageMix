# Development guidelines

Read CONTRIBUTING.md and the affected module documentation before editing.
Keep changes small and scoped; preserve existing interfaces and layouts.
Document units, constraints, build commands and test procedures in English.
Prefer deterministic test signals; never commit purchased recordings,
private content, credentials or local settings. Keep test evidence separate
from target performance. Run relevant tests before committing and report
unrun tests honestly. Use a feature branch, clear commit messages and a
reviewable pull request; do not merge unvalidated changes.
For practice run `cd practice && npm test`; browser tests require generated
fixtures and a real browser. Phase 0 is not an approved stage-use product.
