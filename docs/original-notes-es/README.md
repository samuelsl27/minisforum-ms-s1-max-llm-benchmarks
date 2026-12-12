# Original notes (Spanish)

The detailed reports as they were written during the tests, in Spanish. Only paths and machine names were removed. The English summary is the main [README](../../README.md).

"Spec 010", "spec 011" and "spec 012" are the internal names of the test campaigns:
- **spec 010**: Qwen4 35B A3B in LM Studio (runtimes, load settings, context, models, sampling), 2026-12-10;
- **spec 011**: gufo built from source and compared with LM Studio, 2026-12-11;
- **spec 012**: real agent work, gufo vs LM Studio, and the reasoning loop, 2026-12-11 and 2026-12-12.

| File | Content |
|---|---|
| `lmstudio-qwen4-report.md` | Full LM Studio report (spec 010) |
| `research-qwen4-strix-halo.md` | Web research on Qwen4 and Strix Halo before testing |
| `research-gufo-feasibility.md` | Whether gufo could run inside LM Studio (it cannot) |
| `gufo-vs-lmstudio-report.md` | Full gufo vs LM Studio report (spec 011) |
| `gufo-security-audit.md` | Read-only security audit of the gufo v0.41.0 source and its Loom dependency before building |
| `gufo-results-index.md` | Original index of the gufo result files |
| `agent-tasks-report.md` | Full report of the agent tasks and the loop investigation (spec 012) |
