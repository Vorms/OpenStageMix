# Simulator module — host validation

Follow root AGENTS.md; no new implementation during consolidation.
For approved Python work use explicit configuration, type hints, documented
functions/classes and deterministic fixtures. Use classes where state and
ownership justify them; keep packet encoding and decoding testable as pure
functions. Validate byte order, payload lengths, channel counts, sequence
wraparound and media timestamps. Record test commands and results, distinguish
generated or loopback timing from physical latency, and preserve existing CLI
compatibility. For future C/C++ code follow the same principles and documented
host toolchain. Keep private network settings and audio out of Git.
